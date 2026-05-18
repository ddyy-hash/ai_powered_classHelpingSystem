from common.integration.kimi import KimiClient


def test_extracts_message_content_when_present():
    payload = {
        "choices": [
            {
                "message": {
                    "content": '{"score": 95, "issues": []}',
                    "reasoning_content": "analysis",
                }
            }
        ]
    }

    assert KimiClient.extract_message_text(payload) == '{"score": 95, "issues": []}'


def test_falls_back_to_reasoning_content_when_content_empty():
    payload = {
        "choices": [
            {
                "message": {
                    "content": "",
                    "reasoning_content": "analysis only",
                }
            }
        ]
    }

    assert KimiClient.extract_message_text(payload) == "analysis only"


def test_build_chat_payload_preserves_response_format_and_thinking():
    client = KimiClient(api_key="test-key", endpoint="https://example.com", model="kimi-k2.5")

    payload = client.build_chat_payload(
        messages=[{"role": "user", "content": "hi"}],
        temperature=0.2,
        max_tokens=256,
        model="kimi-k2.5",
        response_format={"type": "json_object"},
        thinking={"type": "disabled"},
    )

    assert payload["model"] == "kimi-k2.5"
    assert payload["temperature"] == 0.6
    assert payload["top_p"] == 0.95
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["thinking"] == {"type": "disabled"}
