"""Tavily 搜索接口封装。"""

from typing import Any, Dict

import httpx


# 默认 API Key，由部署环境或运行时配置覆盖。
DEFAULT_TAVILY_API_KEY = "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"

# Tavily 接口地址。
TAVILY_API_URL = "https://api.tavily.com/search"


class TavilyClient:
    """Tavily 搜索客户端。"""

    def __init__(self, api_key: str = None):
        self.api_key = api_key or DEFAULT_TAVILY_API_KEY
        self.timeout = httpx.Timeout(30.0, connect=10.0)

    async def search(
        self,
        query: str,
        max_results: int = 10,
        include_answer: bool = False,
        include_raw_content: bool = False,
        include_images: bool = False,
        search_depth: str = "basic",
    ) -> Dict[str, Any]:
        """
        执行 Tavily 搜索。

        参数说明：
        - query：搜索查询文本
        - max_results：最大返回结果数，范围为 1 到 20
        - include_answer：是否附带 AI 生成的摘要答案
        - include_raw_content：是否附带原始网页内容
        - include_images：是否附带图片结果
        - search_depth：搜索深度，可选值为 `basic` 或 `advanced`

        返回字段：
        - success：请求是否成功
        - answer：摘要答案
        - results：搜索结果列表
        - images：图片结果列表
        - response_time：接口响应时间
        """
        if not self.api_key:
            return {
                "success": False,
                "error": "Tavily API key not configured",
            }

        payload = {
            "api_key": self.api_key,
            "query": query,
            "max_results": min(max_results, 20),
            "include_answer": include_answer,
            "include_raw_content": include_raw_content,
            "include_images": include_images,
            "search_depth": search_depth,
        }

        try:
            print(f"[DEBUG TavilyClient.search] Sending request to {TAVILY_API_URL}", flush=True)
            print(f"[DEBUG TavilyClient.search] Payload: {payload}", flush=True)

            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    TAVILY_API_URL,
                    json=payload,
                    headers={"Content-Type": "application/json"},
                )

                print(f"[DEBUG TavilyClient.search] Response status: {response.status_code}", flush=True)
                print(f"[DEBUG TavilyClient.search] Response body: {response.text[:500]}", flush=True)

                if response.status_code == 200:
                    data = response.json()
                    return {
                        "success": True,
                        "answer": data.get("answer"),
                        "results": data.get("results", []),
                        "images": data.get("images", []),
                        "response_time": data.get("response_time", 0),
                    }
                if response.status_code == 401:
                    return {
                        "success": False,
                        "error": "Invalid API key",
                    }
                if response.status_code == 429:
                    return {
                        "success": False,
                        "error": "Rate limit exceeded",
                    }

                error_detail = response.text
                print(
                    f"[ERROR TavilyClient.search] API error {response.status_code}: {error_detail}",
                    flush=True,
                )
                return {
                    "success": False,
                    "error": f"API error {response.status_code}: {error_detail[:200]}",
                }

        except httpx.TimeoutException:
            print("[ERROR TavilyClient.search] Request timeout", flush=True)
            return {
                "success": False,
                "error": "Request timeout",
            }
        except httpx.RequestError as exc:
            print(f"[ERROR TavilyClient.search] Request error: {exc}", flush=True)
            return {
                "success": False,
                "error": f"Request error: {str(exc)}",
            }
        except Exception as exc:
            import traceback

            print(f"[ERROR TavilyClient.search] Unexpected error: {traceback.format_exc()}", flush=True)
            return {
                "success": False,
                "error": str(exc),
            }

    async def search_with_context(
        self,
        query: str,
        max_results: int = 10,
    ) -> Dict[str, Any]:
        """
        执行带摘要答案的搜索。

        该方法适合作为默认搜索入口，会自动开启摘要生成。
        """
        return await self.search(
            query=query,
            max_results=max_results,
            include_answer=True,
            search_depth="basic",  # 开发用密钥默认只使用基础检索深度
        )


# 全局客户端实例。
tavily_client = TavilyClient()


async def tavily_search(
    query: str,
    max_results: int = 10,
    api_key: str = None,
) -> Dict[str, Any]:
    """
    Tavily 搜索快捷函数。

    参数说明：
    - query：搜索查询文本
    - max_results：最大返回结果数
    - api_key：可选的 API Key
    """
    client = TavilyClient(api_key) if api_key else tavily_client
    return await client.search_with_context(query, max_results)
