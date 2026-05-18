from services.knowledge.embedding import main as embedding_main
from services.knowledge.rerank import main as rerank_main


def test_get_embedding_registry_status_reports_loaded_models_and_devices():
    original_models = embedding_main.embedding_models
    original_devices = embedding_main.embedding_model_devices
    original_name = embedding_main.embedding_model_name
    original_loaded = embedding_main.model_loaded
    try:
        embedding_main.embedding_models = {
            "BAAI/bge-m3": object(),
            "sentence-transformers/all-MiniLM-L6-v2": object(),
        }
        embedding_main.embedding_model_devices = {
            "BAAI/bge-m3": "cuda",
            "sentence-transformers/all-MiniLM-L6-v2": "cpu",
        }
        embedding_main.embedding_model_name = "BAAI/bge-m3"
        embedding_main.model_loaded = True

        status = embedding_main.get_embedding_registry_status()

        assert status["active_model"] == "BAAI/bge-m3"
        assert status["loaded_models"] == ["BAAI/bge-m3", "sentence-transformers/all-MiniLM-L6-v2"]
        assert status["device_map"]["BAAI/bge-m3"] == "cuda"
    finally:
        embedding_main.embedding_models = original_models
        embedding_main.embedding_model_devices = original_devices
        embedding_main.embedding_model_name = original_name
        embedding_main.model_loaded = original_loaded


def test_get_reranker_registry_status_reports_active_model():
    original_name = rerank_main.rerank_model.model_name
    original_loaded = rerank_main.rerank_model.initialized
    original_type = rerank_main.rerank_model.model_type
    try:
        rerank_main.rerank_model.model_name = "BAAI/bge-reranker-large"
        rerank_main.rerank_model.initialized = True
        rerank_main.rerank_model.model_type = "cross_encoder"

        status = rerank_main.get_reranker_registry_status()

        assert status["active_model"] == "BAAI/bge-reranker-large"
        assert status["initialized"] is True
        assert status["model_type"] == "cross_encoder"
    finally:
        rerank_main.rerank_model.model_name = original_name
        rerank_main.rerank_model.initialized = original_loaded
        rerank_main.rerank_model.model_type = original_type
