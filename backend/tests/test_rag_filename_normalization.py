from services.knowledge.rag.filenames import normalize_rag_filename


def test_normalize_rag_filename_keeps_valid_names():
    assert normalize_rag_filename("Java实验指导.pdf", "demo-key") == "Java实验指导.pdf"


def test_normalize_rag_filename_repairs_question_mark_placeholders():
    assert (
        normalize_rag_filename("?????-eb0d6c.txt", "default:?????-eb0d6c.txt")
        == "知识文档-eb0d6c.txt"
    )


def test_normalize_rag_filename_uses_fallback_hash_when_suffix_missing():
    repaired = normalize_rag_filename("?????.txt", "course:broken-name")

    assert repaired.startswith("知识文档-")
    assert repaired.endswith(".txt")
