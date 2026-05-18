from __future__ import annotations

import argparse
import asyncio
import io
import json
import sys
from pathlib import Path

from docx import Document
from docx.shared import Pt


REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
for entry in (str(REPO_ROOT), str(BACKEND_ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from common.integration.kimi import kimi_client, KimiClient  # noqa: E402
from services.data.homework_review.main import (  # noqa: E402
    _parse_kimi_json_content,
    annotate_review_artifact,
    extract_pdf_text,
    grade_java_code,
)


def _build_source_docx(code_text: str, question_excerpt: str) -> bytes:
    document = Document()
    document.core_properties.title = "SpaceControlCenter Review Source"
    style = document.styles["Normal"]
    style.font.name = "Consolas"
    style.font.size = Pt(10)
    document.add_heading("SpaceControlCenter.java", level=1)
    document.add_paragraph("Assignment context excerpt (from PDF):")
    document.add_paragraph(question_excerpt[:1000] or "N/A")
    document.add_paragraph("Source code:")
    for line_no, line in enumerate(code_text.splitlines(), start=1):
        document.add_paragraph(f"{line_no:03d}: {line}")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


async def _run_kimi_review(question_excerpt: str, code_text: str, *, disable_thinking: bool = False) -> dict:
    system_prompt = (
        "You are a strict but fair Java OOP instructor. "
        "Return exactly one JSON object and nothing else."
    )
    trimmed_excerpt = (question_excerpt or "").strip()[:480]
    user_prompt = (
        "Student file: SpaceControlCenter.java\n"
        "Assignment excerpt:\n"
        f"{trimmed_excerpt}\n\n"
        "Return JSON with keys score,total_score,summary,issues.\n"
        "Use at most 2 issues.\n"
        "Each issue must have description,severity,location,anchor_snippet,suggestion.\n"
        "anchor_snippet must be copied verbatim from the code.\n"
        "If the code is acceptable, issues can be empty.\n\n"
        "Code:\n"
        f"{code_text}"
    )
    request_kwargs = {"response_format": {"type": "json_object"}}
    if disable_thinking:
        request_kwargs["thinking"] = {"type": "disabled"}

    return await kimi_client.chat(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        model="kimi-k2.5",
        temperature=0.2,
        max_tokens=1000,
        **request_kwargs,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--java", required=True)
    parser.add_argument("--assignment-pdf", required=True)
    parser.add_argument("--outdir", required=True)
    parser.add_argument("--disable-thinking", action="store_true")
    args = parser.parse_args()

    java_path = Path(args.java)
    pdf_path = Path(args.assignment_pdf)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    code_text = java_path.read_text(encoding="utf-8")
    pdf_bytes = pdf_path.read_bytes()
    question_excerpt = asyncio.run(extract_pdf_text(pdf_bytes, str(pdf_path)))[:4000]

    rule_result = grade_java_code(code_text)
    source_docx_bytes = _build_source_docx(code_text, question_excerpt)
    (outdir / "SpaceControlCenter_source.docx").write_bytes(source_docx_bytes)

    kimi_raw = asyncio.run(_run_kimi_review(question_excerpt, code_text, disable_thinking=args.disable_thinking))
    message = kimi_raw.get("choices", [{}])[0].get("message", {}) if isinstance(kimi_raw, dict) else {}
    content = KimiClient.extract_message_text(kimi_raw)
    reasoning = message.get("reasoning_content", "")

    kimi_parsed = _parse_kimi_json_content(content) or {
        "score": None,
        "total_score": 100,
        "summary": content[:500] or reasoning[:500],
        "issues": [],
    }
    kimi_issues = kimi_parsed.get("issues") or []

    annotated_bytes, _, _ = annotate_review_artifact(source_docx_bytes, "SpaceControlCenter.docx", kimi_issues, "Java OOP")
    (outdir / "SpaceControlCenter_kimi_annotated.docx").write_bytes(annotated_bytes)

    report_lines = [
        "# SpaceControlCenter.java Review Result",
        "",
        "## Rule-based Review",
        f"- Score: {rule_result.get('score')}/{rule_result.get('total_score')}",
        f"- Summary: {rule_result.get('summary')}",
    ]
    for issue in rule_result.get("issues", []):
        report_lines.append(
            f"- {issue.get('severity')}: {issue.get('description')} | Suggestion: {issue.get('suggestion')}"
        )
    report_lines.extend(["", "## Kimi Review", f"- Score: {kimi_parsed.get('score')}/{kimi_parsed.get('total_score')}", f"- Summary: {kimi_parsed.get('summary')}"])
    for issue in kimi_issues:
        report_lines.append(
            f"- {issue.get('severity')}: {issue.get('description')} | Location: {issue.get('location')} | Anchor: {issue.get('anchor_snippet')} | Suggestion: {issue.get('suggestion')}"
        )
    report_lines.extend(
        [
            "",
            "## Files",
            "- SpaceControlCenter_kimi_annotated.docx: annotated review docx",
            "- SpaceControlCenter_source.docx: source code rendered into docx for anchoring",
        ]
    )

    (outdir / "SpaceControlCenter_review_report.md").write_text("\n".join(report_lines), encoding="utf-8")
    (outdir / "SpaceControlCenter_rule_result.json").write_text(json.dumps(rule_result, ensure_ascii=False, indent=2), encoding="utf-8")
    (outdir / "SpaceControlCenter_kimi_raw.json").write_text(json.dumps(kimi_raw, ensure_ascii=False, indent=2), encoding="utf-8")
    (outdir / "SpaceControlCenter_kimi_result.json").write_text(json.dumps(kimi_parsed, ensure_ascii=False, indent=2), encoding="utf-8")
    (outdir / "SpaceControlCenter_kimi_reasoning.txt").write_text(reasoning, encoding="utf-8")
    (outdir / "assignment_excerpt.txt").write_text(question_excerpt, encoding="utf-8")

    print(outdir)
    for path in sorted(outdir.iterdir()):
        print(path.name, path.stat().st_size)


if __name__ == "__main__":
    main()
