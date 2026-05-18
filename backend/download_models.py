"""
RAG 模型预下载脚本
运行一次即可缓存模型到本地，无需重复下载
"""
import sys
import warnings

warnings.filterwarnings("ignore")

print("=" * 60)
print("RAG 模型下载器")
print("=" * 60)

# 1. 下载 embedding 模型
print("\n[1/2] 下载向量化模型: sentence-transformers/all-MiniLM-L6-v2")
print("      (约 90MB，CPU 可用)")
try:
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")
    print(f"      成功！维度: {model.get_sentence_embedding_dimension()}")
    # 预热
    warmup = model.encode(["warmup test"], normalize_embeddings=True)
    print("      预热完成")
except Exception as e:
    print(f"      失败: {e}")
    sys.exit(1)

# 2. 下载 rerank 模型
print("\n[2/2] 下载重排序模型: cross-encoder/ms-marco-MiniLM-L-6-v2")
print("      (约 420MB)")
try:
    from sentence_transformers import CrossEncoder
    reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2", device="cpu")
    print("      成功！")
    # 预热
    _ = reranker.predict([("test query", "test passage")])
    print("      预热完成")
except Exception as e:
    print(f"      失败: {e}")
    sys.exit(1)

print("\n" + "=" * 60)
print("所有模型下载完成！")
print("首次运行时会从 HuggingFace 下载，后续直接从本地缓存加载。")
print("=" * 60)
