from __future__ import annotations

import argparse
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
for entry in (str(REPO_ROOT), str(BACKEND_ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from services.data.homework_review.reference_rag import (  # noqa: E402
    build_teacher_reference_records_from_docx,
    course_reference_filename,
    save_reference_records,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--course", required=True)
    parser.add_argument("--docx", required=True)
    parser.add_argument("--outdir", required=True)
    args = parser.parse_args()

    docx_path = Path(args.docx)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    records = build_teacher_reference_records_from_docx(docx_path)
    target = outdir / course_reference_filename(args.course)
    save_reference_records(records, target)
    print(target)
    print(f"records={len(records)}")


if __name__ == "__main__":
    main()
