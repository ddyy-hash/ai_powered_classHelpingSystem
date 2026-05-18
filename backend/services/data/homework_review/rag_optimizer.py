"""RAG优化模块
增强RAG检索相关性计算，支持多路召回融合，智能选择最优参考答案
"""

import re
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass


@dataclass
class RAGDoc:
    """RAG文档"""
    content: str
    source: str = ""
    score: float = 0.0
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class RAGOptimizer:
    """RAG优化器"""

    def __init__(
        self,
        min_relevance: float = 0.3,
        top_k: int = 3,
        enable_fusion: bool = True,
    ):
        """
        Args:
            min_relevance: 最低相关性阈值
            top_k: 返回Top K个结果
            enable_fusion: 启用多路召回融合
        """
        self.min_relevance = min_relevance
        self.top_k = top_k
        self.enable_fusion = enable_fusion

        # 题目类型关键词映射
        self.question_type_keywords = {
            "选择题": ["A", "B", "C", "D", "选项", "正确", "错误"],
            "填空题": ["空", "填", "补充"],
            "解答题": ["解", "证明", "计算", "求"],
            "判断题": ["判断", "正确", "错误", "√", "×"],
            "作文": ["作文", "写作", "开头", "结尾", "中心"],
            "阅读": ["阅读", "文章", "段落", "理解"],
        }

        # 学科关键词
        self.subject_keywords = {
            "数学": ["计算", "证明", "求解", "函数", "方程", "几何"],
            "语文": ["阅读", "写作", "作文", "古诗", "文言"],
            "英语": ["翻译", "写作", "阅读", "填空", "选择"],
            "物理": ["计算", "分析", "证明", "实验"],
            "化学": ["反应", "计算", "实验", "方程式"],
            "生物": ["细胞", "遗传", "进化", "实验"],
            "历史": ["事件", "人物", "时间", "意义"],
            "政治": ["观点", "分析", "论述", "意义"],
        }

    def extract_question_type(self, question_text: str) -> List[str]:
        """提取题目类型"""
        types = []
        text = question_text.lower()

        for qtype, keywords in self.question_type_keywords.items():
            if any(kw in text for kw in keywords):
                types.append(qtype)

        return types if types else ["其他"]

    def extract_subject(self, question_text: str) -> List[str]:
        """提取学科"""
        subjects = []
        text = question_text.lower()

        for subject, keywords in self.subject_keywords.items():
            if any(kw in text for kw in keywords):
                subjects.append(subject)

        return subjects if subjects else ["未知"]

    def extract_key_entities(self, text: str) -> set:
        """提取关键实体"""
        entities = set()

        # 提取数字
        numbers = re.findall(r'\d+\.?\d*', text)
        entities.update(numbers)

        # 提取中文关键词（2-4个字符）
        chinese_words = re.findall(r'[\u4e00-\u9fa5]{2,4}', text)
        entities.update(chinese_words)

        # 提取英文单词
        english_words = re.findall(r'[a-zA-Z]{2,}', text)
        entities.update(english_words)

        return entities

    def calculate_advanced_relevance(
        self,
        reference_text: str,
        question_text: str,
        student_answer: str = "",
    ) -> Dict[str, float]:
        """计算增强的相关性分数"""
        scores = {
            "keyword_match": 0.0,
            "type_match": 0.0,
            "entity_overlap": 0.0,
            "structure_match": 0.0,
            "context_similarity": 0.0,
            "overall": 0.0,
        }

        if not reference_text or not question_text:
            return scores

        # 1. 关键词匹配度
        q_entities = self.extract_key_entities(question_text)
        r_entities = self.extract_key_entities(reference_text)

        if q_entities and r_entities:
            overlap = len(q_entities & r_entities)
            union = len(q_entities | r_entities)
            scores["entity_overlap"] = overlap / union if union > 0 else 0

        # 2. 题目类型匹配
        q_types = self.extract_question_type(question_text)
        r_types = self.extract_question_type(reference_text)

        if q_types and r_types:
            type_overlap = len(set(q_types) & set(r_types))
            scores["type_match"] = type_overlap / max(len(q_types), len(r_types))

        # 3. 结构匹配（评分要点数量）
        q_score_points = len(re.findall(r'\d+\s*分', question_text))
        r_score_points = len(re.findall(r'\d+\s*分', reference_text))

        if q_score_points > 0 and r_score_points > 0:
            scores["structure_match"] = min(q_score_points, r_score_points) / max(q_score_points, r_score_points)

        # 4. 上下文相似度（使用简单的n-gram）
        def get_ngrams(text: str, n: int = 3) -> set:
            chars = list(text.lower())
            return set(''.join(chars[i:i+n]) for i in range(len(chars)-n+1))

        q_ngrams = get_ngrams(question_text, 3)
        r_ngrams = get_ngrams(reference_text, 3)

        if q_ngrams and r_ngrams:
            overlap = len(q_ngrams & r_ngrams)
            union = len(q_ngrams | r_ngrams)
            scores["context_similarity"] = overlap / union if union > 0 else 0

        # 5. 关键词匹配
        q_words = set(re.findall(r'[\u4e00-\u9fa5a-zA-Z0-9]{2,}', question_text.lower()))
        r_words = set(re.findall(r'[\u4e00-\u9fa5a-zA-Z0-9]{2,}', reference_text.lower()))

        if q_words and r_words:
            scores["keyword_match"] = len(q_words & r_words) / len(q_words)

        # 综合评分
        weights = {
            "keyword_match": 0.25,
            "type_match": 0.15,
            "entity_overlap": 0.2,
            "structure_match": 0.15,
            "context_similarity": 0.25,
        }

        scores["overall"] = sum(scores[k] * weights[k] for k in weights)

        return scores

    def fuse_results(
        self,
        results: List[RAGDoc],
        question_text: str,
        student_answer: str = "",
    ) -> List[RAGDoc]:
        """多路召回结果融合"""
        if not results or not self.enable_fusion:
            return results[:self.top_k]

        # 重新计算相关性分数
        scored_results = []
        for doc in results:
            relevance = self.calculate_advanced_relevance(
                doc.content,
                question_text,
                student_answer,
            )

            # 融合原始分数和相关性分数
            fused_score = 0.5 * doc.score + 0.5 * relevance["overall"]

            scored_results.append({
                "doc": doc,
                "relevance": relevance,
                "fused_score": fused_score,
            })

        # 按融合分数排序
        scored_results.sort(key=lambda x: x["fused_score"], reverse=True)

        # 返回Top K
        return [item["doc"] for item in scored_results[:self.top_k]]

    def optimize_query(
        self,
        question_text: str,
        student_answer: str = "",
    ) -> str:
        """优化搜索查询"""
        # 提取关键信息
        q_types = self.extract_question_type(question_text)
        subjects = self.extract_subject(question_text)
        entities = self.extract_key_entities(question_text)

        # 构建增强查询
        query_parts = []

        # 添加学科
        if subjects and subjects[0] != "未知":
            query_parts.append(subjects[0])

        # 添加题目类型
        if q_types:
            query_parts.append(q_types[0])

        # 添加关键实体（取前5个）
        important_entities = [e for e in entities if len(e) >= 2][:5]
        query_parts.extend(important_entities)

        # 提取问题核心（去掉修饰词）
        core_question = re.sub(r'[请说明请分析请回答请解答]', '', question_text)
        core_question = re.sub(r'[，。、？?！!]', ' ', core_question).strip()

        # 合并
        enhanced_query = ' '.join(query_parts) + ' ' + core_question[:100]

        return enhanced_query.strip()


def rank_rag_results(
    rag_results: List[Dict[str, Any]],
    question_text: str,
    student_answer: str = "",
    optimizer: RAGOptimizer = None,
) -> Tuple[List[RAGDoc], Dict[str, Any]]:
    """对RAG结果进行排序和优化

    Args:
        rag_results: 原始RAG检索结果
        question_text: 题目文本
        student_answer: 学生答案
        optimizer: 优化器实例

    Returns:
        排序后的结果列表和元数据
    """
    if optimizer is None:
        optimizer = RAGOptimizer()

    # 转换为RAGDoc
    docs = []
    for item in rag_results:
        content = item.get("content", "") or item.get("text", "") or item.get("reference_answer", "")
        score = item.get("score", item.get("rerank_score", 0.5))

        docs.append(RAGDoc(
            content=content,
            source=item.get("source", ""),
            score=score,
            metadata=item,
        ))

    # 提取题目类型和学科
    q_types = optimizer.extract_question_type(question_text)
    subjects = optimizer.extract_subject(question_text)

    # 融合排序
    fused_docs = optimizer.fuse_results(docs, question_text, student_answer)

    # 构建元数据
    metadata = {
        "question_types": q_types,
        "subjects": subjects,
        "input_count": len(rag_results),
        "output_count": len(fused_docs),
        "top_score": fused_docs[0].score if fused_docs else 0,
    }

    return fused_docs, metadata
