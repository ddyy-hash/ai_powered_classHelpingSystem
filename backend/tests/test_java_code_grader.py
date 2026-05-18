from services.data.homework_review.main import grade_java_code


VALID_SAMPLE = """
import java.util.ArrayList;

class EngineConfig {
    private String engineID;

    public EngineConfig(String engineID) {
        this.engineID = engineID;
    }
}

class ExplorerProbe {
    private ArrayList<String> scientificInstruments;

    public ExplorerProbe() {
        this.scientificInstruments = new ArrayList<>();
    }

    public void addInstrument(String instrument) {
        this.scientificInstruments.add(instrument);
    }
}
"""


def test_grade_java_code_does_not_flag_this_assignment_as_self_assignment():
    result = grade_java_code(VALID_SAMPLE)

    descriptions = [issue["description"] for issue in result["issues"]]
    assert "构造函数中出现 engineID = engineID 自我赋值错误" not in descriptions


def test_grade_java_code_does_not_flag_qualified_add_method_calls():
    result = grade_java_code(VALID_SAMPLE)

    descriptions = [issue["description"] for issue in result["issues"]]
    assert "调用了不存在的 add() 方法" not in descriptions
