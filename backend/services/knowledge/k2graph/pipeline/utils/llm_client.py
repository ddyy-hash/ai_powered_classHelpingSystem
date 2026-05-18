"""
面向 OpenAI Responses API 的 LLM 客户端封装。

模块提供以下能力：
- 基于响应头控制 TPM 限额
- 通过 `previous_response_id` 管理响应链
- 兼容 `o*` 推理模型
- 使用指数退避进行重试
- 处理接口错误与模型拒答

用法示例：
    >>> config = {
    ...     'api_key': 'sk-...',
    ...     'model': 'gpt-4o',
    ...     'tpm_limit': 120000,
    ...     'tpm_safety_margin': 0.15,
    ...     'max_completion': 4096,
    ...     'max_retries': 6
    ... }
    >>> client = OpenAIClient(config)
    >>> response, response_id, usage = client.create_response(
    ...     "You are a helpful assistant",
    ...     "What is the capital of France?"
    ... )
"""

import logging
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Optional, Tuple

import openai
import tiktoken
from openai import OpenAI


@dataclass
class ResponseUsage:
    """
    记录 token 使用情况的数据结构。

    字段说明：
        input_tokens: 输入数据消耗的 token 数
        output_tokens: 模型输出消耗的 token 数
        total_tokens: 总 token 数，等于输入与输出之和
        reasoning_tokens: 推理 token 数，仅对 `o*` 模型有效

    示例：
        >>> usage = ResponseUsage(
        ...     input_tokens=150,
        ...     output_tokens=50,
        ...     total_tokens=200,
        ...     reasoning_tokens=30
        ... )
        >>> print(f"总消耗: {usage.total_tokens} tokens")
        >>> if usage.reasoning_tokens > 0:
        ...     print(f"其中推理 tokens: {usage.reasoning_tokens}")
    """

    input_tokens: int
    output_tokens: int
    total_tokens: int
    reasoning_tokens: int = 0


class TPMBucket:
    """
    基于响应头控制每分钟 token 数限制。

    通过 OpenAI API 返回的响应头精确跟踪限额状态。
    常见头字段如下：
    - `x-ratelimit-remaining-tokens`：剩余 token 数
    - `x-ratelimit-reset-tokens`：限额重置时间，通常以毫秒表示，例如 `820ms`

    字段说明：
        initial_limit: 配置中的初始 TPM 上限
        remaining_tokens: 当前剩余 token 数
        reset_time: 限额重置的 Unix 时间戳

    示例：
        >>> bucket = TPMBucket(120000)
        >>> # 请求完成后，先根据响应头更新
        >>> bucket.update_from_headers(response_headers)
        >>> # 下一次请求前，再判断是否需要等待
        >>> bucket.wait_if_needed(5000, safety_margin=0.15)
    """

    def __init__(self, initial_limit: int):
        """
        初始化 TPM 限额桶。

        参数：
            initial_limit: 配置中的每分钟 token 上限
        """
        self.initial_limit = initial_limit
        self.remaining_tokens = initial_limit
        self.reset_time = None
        self.logger = logging.getLogger(__name__)

    def update_from_headers(self, headers: Dict[str, str]) -> None:
        """
        根据响应头更新当前限额状态。

        处理的头字段格式与 OpenAI API 保持一致：
        - 剩余 token 数是普通数字
        - 重置时间可能以毫秒格式返回，并带有 `ms` 后缀

        参数：
            headers: OpenAI API 返回的响应头，或等价的字典对象

        说明：
            OpenAI API 常把重置时间写成 `XXXms` 形式。
            例如 `820ms` 表示还需等待 820 毫秒。

            这个函数承担传统令牌桶里“回补状态”的角色，
            即按服务端返回的真实数据更新本地状态。
        """
        # 更新剩余 token 数，体现本次请求的消耗
        if "x-ratelimit-remaining-tokens" in headers:
            remaining = headers.get("x-ratelimit-remaining-tokens")
            if remaining:
                try:
                    old_remaining = self.remaining_tokens
                    self.remaining_tokens = int(remaining)

                    # 详细记录 token 变化情况
                    tokens_consumed = old_remaining - self.remaining_tokens
                    if tokens_consumed > 0:
                        self.logger.debug(
                            f"TPM consumed: {tokens_consumed} tokens "
                            f"({old_remaining} → {self.remaining_tokens})"
                        )
                    elif tokens_consumed < 0:
                        self.logger.debug(
                            f"TPM reimbursed: {-tokens_consumed} tokens "
                            f"({old_remaining} → {self.remaining_tokens})"
                        )
                except (ValueError, TypeError) as e:
                    self.logger.warning(f"Failed to parse remaining tokens '{remaining}': {e}")

        # 更新重置时间
        if "x-ratelimit-reset-tokens" in headers:
            reset_value = headers.get("x-ratelimit-reset-tokens")
            if reset_value and reset_value != "0ms":
                try:
                    # 兼容不同的时间格式
                    if isinstance(reset_value, str):
                        if reset_value.endswith("ms"):
                            # `XXXms`：表示距离重置还剩多少毫秒
                            reset_ms = int(reset_value.rstrip("ms"))
                            self.reset_time = int(time.time() + (reset_ms / 1000.0))

                            # 用更易读的方式记录日志
                            reset_datetime = datetime.fromtimestamp(self.reset_time)
                            reset_in_seconds = reset_ms / 1000.0
                            self.logger.debug(
                                f"TPM reset in {reset_in_seconds:.1f}s "
                                f"(at {reset_datetime.strftime('%H:%M:%S')})"
                            )
                        elif reset_value.endswith("s"):
                            # `X.XXXs`：表示距离重置还剩多少秒
                            reset_seconds = float(reset_value.rstrip("s"))
                            self.reset_time = int(time.time() + reset_seconds)

                            # 用更易读的方式记录日志
                            reset_datetime = datetime.fromtimestamp(self.reset_time)
                            self.logger.debug(
                                f"TPM reset in {reset_seconds:.1f}s "
                                f"(at {reset_datetime.strftime('%H:%M:%S')})"
                            )
                        else:
                            # 否则按 Unix 时间戳处理
                            self.reset_time = int(float(reset_value))
                            reset_datetime = datetime.fromtimestamp(self.reset_time)
                            self.logger.debug(
                                f"TPM reset time: {reset_datetime.strftime('%H:%M:%S')}"
                            )
                    else:
                        # 若本身已是数值，直接使用
                        self.reset_time = int(reset_value)
                        reset_datetime = datetime.fromtimestamp(self.reset_time)
                        self.logger.debug(f"TPM reset time: {reset_datetime.strftime('%H:%M:%S')}")

                except (ValueError, TypeError) as e:
                    self.logger.warning(f"Failed to parse reset time '{reset_value}': {e}")
                    self.reset_time = None

    def wait_if_needed(self, required_tokens: int, safety_margin: float = 0.15) -> None:
        """
        检查 token 是否充足，必要时主动等待。

        这个函数承担传统令牌桶里“消耗前检查”的角色，
        会先判断当前余量是否足够，不够时再等待限额恢复。

        参数：
            required_tokens: 本次请求预估需要的 token 数
            safety_margin: 安全裕量，默认值为 15%

        说明：
            等待重置完成后，会把 `remaining_tokens` 直接恢复到
            `initial_limit`，视作令牌桶已完全回满。
        """
        required_with_margin = int(required_tokens * (1 + safety_margin))

        self.logger.debug(
            f"TPM check: need {required_with_margin} tokens "
            f"(base: {required_tokens} + margin: {int(required_tokens * safety_margin)}), "
            f"have {self.remaining_tokens}"
        )

        if self.remaining_tokens >= required_with_margin:
            self.logger.debug("TPM check passed: sufficient tokens available")
            return

        # token 不足，需要等待
        if self.reset_time:
            current_time = time.time()
            wait_time = self.reset_time - current_time

            if wait_time > 0:
                # 格式化等待时长，便于阅读
                if wait_time < 60:
                    wait_str = f"{wait_time:.1f}s"
                else:
                    minutes = int(wait_time // 60)
                    seconds = int(wait_time % 60)
                    wait_str = f"{minutes}m {seconds}s"

                self.logger.info(
                    f"TPM limit reached: {self.remaining_tokens}/{required_with_margin} tokens. "
                    f"Waiting {wait_str} until reset..."
                )

                # 额外多等一点缓冲时间，提升可靠性
                time.sleep(wait_time + 0.1)

                # 等待结束后恢复为初始限额
                old_remaining = self.remaining_tokens
                self.remaining_tokens = self.initial_limit
                self.logger.info(
                    f"TPM limit reset: tokens restored ({old_remaining} → {self.remaining_tokens})"
                )
                # 同时输出到控制台
                current_time = datetime.now().strftime("%H:%M:%S")
                print(f"[{current_time}] INFO     | ✅ TPM limit reset, continuing...")
            else:
                # 重置时间已过，可直接视为限额已恢复
                self.logger.debug("TPM reset time already passed, assuming limit restored")
                self.remaining_tokens = self.initial_limit
        else:
            # 没有重置时间信息时只能继续尝试
            self.logger.warning(
                f"TPM limit low ({self.remaining_tokens}/{required_with_margin}), "
                f"but no reset time available. Proceeding anyway..."
            )


class IncompleteResponseError(Exception):
    """响应生成不完整时抛出，例如触发 token 上限。"""

    pass


class OpenAIClient:
    """
    面向 OpenAI Responses API 的客户端封装。

    提供能力：
    - 自动管理基于 `previous_response_id` 的响应链
    - 为推理模型补充专用参数
    - 在错误场景下执行指数退避重试
    - 根据响应头控制 `x-ratelimit-*` 限额

    字段说明：
        config: 客户端配置
        client: OpenAI 客户端实例
        tpm_bucket: TPM 限额控制器
        last_response_id: 最近一次成功请求的响应 ID
        is_reasoning_model: 是否为 `o*` 推理模型
        encoder: 用于精确计数的 tokenizer

    示例：
        >>> config = {
        ...     'api_key': 'sk-...',
        ...     'model': 'gpt-4o',
        ...     'tpm_limit': 120000,
        ...     'tpm_safety_margin': 0.15,
        ...     'max_completion': 4096,
        ...     'timeout': 45,
        ...     'max_retries': 6,
        ...     'temperature': 1.0
        ... }
        >>> client = OpenAIClient(config)
        >>>
        >>> # 第一次请求
        >>> text1, id1, usage1 = client.create_response(
        ...     "You are a helpful assistant",
        ...     "Hello!"
        ... )
        >>>
        >>> # 第二次请求，复用上一轮上下文
        >>> text2, id2, usage2 = client.create_response(
        ...     "Continue being helpful",
        ...     "What's the weather?"
        ... )
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化 OpenAI 客户端。

        参数：
            config: 配置字典，常见字段包括：
                - `api_key`：OpenAI API 密钥
                - `base_url`：可选自定义接口地址
                - `model`：模型名，例如 `gpt-4o`、`o1-preview`
                - `tpm_limit`：每分钟 token 限额
                - `tpm_safety_margin`：安全裕量，默认 `0.15`
                - `max_completion`：最大输出 token 数
                - `timeout`：请求超时，单位秒
                - `max_retries`：最大重试次数
                - `temperature`：普通模型的温度参数
                - `reasoning_effort`：推理模型的 effort 级别
                - `reasoning_summary`：推理摘要类型
                - `response_chain_depth`：响应链深度控制
                - `truncation`：截断策略，例如 `"auto"`、`"disabled"`
        """
        self.config = config
        client_kwargs = {
            "api_key": config["api_key"],
            "timeout": config.get("timeout", 60.0)
        }
        if "base_url" in config and config["base_url"]:
            client_kwargs["base_url"] = config["base_url"]
        self.client = OpenAI(**client_kwargs)
        self.tpm_bucket = TPMBucket(config["tpm_limit"])
        self.logger = logging.getLogger(__name__)

        # 检测是否接入 Kimi API
        self.use_chat_completions = False
        if "base_url" in config and config["base_url"]:
            if "moonshot" in config["base_url"].lower() or "kimi" in config["base_url"].lower():
                self.use_chat_completions = True
                self.logger.info("Detected Kimi API, will use Chat Completions")

        # 最近一次响应链使用的 response_id
        self.last_response_id: Optional[str] = None

        # 最近一次请求的用量信息，可用于累计上下文估算
        self.last_usage: Optional[ResponseUsage] = None

        # 显式要求传入 `is_reasoning`，避免仅靠模型名推断
        if "is_reasoning" not in config:
            raise ValueError("Parameter 'is_reasoning' is required in config")

        self.is_reasoning_model = config["is_reasoning"]

        # 响应链管理参数
        self.response_chain_depth = config.get("response_chain_depth")
        self.truncation = config.get("truncation")

        # 只有在深度大于 0 时才启用响应链窗口
        if self.response_chain_depth is not None and self.response_chain_depth > 0:
            self.response_chain = deque()
            chain_mode = f"sliding window (depth={self.response_chain_depth})"
        elif self.response_chain_depth == 0:
            self.response_chain = None
            chain_mode = "independent requests"
        else:
            self.response_chain = None
            chain_mode = "unlimited chain"

        # 初始化探测模型和回退模型链
        self.probe_model = config.get("probe_model", "gpt-4.1-nano-2025-04-14")
        self.model = config["model"]

        # 构建回退模型列表，顺序从便宜到昂贵
        self.probe_fallback_models = [
            "gpt-4.1-nano-2025-04-14",
            "gpt-5-nano-2025-08-07",
            "gpt-4.1-mini-2025-04-14",
            self.model,  # 最终兜底：直接使用主模型
        ]

        # 去重，同时保持原有顺序
        seen = set()
        self.probe_fallback_models = [
            m for m in self.probe_fallback_models if not (m in seen or seen.add(m))
        ]

        # 缓存最近一次已知的 TPM 限额信息
        self._cached_tpm_limit = config["tpm_limit"]
        self._cached_tpm_remaining = config["tpm_limit"]

        # 双阶段确认相关字段
        self.last_confirmed_response_id = None  # 最近一次已确认的 response
        self.unconfirmed_response_id = None  # 尚待确认的 response
        self.last_response_id = None  # 为兼容旧逻辑保留

        self.logger.info(
            f"Initialized OpenAI client: model={config['model']}, "
            f"reasoning={self.is_reasoning_model}, chain_mode={chain_mode}"
        )

        # 初始化 tokenizer，用于精确计数
        try:
            self.encoder = tiktoken.get_encoding("o200k_base")
        except:
            self.encoder = tiktoken.get_encoding("cl100k_base")

    def _delete_response(self, response_id: str) -> None:
        """
        通过 OpenAI API 删除指定响应。

        参数：
            response_id: 待删除响应的 ID

        异常：
            ValueError: 删除时遇到非预期错误
        """
        try:
            result = self.client.responses.delete(response_id)
            # 当前 API 在删除成功时通常返回 `None`
            if result is None:
                self.logger.debug(f"Successfully deleted response {response_id[:12]}")
            elif hasattr(result, "deleted") and result.deleted:
                # 若未来 API 改为返回对象，也兼容处理
                self.logger.debug(f"Successfully deleted response {response_id[:12]}")
            else:
                # 返回格式异常，但不一定真的是错误
                self.logger.warning(f"Delete returned unexpected result: {result}")
        except Exception as e:
            # 若是 404，通常表示响应已删除或本就不存在
            if "404" in str(e) or "not found" in str(e).lower():
                self.logger.debug(f"Response {response_id[:12]} already deleted or doesn't exist")
                # 这种情况不再抛错，视作非关键问题
            else:
                # 其他错误更值得关注，继续向上抛出
                self.logger.warning(f"Failed to delete response {response_id[:12]}: {e}")
                raise ValueError(f"Failed to delete response: {e}") from e

    def _prepare_request_params(
        self,
        instructions: str,
        input_data: str,
        previous_response_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        组装 Responses API 请求参数。

        参数：
            instructions: 系统提示词
            input_data: 用户输入
            previous_response_id: 上一轮响应 ID，用于串联上下文

        返回：
            可直接传给 `responses.create()` 的参数字典
        """
        params = {
            "model": self.config["model"],
            "instructions": instructions,
            "input": input_data,
            "max_output_tokens": self.config["max_completion"],
            "store": True,  # required for Responses API
        }

        # 如存在上一轮响应 ID，则一并带上
        if previous_response_id:
            params["previous_response_id"] = previous_response_id

        # 仅添加非空参数，避免把 `None` 显式传给接口

        # 温度参数：只要配置里给出，就直接传递
        if self.config.get("temperature") is not None:
            params["temperature"] = self.config["temperature"]

        # 推理参数：只在存在时构造 `reasoning` 字段
        reasoning_effort = self.config.get("reasoning_effort")
        reasoning_summary = self.config.get("reasoning_summary")
        if reasoning_effort is not None or reasoning_summary is not None:
            params["reasoning"] = {}
            if reasoning_effort is not None:
                params["reasoning"]["effort"] = reasoning_effort
            if reasoning_summary is not None:
                params["reasoning"]["summary"] = reasoning_summary

        # `verbosity` 是顶层参数，与 `temperature`、`model` 同级
        if self.config.get("verbosity") is not None:
            params["verbosity"] = self.config["verbosity"]

        # `truncation` 用于控制上下文裁剪策略
        if self.truncation is not None:
            params["truncation"] = self.truncation

        return params

    def _clean_json_response(self, response_text: str) -> str:
        """
        清理模型返回中的 Markdown 包裹与其他冗余内容。

        会自动移除：
        - ```json...``` 代码块包裹
        - 不带语言标记的 ```...``` 包裹
        - 首尾多余空白

        参数：
            response_text: 模型返回的原始文本

        返回：
            清理后的文本
        """
        text = response_text.strip()

        # 移除 ```json...``` 包裹
        if text.startswith("```json") and text.endswith("```"):
            text = text[7:-3].strip()  # 去掉开头的 ```json 和结尾的 ```
            self.logger.debug("Removed ```json wrapper from response")

        # 移除普通 ```...``` 包裹
        elif text.startswith("```") and text.endswith("```"):
            text = text[3:-3].strip()  # 去掉开头和结尾的 ```
            self.logger.debug("Removed ``` wrapper from response")

        return text

    def _extract_response_content(self, response) -> str:
        """
        从 Responses API 返回对象中提取文本内容。

        对推理模型，预期结构通常为：
        - `output[0]`：推理内容
        - `output[1]`：最终消息

        对普通模型，通常为：
        - `output[0]`：最终消息
        """
        try:
            # 检查响应状态
            if hasattr(response, "status"):
                # 允许 `completed` 和 `incomplete` 两种状态继续处理
                if response.status not in ["completed", "incomplete"]:
                    raise ValueError(f"Response has unexpected status: {response.status}")

                # 对不完整响应记录警告
                if response.status == "incomplete":
                    reason = None
                    if hasattr(response, "incomplete_details") and response.incomplete_details:
                        reason = getattr(response.incomplete_details, "reason", "unknown")
                    self.logger.warning(
                        f"Response is incomplete (reason: {reason}). "
                        f"This may happen with low max_output_tokens limits."
                    )

            # 检查是否存在输出内容
            if not response.output or len(response.output) == 0:
                raise ValueError("Response has empty output")

            # 按模型类型确定消息所在的索引位置
            if self.is_reasoning_model:
                # 推理模型至少应有两个输出元素：
                # `output[0]` 是推理，`output[1]` 是消息
                if len(response.output) < 2:
                    raise ValueError(
                        f"Reasoning model returned insufficient output items: {len(response.output)}"
                    )
                message_output = response.output[1]
            else:
                # 普通模型的消息通常就在第一个元素
                message_output = response.output[0]

            # 检查输出元素类型
            if not hasattr(message_output, "type") or message_output.type != "message":
                raise ValueError(
                    f"Expected message output, got type: {getattr(message_output, 'type', 'unknown')}"
                )

            # 从 content 中提取文本
            if not hasattr(message_output, "content") or not message_output.content:
                raise ValueError("Message has no content")

            # `content` 是数组，优先提取第一个 `output_text`
            text_content = None
            refusal_content = None

            for content_item in message_output.content:
                if hasattr(content_item, "type"):
                    if content_item.type == "output_text":
                        if hasattr(content_item, "text"):
                            text_content = content_item.text
                            break
                    elif content_item.type == "refusal":
                        if hasattr(content_item, "refusal"):
                            refusal_content = content_item.refusal

            # 若模型明确拒答，优先抛出
            if refusal_content is not None:
                raise ValueError(f"Model refused to respond: {refusal_content}")

            if text_content is None:
                raise ValueError("No text content found in message")

            # 清理可能存在的 Markdown 包裹
            cleaned_text = self._clean_json_response(text_content)

            return cleaned_text

        except Exception as e:
            self.logger.error(f"Failed to extract response content: {e}")
            self.logger.debug(f"Response structure: {response}")
            raise

    def _extract_usage_info(self, response) -> ResponseUsage:
        """
        提取 token 使用信息。

        参数：
            response: OpenAI API 返回的响应对象

        返回：
            包含 token 用量的 `ResponseUsage`
        """
        try:
            usage = response.usage
            reasoning_tokens = 0

            # 若返回中带有推理 token 统计，则一并提取
            if hasattr(usage, "output_tokens_details") and usage.output_tokens_details:
                reasoning_tokens = getattr(usage.output_tokens_details, "reasoning_tokens", 0)

            return ResponseUsage(
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                total_tokens=usage.total_tokens,
                reasoning_tokens=reasoning_tokens,
            )
        except AttributeError as e:
            self.logger.warning(f"Could not extract usage info: {e}")
            return ResponseUsage(0, 0, 0, 0)

    def _update_tpm_via_probe(self) -> None:
        """
        通过探测请求获取当前限额信息，并支持按回退链切换模型。

        对 Kimi API 不执行该探测逻辑。
        """
        if self.use_chat_completions:
            self.logger.debug("TPM probe disabled for Kimi API")
            return

        self.logger.debug("Executing TPM probe request")

        # 优先尝试探测模型，再按回退链依次尝试
        models_to_try = [self.probe_model] + self.probe_fallback_models

        for model in models_to_try:
            # 跳过回退链中的重复模型
            if (
                models_to_try.index(model) > 0
                and model in models_to_try[: models_to_try.index(model)]
            ):
                continue

            try:
                self.logger.debug(f"Trying probe with model: {model}")

                # 使用 `with_raw_response` 以便读取响应头
                raw = self.client.responses.with_raw_response.create(
                    model=model,
                    input="2+2=?",  # 简单算术题，用作轻量探测
                    max_output_tokens=20,  # 最低需要 16，这里留一点缓冲
                    temperature=0.1,  # 尽量降低随机性
                    background=False,  # 必须走同步模式
                    store=False,  # 探测请求不需要持久化
                )

                # 若本次是通过回退模型成功，则更新当前探测模型
                if model != self.probe_model:
                    self.logger.info(f"Probe model fallback: {self.probe_model} → {model}")
                    self.probe_model = model

                # 提取响应头
                headers = dict(raw.headers)

                # 更新 TPM 限额状态
                self.tpm_bucket.update_from_headers(headers)

                # 缓存最新限额信息，供后续回退使用
                if "x-ratelimit-limit-tokens" in headers:
                    self._cached_tpm_limit = int(
                        headers.get("x-ratelimit-limit-tokens", self._cached_tpm_limit)
                    )
                if "x-ratelimit-remaining-tokens" in headers:
                    self._cached_tpm_remaining = int(
                        headers.get("x-ratelimit-remaining-tokens", self._cached_tpm_remaining)
                    )

                # 尝试删除这次探测请求生成的响应
                parsed = raw.parse()
                if parsed and hasattr(parsed, "id"):
                    try:
                        self.client.responses.delete(parsed.id)
                    except Exception as del_err:
                        self.logger.debug(f"Could not delete probe response: {del_err}")

                self.logger.debug(
                    f"TPM probe successful: remaining={self.tpm_bucket.remaining_tokens}, "
                    f"reset_time={self.tpm_bucket.reset_time}"
                )

                return  # 探测成功，直接结束

            except Exception as e:
                error_str = str(e).lower()
                if "model" in error_str or "404" in error_str or "not found" in error_str:
                    self.logger.warning(f"Probe model {model} unavailable: {e}")
                    continue  # 继续尝试下一个模型
                else:
                    # 其他错误例如网络或鉴权异常，不继续回退
                    self.logger.error(f"Probe request failed: {e}")
                    break

        # 全部探测模型都失败时，退回到缓存的限额信息
        self.logger.warning(
            f"All probe models failed, using cached TPM limits: {self._cached_tpm_limit}"
        )
        self.tpm_bucket.remaining_tokens = self._cached_tpm_remaining
        self.tpm_bucket.initial_limit = self._cached_tpm_limit

    def _create_response_async(
        self,
        instructions: str,
        input_data: str,
        previous_response_id: Optional[str] = None,
        is_repair: bool = False,
    ) -> Tuple[str, str, ResponseUsage]:
        """
        以异步轮询方式创建响应。

        这里会先通过 `background=True` 立即拿到 `response_id`，
        再通过轮询持续跟踪生成状态。

        参数：
            instructions: 系统提示词
            input_data: 用户输入，可以是文本或 JSON
            previous_response_id: 上一轮响应 ID，用于串联上下文
            is_repair: 若为 `True`，则不把本次 `response_id` 加入响应链

        返回：
            `(response_text, response_id, usage_info)` 元组

        异常：
            TimeoutError: 总超时时间已到
            IncompleteResponseError: 响应状态为 `incomplete`
            ValueError: 响应状态为 `failed` 或模型拒答
        """
        # 自动清理遗留的未确认响应
        if self.unconfirmed_response_id and not is_repair:
            self.logger.warning(
                f"Previous response {self.unconfirmed_response_id[:12]} was never confirmed, discarding"
            )
            self.unconfirmed_response_id = None

        # `response_chain_depth == 0` 时，按独立请求模式处理
        if self.response_chain_depth == 0:
            previous_response_id = None
            self.logger.debug("Using independent request mode (response_chain_depth=0)")
        # 按常规方式组装请求参数
        params = self._prepare_request_params(instructions, input_data, previous_response_id)

        # 必须启用后台模式，才能先拿到 `response_id`
        params["background"] = True

        # 从配置读取上下文上限，未配置时使用默认值
        max_context_tokens = self.config.get("max_context_tokens", 128000)

        # 结合历史上下文重新估算 token 数
        if self.last_usage and previous_response_id:
            # 以前一轮请求的 `input_tokens` 作为基础，这里面已含历史上下文
            base_context_tokens = self.last_usage.input_tokens

            # 当前只需补上新增输入的 token
            new_content_tokens = len(self.encoder.encode(input_data))

            # 估算新的上下文总量
            estimated_input_tokens = base_context_tokens + new_content_tokens

            # 检查是否接近上下文上限；OpenAI 可能会按该上限自动截断
            if estimated_input_tokens > max_context_tokens:
                self.logger.warning(
                    f"Context approaching limit: {estimated_input_tokens} tokens "
                    f"(max: {max_context_tokens}). Old content may be truncated by OpenAI."
                )
                # 为了更准确地估算 TPM，截断到上限值
                estimated_input_tokens = max_context_tokens
        else:
            # 首次请求，或当前没有 `previous_response_id`
            full_prompt = instructions + "\n\n" + input_data
            estimated_input_tokens = len(self.encoder.encode(full_prompt))

        # 基于输入与最大输出量估算本次总 token 需求
        required_tokens = estimated_input_tokens + self.config["max_completion"]

        # 记录调试日志
        self.logger.debug(
            f"Token estimation: estimated_input={estimated_input_tokens}, "
            f"with_output={required_tokens}, previous_id={previous_response_id is not None}, "
            f"max_context={max_context_tokens}"
        )

        # Kimi 场景下跳过 TPM 探测与本地等待逻辑
        if not self.use_chat_completions:
            # 正式请求前先做一次探测
            # 异步模式下 OpenAI 通常不会返回限额响应头，因此需要靠探测补齐信息
            self._update_tpm_via_probe()

            # 按安全裕量检查 token 是否足够
            safety_margin = self.config.get("tpm_safety_margin", 0.15)
            self.tpm_bucket.wait_if_needed(required_tokens, safety_margin)

        retry_count = 0
        last_exception = None

        while retry_count <= self.config["max_retries"]:
            try:
                self.logger.debug(
                    f"Async API request attempt {retry_count + 1}: model={params['model']}, "
                    f"estimated_tokens={required_tokens}, previous_response_id={params.get('previous_response_id')}"
                )

                # 第一步：创建后台请求
                raw_initial = self.client.responses.with_raw_response.create(**params)
                # initial_headers = raw_initial.headers  # 当前未使用
                initial_response = raw_initial.parse()
                response_id = initial_response.id

                self.logger.info(f"Background response created: {response_id[:8]}...")

                # 从初始响应头更新 TPM 信息
                # 目前异步模式下通常拿不到限额头，因此先保留注释
                # if initial_headers:
                #    self.tpm_bucket.update_from_headers(initial_headers)

                # 第二步：进入轮询
                start_time = time.time()
                poll_count = 0
                poll_interval = self.config.get("poll_interval", 5)

                while True:
                    elapsed = time.time() - start_time

                    # 检查硬超时
                    if elapsed > self.config["timeout"]:
                        self.logger.warning(
                            f"Response generation exceeded timeout ({self.config['timeout']}s), cancelling..."
                        )
                        try:
                            self.client.responses.cancel(response_id)
                            self.logger.info(f"Successfully cancelled response {response_id[:12]}")
                        except Exception as e:
                            # 可能出现竞争态：响应也许已经完成或失败
                            self.logger.debug(f"Could not cancel {response_id[:12]}: {e}")

                        raise TimeoutError(
                            f"Response generation exceeded {self.config['timeout']}s timeout"
                        )

                    # 获取当前状态
                    try:
                        raw_status = self.client.responses.with_raw_response.retrieve(response_id)
                        # status_headers = raw_status.headers  # 当前未使用
                        response = raw_status.parse()
                    except Exception as e:
                        self.logger.error(f"Failed to retrieve response status: {e}")
                        raise

                    # 从状态查询响应头更新 TPM 信息
                    # 目前异步模式下通常拿不到限额头，因此先保留注释
                    # if status_headers:
                    #     self.tpm_bucket.update_from_headers(status_headers)

                    # 处理不同状态
                    status = response.status

                    if status == "completed":
                        # 成功完成
                        self.logger.info(f"Response {response_id[:12]} completed successfully")

                        # 提取结果内容
                        response_text = self._extract_response_content(response)
                        usage_info = self._extract_usage_info(response)

                        # 双阶段确认：先记录为未确认响应；修复模式除外
                        if not is_repair:
                            # 先暂存为未确认响应
                            self.unconfirmed_response_id = response_id
                            # 不更新 `last_confirmed_response_id`
                            # 不修改 `response_chain`
                            # 不删除旧响应

                            self.logger.debug(f"Response {response_id[:12]} awaiting confirmation")
                        else:
                            # 修复请求不需要确认阶段
                            self.logger.debug("Repair response - no confirmation needed")

                        self.logger.debug(
                            f"Async response success: id={response_id}, "
                            f"tokens={usage_info.total_tokens} "
                            f"(reasoning: {usage_info.reasoning_tokens})"
                        )

                        # 保存用量，供下一轮请求估算上下文
                        self.last_usage = usage_info

                        return response_text, response_id, usage_info

                    elif status == "incomplete":
                        # 严重问题：响应被截断
                        reason = "unknown"
                        if hasattr(response, "incomplete_details") and response.incomplete_details:
                            reason = getattr(response.incomplete_details, "reason", "unknown")

                        # 尽量提取部分信息用于日志记录
                        partial_tokens = 0
                        if hasattr(response, "usage") and response.usage:
                            partial_tokens = response.usage.output_tokens

                        self.logger.error(
                            f"Response {response_id[:12]} incomplete: {reason}. "
                            f"Generated {partial_tokens} tokens before hitting limit."
                        )

                        # 同时输出到终端
                        current_time = datetime.now().strftime("%H:%M:%S")
                        print(f"[{current_time}] ERROR    | ❌ Response incomplete: {reason}")
                        print(
                            f"[{current_time}] ERROR    |    Generated only {partial_tokens} tokens"
                        )

                        # 对推理模型而言，这种情况更需要提醒
                        if self.is_reasoning_model and reason == "max_output_tokens":
                            current_time = datetime.now().strftime("%H:%M:%S")
                            print(
                                f"[{current_time}] HINT     | 💡 Reasoning model needs more tokens. "
                                f"Current limit: {self.config['max_completion']}"
                            )
                            print(
                                f"[{current_time}] HINT     | 💡 Consider increasing max_completion or enabling truncation='auto'"
                            )

                        # 对 `incomplete` 不做重试，直接抛出
                        raise IncompleteResponseError(
                            f"Response generation incomplete ({reason}). "
                            f"Generated only {partial_tokens} tokens. "
                            f"Context size: {estimated_input_tokens} tokens."
                        )

                    elif status == "failed":
                        # 生成阶段失败
                        error_msg = "Unknown error"
                        if hasattr(response, "error") and response.error:
                            error_msg = getattr(response.error, "message", str(response.error))

                        self.logger.error(f"Response {response_id[:12]} failed: {error_msg}")

                        raise ValueError(f"Response generation failed: {error_msg}")

                    elif status == "cancelled":
                        # 正常情况下不应发生，除非前面主动取消
                        self.logger.error(f"Response {response_id[:12]} was cancelled unexpectedly")
                        raise ValueError("Response was cancelled")

                    # 兼容 OpenAI 目前会返回的 `in_progress` 状态
                    elif status == "queued" or status == "in_progress":
                        # 初始状态只提示一次
                        if poll_count == 0:
                            current_time = datetime.now().strftime("%H:%M:%S")
                            emoji = "⏳" if status == "queued" else "⚙️"
                            print(
                                f"[{current_time}] QUEUE    | {emoji} Response {response_id[:12]}... {status}"
                            )

                        # 每 3 次轮询输出一次进度
                        elif poll_count > 0 and poll_count % 3 == 0:
                            elapsed_time = int(time.time() - start_time)
                            current_time = datetime.now().strftime("%H:%M:%S")

                            # 格式化已耗时
                            if elapsed_time < 60:
                                time_str = f"{elapsed_time}s"
                            else:
                                minutes = elapsed_time // 60
                                seconds = elapsed_time % 60
                                time_str = f"{minutes}m {seconds}s"

                            emoji = "⏳" if status == "queued" else "⚙️"
                            print(f"[{current_time}] PROGRESS | {emoji} Elapsed: {time_str}")

                        # 动态调整轮询间隔
                        if poll_count < 3:
                            time.sleep(2)  # 前 3 次快速检查
                        else:
                            time.sleep(poll_interval)  # 之后使用配置中的轮询间隔

                        poll_count += 1
                        continue

                    else:
                        # 未知状态
                        self.logger.error(f"Unknown response status: {status}")
                        raise ValueError(f"Unknown response status: {status}")

            except IncompleteResponseError as e:
                # 对不完整响应不做重试，直接抛出
                self.logger.error(f"Response incomplete, not retrying: {e}")
                raise e

            except openai.RateLimitError as e:
                # 限流错误允许重试
                retry_count += 1
                if retry_count > self.config["max_retries"]:
                    self.logger.error(f"Error after all retries: {type(e).__name__}: {e}")
                    raise e

                wait_time = 20 * (2 ** (retry_count - 1))
                self.logger.warning(
                    f"{type(e).__name__}, retry {retry_count}/{self.config['max_retries']} in {wait_time}s"
                )
                current_time = datetime.now().strftime("%H:%M:%S")
                print(
                    f"[{current_time}] RETRY    | ⏳ Waiting {wait_time}s before retry {retry_count}/{self.config['max_retries']}..."
                )
                time.sleep(wait_time)
                last_exception = e

            except TimeoutError as e:
                # 超时不重试，直接抛出
                raise e

            except Exception as e:
                # 其他错误也允许按策略重试
                retry_count += 1
                if retry_count > self.config["max_retries"]:
                    self.logger.error(f"Error after all retries: {type(e).__name__}: {e}")
                    raise e

                wait_time = 20 * (2 ** (retry_count - 1))
                self.logger.warning(
                    f"{type(e).__name__}, retry {retry_count}/{self.config['max_retries']} in {wait_time}s: {e}"
                )
                time.sleep(wait_time)
                last_exception = e

        # 执行到这里表示所有重试都已耗尽
        raise last_exception or Exception("Max retries exceeded")

    def _create_chat_completion(
        self,
        instructions: str,
        input_data: str,
        previous_response_id: Optional[str] = None,
        is_repair: bool = False,
    ) -> Tuple[str, str, ResponseUsage]:
        """通过 Chat Completions API 创建响应，主要用于 Kimi。"""
        if self.unconfirmed_response_id and not is_repair:
            self.logger.warning("Previous response was never confirmed, discarding")
            self.unconfirmed_response_id = None

        if self.response_chain_depth == 0:
            previous_response_id = None
            self.logger.debug("Using independent request mode")

        messages = []
        if instructions:
            messages.append({"role": "system", "content": instructions})
        messages.append({"role": "user", "content": input_data})

        full_prompt = instructions + "\n\n" + input_data if instructions else input_data
        estimated_input_tokens = len(self.encoder.encode(full_prompt))
        required_tokens = estimated_input_tokens + self.config["max_completion"]

        self.logger.debug(
            f"Token estimation: estimated_input={estimated_input_tokens}, "
            f"with_output={required_tokens}"
        )

        retry_count = 0
        last_exception = None

        while retry_count <= self.config["max_retries"]:
            try:
                self.logger.debug(
                    f"Chat Completions request attempt {retry_count + 1}: model={self.config['model']}"
                )

                params = {
                    "model": self.config["model"],
                    "messages": messages,
                    "max_tokens": self.config["max_completion"],
                }

                if self.config.get("temperature") is not None:
                    params["temperature"] = self.config["temperature"]

                start_time = time.time()
                response = self.client.chat.completions.create(**params)
                elapsed = time.time() - start_time

                self.logger.info(f"Response completed in {elapsed:.1f}s")

                if not response.choices or len(response.choices) == 0:
                    raise ValueError("Response has no choices")

                choice = response.choices[0]
                if not hasattr(choice, "message") or not choice.message:
                    raise ValueError("Choice has no message")

                if hasattr(choice.message, "refusal") and choice.message.refusal:
                    raise ValueError(f"Model refused to respond: {choice.message.refusal}")

                if not hasattr(choice.message, "content") or not choice.message.content:
                    raise ValueError("Message has no content")

                cleaned_text = self._clean_json_response(choice.message.content)

                try:
                    usage = response.usage
                    usage_info = ResponseUsage(
                        input_tokens=usage.prompt_tokens,
                        output_tokens=usage.completion_tokens,
                        total_tokens=usage.total_tokens,
                        reasoning_tokens=0
                    )
                except AttributeError as e:
                    self.logger.warning(f"Could not extract usage info: {e}")
                    usage_info = ResponseUsage(0, 0, 0, 0)

                response_id = f"kimi-{int(time.time())}"

                if not is_repair:
                    self.unconfirmed_response_id = response_id

                self.logger.debug(
                    f"Response success: id={response_id}, "
                    f"tokens={usage_info.total_tokens}"
                )

                self.last_usage = usage_info
                return cleaned_text, response_id, usage_info

            except openai.RateLimitError as e:
                retry_count += 1
                if retry_count > self.config["max_retries"]:
                    self.logger.error(f"Error after all retries: {type(e).__name__}: {e}")
                    raise e

                wait_time = 20 * (2 ** (retry_count - 1))
                self.logger.warning(
                    f"{type(e).__name__}, retry {retry_count}/{self.config['max_retries']} in {wait_time}s"
                )
                current_time = datetime.now().strftime("%H:%M:%S")
                print(
                    f"[{current_time}] RETRY    | ⏳ Waiting {wait_time}s before retry {retry_count}/{self.config['max_retries']}..."
                )
                time.sleep(wait_time)
                last_exception = e

            except Exception as e:
                retry_count += 1
                if retry_count > self.config["max_retries"]:
                    self.logger.error(f"Error after all retries: {type(e).__name__}: {e}")
                    raise e

                wait_time = 20 * (2 ** (retry_count - 1))
                self.logger.warning(
                    f"{type(e).__name__}, retry {retry_count}/{self.config['max_retries']} in {wait_time}s: {e}"
                )
                time.sleep(wait_time)
                last_exception = e

        raise last_exception or Exception("Max retries exceeded")

    def create_response(
        self,
        instructions: str,
        input_data: str,
        previous_response_id: Optional[str] = None,
        is_repair: bool = False,
    ) -> Tuple[str, str, ResponseUsage]:
        """
        通过 OpenAI Responses API 或 Chat Completions 创建响应。

        该方法会自动完成以下工作：
        - 管理 `previous_response_id`，用于保持上下文
        - 结合安全裕量检查限额
        - 在错误场景下执行指数退避重试
        - 处理推理模型的专有参数
        - 根据响应头更新 TPM 状态
        - 按配置管理响应链深度

        参数：
            instructions: 系统提示词
            input_data: 用户输入，可以是文本或 JSON
            previous_response_id: 上一轮响应 ID；若未提供，则使用缓存的 `last_response_id`
            is_repair: 若为 `True`，则本次响应不会加入响应链

        返回：
            `(response_text, response_id, usage_info)` 元组
            - `response_text`：模型返回文本
            - `response_id`：可供后续串联上下文使用的响应 ID
            - `usage_info`：token 使用信息

        异常：
            `openai.RateLimitError`：重试后仍触发限流
            `openai.APIError`：重试后仍然出现 API 错误
            `ValueError`：响应结构异常或模型拒答
            `IncompleteResponseError`：响应不完整，且不会重试

        示例：
            >>> # 简单请求
            >>> text, resp_id, usage = client.create_response(
            ...     "You are a helpful assistant",
            ...     "What is 2+2?"
            ... )
            >>> print(f"Response: {text}")
            >>> print(f"Used {usage.total_tokens} tokens")
            >>>
            >>> # 带上下文的连续请求
            >>> text2, resp_id2, usage2 = client.create_response(
            ...     "Continue the conversation",
            ...     "And what is 3+3?",
            ...     previous_response_id=resp_id
            ... )
        """
        # 优先使用显式传入的 `previous_response_id`，否则回退到缓存值
        if previous_response_id is None:
            previous_response_id = self.last_response_id

        # Kimi 场景改走 Chat Completions
        if self.use_chat_completions:
            return self._create_chat_completion(
                instructions, input_data, previous_response_id, is_repair
            )

        # OpenAI 侧统一走异步轮询实现
        return self._create_response_async(
            instructions, input_data, previous_response_id, is_repair
        )

    def repair_response(
        self, instructions: str, input_data: str, previous_response_id: Optional[str] = None
    ) -> Tuple[str, str, ResponseUsage]:
        """
        基于指定 `previous_response_id` 发起修复请求。

        这是一个纯传输层方法，本质上会调用 `create_response(..., is_repair=True)`。
        修复所需的特殊提示词，例如要求输出合法 JSON，应由调用方自行传入。

        重要说明：修复请求不会加入响应链。

        参数：
            instructions: 系统提示词，调用方应自行补入修复相关要求
            input_data: 用户输入
            previous_response_id: 用于修复上下文的上一轮响应 ID；
                若为空，则为兼容旧逻辑会退回到 `last_confirmed_response_id`

        返回：
            `(response_text, response_id, usage_info)` 元组
            具体含义与 `create_response()` 一致

        示例：
            >>> # 回退到上一条成功响应后发起修复
            >>> repair_text, repair_id, usage = client.repair_response(
            ...     instructions="Return valid JSON\n" + original_prompt,
            ...     input_data=data,
            ...     previous_response_id=last_successful_id
            ... )
        """
        # 若未显式指定，则使用最近一次已确认的响应
        if previous_response_id is None:
            previous_response_id = self.last_confirmed_response_id
            self.logger.debug(
                f"Repair using last confirmed response: {previous_response_id[:12] if previous_response_id else 'None'}"
            )

        # 通过 `is_repair=True` 转交给通用创建逻辑
        return self.create_response(instructions, input_data, previous_response_id, is_repair=True)

    def confirm_response(self) -> None:
        """
        确认最近一次未确认响应为有效结果。

        该方法应在响应内容校验通过后调用。
        它会更新响应链，并在需要时删除旧响应。

        说明：
            如果当前没有未确认响应，则该方法不会执行任何操作。
            可以安全地重复调用。
        """
        if self.unconfirmed_response_id is None:
            self.logger.debug("No unconfirmed response to confirm")
            return

        response_id = self.unconfirmed_response_id
        self.logger.debug(f"Confirming response {response_id[:12]}")

        # 更新已确认响应 ID
        self.last_confirmed_response_id = response_id
        self.last_response_id = response_id  # 兼容旧逻辑

        # 到这里才可以安全更新响应链
        if self.response_chain is not None and self.response_chain_depth > 0:
            self.response_chain.append(response_id)
            self.logger.debug(
                f"Added {response_id[:12]} to chain (size: {len(self.response_chain)})"
            )

            # 仅在确认之后才删除旧响应
            while len(self.response_chain) > self.response_chain_depth:
                old_response_id = self.response_chain.popleft()
                try:
                    self._delete_response(old_response_id)
                    self.logger.info(
                        f"Deleted old response {old_response_id[:12]} from chain "
                        f"(new chain size: {len(self.response_chain)})"
                    )
                except Exception as e:
                    self.logger.warning(
                        f"Failed to delete old response {old_response_id[:12]}: {e}"
                    )

        # 清空未确认状态
        self.unconfirmed_response_id = None
        self.logger.debug(f"Response {response_id[:12]} confirmed and chain updated")
