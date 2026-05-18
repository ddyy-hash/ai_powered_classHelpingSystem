from services.agent.crud.presentation import normalize_agent_record


def test_normalize_agent_record_keeps_valid_values():
    record = normalize_agent_record(
        {
            "id": "1",
            "name": "Explorer Agent",
            "prompt": "I am a code explorer agent.",
            "agent_type": "explorer",
        }
    )

    assert record["name"] == "Explorer Agent"
    assert record["prompt"] == "I am a code explorer agent."


def test_normalize_agent_record_repairs_corrupted_name_and_prompt():
    record = normalize_agent_record(
        {
            "id": "28c71e86-2638-4605-a0ee-8a44ebc995a0",
            "name": "????Agent-5fcd08",
            "prompt": "?????? Agent",
            "agent_type": "tutor",
        }
    )

    assert record["name"] == "答疑Agent-5fcd08"
    assert record["prompt"] == "你是一个课程答疑 Agent，负责提供清晰、准确、友好的学习支持。"
