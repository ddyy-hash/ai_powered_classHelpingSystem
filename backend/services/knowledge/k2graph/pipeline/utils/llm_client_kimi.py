"""
LLM Client for working with Kimi (Chat Completions API).

This is a simplified version for Kimi API compatibility.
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
    Structure for tracking used tokens.
    """
    input_tokens: int
    output_tokens: int
    total_tokens: int
    reasoning_tokens: int = 0


class TPMBucket:
    """
    Simple TPM limit control (simplified for Kimi).
    """
    def __init__(self, initial_limit: int):
        self.initial_limit = initial_limit
        self.remaining_tokens = initial_limit
        self.reset_time = None
        self.logger = logging.getLogger(__name__)

    def update_from_headers(self, headers: Dict[str, str]) -> None:
        pass

    def wait_if_needed(self, required_tokens: int, safety_margin: float = 0.15) -> None:
        pass


class IncompleteResponseError(Exception):
    """Raised when response generation is incomplete."""
    pass


class OpenAIClient:
    """
    Client for working with Kimi API via Chat Completions.
    """

    def __init__(self, config: Dict[str, Any]):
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

        self.last_response_id: Optional[str] = None
        self.last_usage: Optional[ResponseUsage] = None

        if "is_reasoning" not in config:
            raise ValueError("Parameter 'is_reasoning' is required in config")
        self.is_reasoning_model = config["is_reasoning"]

        self.response_chain_depth = config.get("response_chain_depth")
        self.truncation = config.get("truncation")

        if self.response_chain_depth is not None and self.response_chain_depth > 0:
            self.response_chain = deque()
            chain_mode = f"sliding window (depth={self.response_chain_depth})"
        elif self.response_chain_depth == 0:
            self.response_chain = None
            chain_mode = "independent requests"
        else:
            self.response_chain = None
            chain_mode = "unlimited chain"

        self.probe_model = config.get("probe_model", "moonshot-v1-128k")
        self.model = config["model"]

        self._cached_tpm_limit = config["tpm_limit"]
        self._cached_tpm_remaining = config["tpm_limit"]

        self.last_confirmed_response_id = None
        self.unconfirmed_response_id = None
        self.last_response_id = None

        self.logger.info(
            f"Initialized Kimi client: model={config['model']}, "
            f"reasoning={self.is_reasoning_model}, chain_mode={chain_mode}"
        )

        try:
            self.encoder = tiktoken.get_encoding("o200k_base")
        except:
            self.encoder = tiktoken.get_encoding("cl100k_base")

    def _clean_json_response(self, response_text: str) -> str:
        text = response_text.strip()
        if text.startswith("```json") and text.endswith("```"):
            text = text[7:-3].strip()
            self.logger.debug("Removed ```json wrapper from response")
        elif text.startswith("```") and text.endswith("```"):
            text = text[3:-3].strip()
            self.logger.debug("Removed ``` wrapper from response")
        return text

    def _extract_response_content(self, response) -> str:
        try:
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
            return cleaned_text

        except Exception as e:
            self.logger.error(f"Failed to extract response content: {e}")
            self.logger.debug(f"Response structure: {response}")
            raise

    def _extract_usage_info(self, response) -> ResponseUsage:
        try:
            usage = response.usage
            return ResponseUsage(
                input_tokens=usage.prompt_tokens,
                output_tokens=usage.completion_tokens,
                total_tokens=usage.total_tokens,
                reasoning_tokens=0
            )
        except AttributeError as e:
            self.logger.warning(f"Could not extract usage info: {e}")
            return ResponseUsage(0, 0, 0, 0)

    def _update_tpm_via_probe(self) -> None:
        pass

    def _create_response_async(
        self,
        instructions: str,
        input_data: str,
        previous_response_id: Optional[str] = None,
        is_repair: bool = False,
    ) -> Tuple[str, str, ResponseUsage]:
        if self.unconfirmed_response_id and not is_repair:
            self.logger.warning(
                f"Previous response was never confirmed, discarding"
            )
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
                    f"API request attempt {retry_count + 1}: model={self.config['model']}"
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

                response_text = self._extract_response_content(response)
                usage_info = self._extract_usage_info(response)
                response_id = f"kimi-{int(time.time())}"

                if not is_repair:
                    self.unconfirmed_response_id = response_id

                self.logger.debug(
                    f"Response success: id={response_id}, "
                    f"tokens={usage_info.total_tokens}"
                )

                self.last_usage = usage_info
                return response_text, response_id, usage_info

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
        if previous_response_id is None:
            previous_response_id = self.last_response_id
        return self._create_response_async(
            instructions, input_data, previous_response_id, is_repair
        )

    def repair_response(
        self, instructions: str, input_data: str, previous_response_id: Optional[str] = None
    ) -> Tuple[str, str, ResponseUsage]:
        if previous_response_id is None:
            previous_response_id = self.last_confirmed_response_id
            self.logger.debug(
                f"Repair using last confirmed response: {previous_response_id[:12] if previous_response_id else 'None'}"
            )
        return self.create_response(instructions, input_data, previous_response_id, is_repair=True)

    def confirm_response(self) -> None:
        if self.unconfirmed_response_id is None:
            self.logger.debug("No unconfirmed response to confirm")
            return

        response_id = self.unconfirmed_response_id
        self.logger.debug(f"Confirming response {response_id[:12]}")

        self.last_confirmed_response_id = response_id
        self.last_response_id = response_id

        if self.response_chain is not None and self.response_chain_depth > 0:
            self.response_chain.append(response_id)
            self.logger.debug(
                f"Added {response_id[:12]} to chain (size: {len(self.response_chain)})"
            )
            while len(self.response_chain) > self.response_chain_depth:
                old_response_id = self.response_chain.popleft()
                self.logger.info(
                    f"Removed old response from chain (new chain size: {len(self.response_chain)})"
                )

        self.unconfirmed_response_id = None
        self.logger.debug(f"Response {response_id[:12]} confirmed and chain updated")
