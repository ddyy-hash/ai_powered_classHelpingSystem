from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
for entry in (str(REPO_ROOT), str(BACKEND_ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from common.integration.kimi import kimi_client  # noqa: E402
from services.data.homework_review.main import extract_pdf_text  # noqa: E402


async def main() -> None:
    java_path = Path("/root/autodl-tmp/java_case_review_input/SpaceControlCenter.java")
    pdf_path = Path("/root/autodl-tmp/java_case_review_input/assignment.pdf")

    code_text = java_path.read_text(encoding="utf-8")
    question_excerpt = (await extract_pdf_text(pdf_path.read_bytes(), str(pdf_path)))[:4000]

    system_prompt = (
        "You are a strict but fair Java OOP instructor. "
        "Review the student code against the assignment context and output only one JSON object."
    )
    full_prompt = (
        "Assignment excerpt from PDF:\n"
        f"{question_excerpt}\n\n"
        "Student submission file: SpaceControlCenter.java\n"
        "Code:\n"
        f"{code_text}\n\n"
        "Return strict JSON only with keys score,total_score,summary,issues. "
        "Each issue must include description,severity,location,anchor_snippet,suggestion."
    )
    code_only_prompt = (
        "Student submission file: SpaceControlCenter.java\n"
        "Code:\n"
        f"{code_text}\n\n"
        "Return strict JSON only with keys score,total_score,summary,issues. "
        "Each issue must include description,severity,location,anchor_snippet,suggestion."
    )

    async def run_case(label: str, prompt: str, max_tokens: int, extra: dict | None = None) -> None:
        result = await kimi_client.chat(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            model="kimi-k2.5",
            max_tokens=max_tokens,
            **(extra or {}),
        )
        message = (result.get("choices") or [{}])[0].get("message", {}) if isinstance(result, dict) else {}
        usage = result.get("usage", {}) if isinstance(result, dict) else {}
        summary = {
            "label": label,
            "content_len": len(message.get("content", "") or ""),
            "reasoning_len": len(message.get("reasoning_content", "") or ""),
            "content_preview": (message.get("content", "") or "")[:200],
            "reasoning_preview": (message.get("reasoning_content", "") or "")[:200],
            "finish_reason": (result.get("choices") or [{}])[0].get("finish_reason") if isinstance(result, dict) else None,
            "completion_tokens": usage.get("completion_tokens"),
            "prompt_tokens": usage.get("prompt_tokens"),
            "error": result.get("error") if isinstance(result, dict) else None,
        }
        print(json.dumps(summary, ensure_ascii=False))

    await run_case("full_prompt_4096", full_prompt, 4096)
    await run_case("full_prompt_8192", full_prompt, 8192)
    await run_case("full_prompt_jsonfmt", full_prompt, 4096, {"response_format": {"type": "json_object"}})
    await run_case("code_only_4096", code_only_prompt, 4096)


if __name__ == "__main__":
    asyncio.run(main())
