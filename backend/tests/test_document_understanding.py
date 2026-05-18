from services.data.homework_review.document_understanding import (
    build_document_question_regions,
    segment_text_blocks_into_question_regions,
)


def test_segment_text_blocks_into_question_regions_groups_headers_and_answers():
    blocks = [
        {
            "page_index": 0,
            "bbox": [72, 96, 310, 126],
            "text": "1. Explain inheritance in Java",
        },
        {
            "page_index": 0,
            "bbox": [88, 132, 420, 196],
            "text": "Student answer: inheritance lets a class reuse behavior.",
        },
        {
            "page_index": 0,
            "bbox": [72, 240, 340, 272],
            "text": "2. Define polymorphism",
        },
        {
            "page_index": 0,
            "bbox": [88, 280, 452, 346],
            "text": "Student answer: one interface, many implementations.",
        },
    ]

    regions = segment_text_blocks_into_question_regions(blocks)

    assert len(regions) == 2
    assert regions[0]["question_id"] == "q-1"
    assert regions[0]["page_index"] == 0
    assert regions[0]["question_bbox_px"] == [72.0, 96.0, 310.0, 126.0]
    assert regions[0]["answer_bbox_px"] == [88.0, 132.0, 420.0, 196.0]
    assert "Explain inheritance" in regions[0]["question_text_ocr"]
    assert "reuse behavior" in regions[0]["answer_text_ocr"]
    assert regions[1]["question_id"] == "q-2"


def test_build_document_question_regions_from_plain_text_splits_question_chunks():
    text = (
        "1. Explain inheritance in Java\n"
        "Student answer: inheritance lets a class reuse behavior.\n"
        "\n"
        "2. Define polymorphism\n"
        "Student answer: one interface, many implementations.\n"
    )

    result = build_document_question_regions(
        content=None,
        filename="assignment.docx",
        extracted_text=text,
    )

    assert result["page_count"] == 1
    assert len(result["question_regions"]) == 2
    assert result["question_regions"][0]["question_id"] == "q-1"
    assert result["question_regions"][0]["question_bbox_px"] is None
    assert "inheritance" in result["question_regions"][0]["answer_text_ocr"].lower()
    assert result["question_regions"][1]["question_id"] == "q-2"
