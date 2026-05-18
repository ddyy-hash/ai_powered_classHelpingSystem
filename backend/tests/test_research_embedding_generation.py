import asyncio

from services.knowledge.embedding import main as embedding_main


def test_generate_embeddings_honors_requested_dimension_when_model_unavailable():
    async def _run():
        original_loaded = embedding_main.model_loaded
        original_model = embedding_main.embedding_model
        original_loader = embedding_main._load_embedding_model_async
        try:
            embedding_main.model_loaded = False
            embedding_main.embedding_model = None

            async def fake_loader(model_name=None, device=None):
                return False

            embedding_main._load_embedding_model_async = fake_loader
            result = await embedding_main.generate_embeddings(
                ["test query"],
                model_name="BAAI/bge-m3",
                dimension=1024,
            )
            assert len(result) == 1
            assert len(result[0]) == 1024
        finally:
            embedding_main.model_loaded = original_loaded
            embedding_main.embedding_model = original_model
            embedding_main._load_embedding_model_async = original_loader

    asyncio.run(_run())
