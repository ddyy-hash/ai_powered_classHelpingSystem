import sys
import types


minio_module = types.ModuleType("minio")
minio_module.Minio = object
minio_error_module = types.ModuleType("minio.error")
minio_error_module.S3Error = Exception
sys.modules.setdefault("minio", minio_module)
sys.modules.setdefault("minio.error", minio_error_module)

from services.intelligence.homework_gen import main as homework_gen_main


def test_extract_questions_from_response_text_handles_fenced_json_with_prefix():
    raw = """下面是按要求生成的题目：

```json
{
  "questions": [
    {
      "type": "choice",
      "question": "Python 中用于定义函数的关键字是？",
      "options": ["class", "def", "return", "import"],
      "answer": "def"
    }
  ]
}
```

请查收。"""

    questions = homework_gen_main._extract_questions_from_response_text(raw, count=3)

    assert len(questions) == 1
    assert questions[0]["question"] == "Python 中用于定义函数的关键字是？"
    assert questions[0]["answer"] == "def"


def test_resolve_pdf_font_names_uses_registered_bold_font(monkeypatch):
    monkeypatch.setattr(homework_gen_main, "chinese_font_registered", True)
    monkeypatch.setattr(homework_gen_main, "registered_font_name", "ChineseFont")
    monkeypatch.setattr(homework_gen_main, "registered_bold_font_name", "ChineseFontBold")
    monkeypatch.setattr(
        homework_gen_main.pdfmetrics,
        "getFont",
        lambda name: object(),
    )

    font_name, bold_font_name = homework_gen_main._resolve_pdf_font_names()

    assert font_name == "ChineseFont"
    assert bold_font_name == "ChineseFontBold"


def test_resolve_pdf_font_names_falls_back_to_normal_font_when_bold_missing(monkeypatch):
    monkeypatch.setattr(homework_gen_main, "chinese_font_registered", True)
    monkeypatch.setattr(homework_gen_main, "registered_font_name", "ChineseFont")
    monkeypatch.setattr(homework_gen_main, "registered_bold_font_name", "ChineseFontBold")

    def _fake_get_font(name):
        if name == "ChineseFontBold":
            raise KeyError(name)
        return object()

    monkeypatch.setattr(homework_gen_main.pdfmetrics, "getFont", _fake_get_font)

    font_name, bold_font_name = homework_gen_main._resolve_pdf_font_names()

    assert font_name == "ChineseFont"
    assert bold_font_name == "ChineseFont"
