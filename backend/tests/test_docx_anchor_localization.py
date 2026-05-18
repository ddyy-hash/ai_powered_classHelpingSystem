import io
import zipfile
from xml.etree import ElementTree as ET

from docx import Document

from services.data.homework_review.main import add_comments_to_docx


def _build_docx_bytes(paragraphs: list[str]) -> bytes:
    doc = Document()
    for paragraph in paragraphs:
        doc.add_paragraph(paragraph)
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def _extract_commented_paragraphs(docx_bytes: bytes) -> list[str]:
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(docx_bytes), "r") as zf:
        root = ET.fromstring(zf.read("word/document.xml"))
        paragraphs = []
        for para in root.findall(".//w:p", ns):
            text = "".join(t.text or "" for t in para.findall(".//w:t", ns)).strip()
            starts = para.findall("w:commentRangeStart", ns)
            if text and starts:
                paragraphs.append(text)
        return paragraphs


def _extract_comments_text(docx_bytes: bytes) -> list[str]:
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(docx_bytes), "r") as zf:
        comments_root = ET.fromstring(zf.read("word/comments.xml"))
        return [
            "".join(t.text or "" for t in comment.findall(".//w:t", ns))
            for comment in comments_root.findall("w:comment", ns)
        ]


def test_add_comments_to_docx_prefers_anchor_snippet_body_paragraph_over_header():
    content = _build_docx_bytes(
        [
            "实验课程：计算机科学与技术专业导论     实验名称：Excel操作",
            "三、实验数据记录",
            "切换到Sheet1，点击B50单元格，输入“2/3”，按Enter键完成录入。",
        ]
    )
    issues = [
        {
            "description": "2/3 会被识别为日期",
            "severity": "warning",
            "location": "三、实验数据记录 item 2",
            "anchor_snippet": "输入“2/3”",
            "suggestion": "先设置单元格为分数格式。",
        }
    ]

    annotated = add_comments_to_docx(content, issues, course="Computer Science Intro")
    commented_paragraphs = _extract_commented_paragraphs(annotated)

    assert len(commented_paragraphs) == 1
    assert commented_paragraphs[0] != "实验课程：计算机科学与技术专业导论     实验名称：Excel操作"


def test_add_comments_to_docx_avoids_java_specific_hint_noise_for_excel_courses():
    content = _build_docx_bytes(["数组公式：=SUM(B2:C2)"])
    issues = [
        {
            "description": "数组公式使用不当",
            "severity": "warning",
            "location": "数组公式",
            "anchor_snippet": "=SUM(B2:C2)",
            "suggestion": "应使用真正的数组公式写法，而不是 this 或 static。",
        }
    ]

    annotated = add_comments_to_docx(content, issues, course="Computer Science Intro")
    comments_text = _extract_comments_text(annotated)

    assert comments_text
    assert all("静态方法中不能使用 this" not in text for text in comments_text)


def test_add_comments_to_docx_replaces_existing_comments_instead_of_stacking():
    content = _build_docx_bytes(["第一段正文", "第二段正文"])
    first_pass = add_comments_to_docx(
        content,
        [
            {
                "description": "旧批注",
                "severity": "warning",
                "location": "第一段正文",
                "anchor_snippet": "第一段正文",
                "suggestion": "旧建议",
            }
        ],
        course="Computer Science Intro",
    )

    second_pass = add_comments_to_docx(
        first_pass,
        [
            {
                "description": "新批注",
                "severity": "warning",
                "location": "第二段正文",
                "anchor_snippet": "第二段正文",
                "suggestion": "新建议",
            }
        ],
        course="Computer Science Intro",
    )

    comments_text = _extract_comments_text(second_pass)

    assert any("新批注" in text for text in comments_text)
    assert all("旧批注" not in text for text in comments_text)
    assert len(comments_text) == 1


def test_add_comments_to_docx_prefers_formula_sentence_over_chapter_title():
    content = _build_docx_bytes(
        [
            "4. RANK函数排名",
            "操作步骤：",
            "② 选中F2单元格，输入公式 =RANK(D2,$D$2:$D$N,0)（N为数据最后一行行号）；",
        ]
    )
    issues = [
        {
            "description": "排名公式仍使用 RANK，而题目要求使用 RANK.EQ。",
            "severity": "warning",
            "location": "RANK函数排名",
            "anchor_snippet": "② 选中F2单元格，输入公式 =RANK(D2,$D$2:$D$N,0)（N为数据最后一行行号）；",
            "suggestion": "把 RANK 改成 RANK.EQ。",
        }
    ]

    annotated = add_comments_to_docx(content, issues, course="Computer Science Intro")
    commented_paragraphs = _extract_commented_paragraphs(annotated)

    assert commented_paragraphs == ["② 选中F2单元格，输入公式 =RANK(D2,$D$2:$D$N,0)（N为数据最后一行行号）；"]


def test_add_comments_to_docx_strips_existing_comments_even_when_new_issues_empty():
    content = _build_docx_bytes(["第一段正文"])
    first_pass = add_comments_to_docx(
        content,
        [
            {
                "description": "旧批注",
                "severity": "warning",
                "location": "第一段正文",
                "anchor_snippet": "第一段正文",
                "suggestion": "旧建议",
            }
        ],
        course="Computer Science Intro",
    )

    stripped = add_comments_to_docx(first_pass, [], course="Computer Science Intro")

    with zipfile.ZipFile(io.BytesIO(stripped), "r") as zf:
        assert "word/comments.xml" not in zf.namelist()
