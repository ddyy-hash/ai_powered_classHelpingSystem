import asyncio
import io
from types import SimpleNamespace

from openpyxl import Workbook

from services.data.homework_review import main as homework_review_main
from services.knowledge.rag import main as rag_main


def _build_fake_async_session(rows=None, added=None):
    rows = rows or []
    added = added if added is not None else []

    class _FakeExecuteResult:
        def __init__(self, payload):
            self._payload = payload

        def scalar_one_or_none(self):
            return None

        def scalars(self):
            return self

        def all(self):
            return list(self._payload)

    class _FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def execute(self, _query):
            return _FakeExecuteResult(rows)

        def add(self, value):
            added.append(value)

        async def commit(self):
            return None

    return _FakeSession


def test_process_file_upload_extracts_structured_text_from_xlsx(monkeypatch):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "scores"
    sheet["A1"] = "name"
    sheet["B1"] = "language"
    sheet["A2"] = "alice"
    sheet["B2"] = 88
    buffer = io.BytesIO()
    workbook.save(buffer)

    captured_text = {}
    added_rows = []

    def fake_semantic_chunking(*, text, **_kwargs):
        captured_text["value"] = text
        return [{"content": text, "metadata": {"source": "test"}}]

    async def fake_sync_add_documents(_docs):
        return {"ok": True}

    monkeypatch.setattr(
        "services.knowledge.chunk.semantic_chunking.semantic_chunking",
        fake_semantic_chunking,
    )
    monkeypatch.setattr(
        "services.knowledge.index_sync.sync_add_documents",
        fake_sync_add_documents,
    )
    monkeypatch.setattr(
        rag_main,
        "AsyncSessionLocal",
        _build_fake_async_session(added=added_rows),
    )

    result = asyncio.run(
        rag_main.process_file_upload(
            buffer.getvalue(),
            "excel_material.xlsx",
            course_id="computer_science_intro_material",
        )
    )

    assert result["total_chunks"] == 1
    assert "scores" in captured_text["value"]
    assert "A1=name" in captured_text["value"]
    assert "B2=88" in captured_text["value"]
    assert added_rows
    assert "alice" in added_rows[0].content


def test_extract_text_from_pdf_with_fallbacks_uses_ocr_strategy(monkeypatch):
    monkeypatch.setattr(rag_main, "_extract_text_from_pdf_plumber", lambda _content: "")
    monkeypatch.setattr(rag_main, "_extract_text_from_pdf_pymupdf", lambda _content: "")
    monkeypatch.setattr(rag_main, "_extract_text_from_pdf_pymupdf4llm", lambda _content: "")
    monkeypatch.setattr(rag_main, "_extract_text_from_pdf_kimi_ocr", lambda _content: "ocr recovered text")

    result = rag_main._extract_text_from_pdf_with_fallbacks(b"%PDF")

    assert result == "ocr recovered text"


def test_process_file_upload_uses_pdf_fallback_extractor(monkeypatch):
    added_rows = []

    def fake_semantic_chunking(*, text, **_kwargs):
        return [{"content": text, "metadata": {"source": "pdf-test"}}]

    async def fake_sync_add_documents(_docs):
        return {"ok": True}

    monkeypatch.setattr(
        "services.knowledge.chunk.semantic_chunking.semantic_chunking",
        fake_semantic_chunking,
    )
    monkeypatch.setattr(
        "services.knowledge.index_sync.sync_add_documents",
        fake_sync_add_documents,
    )
    monkeypatch.setattr(
        rag_main,
        "AsyncSessionLocal",
        _build_fake_async_session(added=added_rows),
    )
    monkeypatch.setattr(
        rag_main,
        "_extract_text_from_pdf_with_fallbacks",
        lambda _content: "pdf assignment text from ocr",
    )

    result = asyncio.run(
        rag_main.process_file_upload(
            b"%PDF-1.4 mock",
            "assignment.pdf",
            course_id="computer_science_intro_assignment",
        )
    )

    assert result["total_chunks"] == 1
    assert added_rows
    assert added_rows[0].content == "pdf assignment text from ocr"


def test_resolve_assignment_rag_targets_keeps_excel_and_java_separate():
    excel_targets = homework_review_main._resolve_assignment_rag_targets(
        "Intro to CS",
        "excel_report_copy.docx",
    )
    java_targets = homework_review_main._resolve_assignment_rag_targets(
        "Java OOP",
        "SpaceControlCenter.java",
    )

    assert [target["course_id"] for target in excel_targets] == [
        "computer_science_intro_assignment",
        "computer_science_intro_material",
    ]
    assert excel_targets[0]["filename_keywords"] == ["excel", "assignment"]
    assert excel_targets[1]["filename_keywords"] == ["excel", "material"]
    assert [target["course_id"] for target in java_targets] == [
        "java_oop_assignment",
    ]
    assert java_targets[0]["filename_keywords"] == ["java", "assignment"]


def test_load_assignment_reference_text_prefers_rag_targets_before_cache_scan(monkeypatch):
    observed_targets = {}

    async def fake_load_from_rag(targets):
        observed_targets["course_ids"] = [target["course_id"] for target in targets]
        return "excel assignment\nexcel material"

    async def fail_extract_pdf_text(*_args, **_kwargs):
        raise AssertionError("unexpected cache scan fallback")

    async def fail_ocr(*_args, **_kwargs):
        raise AssertionError("unexpected kimi OCR fallback")

    monkeypatch.setattr(
        homework_review_main,
        "_load_assignment_reference_text_from_rag",
        fake_load_from_rag,
    )
    monkeypatch.setattr(homework_review_main, "extract_pdf_text", fail_extract_pdf_text)
    monkeypatch.setattr(homework_review_main, "_ocr_pdf_reference_with_kimi", fail_ocr)

    result = asyncio.run(
        homework_review_main._load_assignment_reference_text(
            "Intro to CS",
            "excel_report_copy.docx",
        )
    )

    assert result == "excel assignment\nexcel material"
    assert observed_targets["course_ids"] == [
        "computer_science_intro_assignment",
        "computer_science_intro_material",
    ]


def test_load_assignment_reference_text_from_rag_filters_by_course(monkeypatch):
    rows = [
        SimpleNamespace(
            course_id="computer_science_intro_assignment",
            content="excel assignment: finish conditional formatting and array formulas",
            doc_metadata={"filename": "excel_assignment.pdf"},
        ),
        SimpleNamespace(
            course_id="computer_science_intro_material",
            content="excel material: contains the score table and student metadata",
            doc_metadata={"filename": "excel_material.xlsx"},
        ),
        SimpleNamespace(
            course_id="java_oop_assignment",
            content="java assignment: implement object modeling",
            doc_metadata={"filename": "java_assignment.pdf"},
        ),
    ]

    monkeypatch.setattr(
        homework_review_main,
        "AsyncSessionLocal",
        _build_fake_async_session(rows=rows),
    )

    result = asyncio.run(
        homework_review_main._load_assignment_reference_text_from_rag(
            [
                {
                    "course_id": "computer_science_intro_assignment",
                    "filename_keywords": ["excel", "assignment"],
                },
                {
                    "course_id": "computer_science_intro_material",
                    "filename_keywords": ["excel", "material"],
                },
            ]
        )
    )

    assert "excel assignment" in result
    assert "excel material" in result
    assert "java assignment" not in result


def test_load_assignment_reference_text_from_rag_falls_back_when_filename_keywords_miss(monkeypatch):
    rows = [
        SimpleNamespace(
            course_id="computer_science_intro_assignment",
            content="excel assignment from scanned source",
            doc_metadata={"filename": "intro_excel_assignment.pdf"},
        ),
    ]

    monkeypatch.setattr(
        homework_review_main,
        "AsyncSessionLocal",
        _build_fake_async_session(rows=rows),
    )

    result = asyncio.run(
        homework_review_main._load_assignment_reference_text_from_rag(
            [
                {
                    "course_id": "computer_science_intro_assignment",
                    "filename_keywords": ["excel", "topic"],
                }
            ]
        )
    )

    assert "excel assignment from scanned source" in result
