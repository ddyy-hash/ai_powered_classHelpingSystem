from services.data.homework_review.main import (
    _derive_document_issues_from_reasoning,
    _derive_kimi_issues_from_reasoning,
)


def test_derive_kimi_issues_from_reasoning_extracts_anchor_from_code():
    reasoning = """
1. The getEngine method returns a mutable object directly, breaking encapsulation.
2. The clone method increments totalInstances without synchronization.
"""
    code_text = """
class Spaceship {
    public EngineConfig getEngine() {
        return engine;
    }

    @Override
    public Spaceship clone() throws CloneNotSupportedException {
        Spaceship cloned = (Spaceship) super.clone();
        cloned.engine = this.engine.clone();
        totalInstances++;
        return cloned;
    }
}
"""

    issues = _derive_kimi_issues_from_reasoning(reasoning, code_text)

    assert len(issues) >= 1
    assert "getEngine" in issues[0]["description"] or "encapsulation" in issues[0]["description"].lower()
    assert "getEngine" in issues[0]["anchor_snippet"]


def test_derive_document_issues_from_reasoning_extracts_quoted_anchor():
    reasoning = """
1. Typo and formatting issue: "lmplements" should be "implements" in the class specification.
2. Signature issue: "clone(" appears malformed in the rendered document.
"""
    document_text = """
EngineConfig lmplements Cloneable
public EngineConfig clone(
"""

    issues = _derive_document_issues_from_reasoning(reasoning, document_text)

    assert len(issues) >= 1
    assert issues[0]["anchor_snippet"] in document_text


def test_derive_document_issues_from_reasoning_does_not_truncate_to_three_items():
    reasoning = """
Issues found:
1. First issue about step one.
2. Second issue about step two.
3. Third issue about step three.
4. Fourth issue about step four.
"""

    issues = _derive_document_issues_from_reasoning(reasoning, "step one\nstep two\nstep three\nstep four")

    assert len(issues) >= 4
