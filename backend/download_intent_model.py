"""
BERT 意图模型预下载脚本
运行一次即可缓存 bert-base-chinese 到本地
"""
import sys
import warnings
import os

warnings.filterwarnings("ignore")
os.environ["TOKENIZERS_PARALLELISM"] = "false"

print("=" * 60)
print("BERT 意图模型下载器")
print("=" * 60)

try:
    from transformers import BertTokenizer, BertForSequenceClassification
    import torch
except ImportError as e:
    print(f"缺少依赖库: {e}")
    print("请先运行: pip install transformers torch")
    sys.exit(1)

MODEL_NAME = "bert-base-chinese"

# 1. 下载 tokenizer
print(f"\n[1/3] 下载中文 BERT 分词器: {MODEL_NAME}")
try:
    tokenizer = BertTokenizer.from_pretrained(MODEL_NAME)
    print(f"      成功！词表大小: {tokenizer.vocab_size}")
except Exception as e:
    print(f"      失败: {e}")
    sys.exit(1)

# 2. 保存 tokenizer 到本地
TOKENIZER_PATH = "data/intent_model/tokenizer"
print(f"\n[2/3] 保存 tokenizer 到: {TOKENIZER_PATH}")
try:
    tokenizer.save_pretrained(TOKENIZER_PATH)
    print("      成功！")
except Exception as e:
    print(f"      失败: {e}")
    sys.exit(1)

# 3. 下载基础模型权重（用于初始化，训练后会保存到 intent_bert.pth）
print(f"\n[3/3] 下载 BERT 分类模型基础权重")
try:
    model = BertForSequenceClassification.from_pretrained(MODEL_NAME, num_labels=6)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device)
    print(f"      成功！设备: {device}")
    # 预热
    dummy = tokenizer("测试文本", return_tensors="pt", padding=True, truncation=True, max_length=128)
    dummy = {k: v.to(device) for k, v in dummy.items()}
    with torch.no_grad():
        _ = model(**dummy)
    print("      预热完成")
except Exception as e:
    print(f"      失败: {e}")
    sys.exit(1)

# 4. 生成默认 label_map.json
LABEL_MAP_PATH = "data/intent_model/label_map.json"
print(f"\n[4/4] 生成默认标签映射: {LABEL_MAP_PATH}")
import json
label_map = {
    "0": "concept_explanation",
    "1": "relation_query",
    "2": "code_question",
    "3": "history_review",
    "4": "exercise_find",
    "5": "general"
}
os.makedirs("data/intent_model", exist_ok=True)
with open(LABEL_MAP_PATH, "w", encoding="utf-8") as f:
    json.dump(label_map, f, ensure_ascii=False, indent=2)
print("      成功！")

print("\n" + "=" * 60)
print("BERT 意图模型准备完成！")
print("  - tokenizer/    → 本地保存，无需再次下载")
print("  - label_map.json → 默认标签映射（训练后会覆盖）")
print("  - intent_bert.pth → 需运行训练后生成（基础权重已缓存）")
print("=" * 60)
