from services.intelligence.chat.stream_metadata import build_stream_metadata_payload


def test_build_stream_metadata_payload_includes_research_route_and_sources():
    payload = build_stream_metadata_payload(
        query="请总结这一章的重点和整体知识结构",
        knowledge_results=[
            {
                "source": "Java 基础/继承",
                "content": "继承用于描述父类和子类之间的关系。",
            }
        ],
    )

    assert payload["type"] == "metadata"
    assert payload["research_route"] == "global"
    assert payload["sources"][0]["title"] == "Java 基础/继承"
    assert payload["sources"][0]["summary"]
