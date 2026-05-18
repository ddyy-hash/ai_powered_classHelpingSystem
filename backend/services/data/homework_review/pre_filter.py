"""前置过滤模块 - RAG信息过滤
在调用LLM前过滤和增强RAG检索的参考答案信息，减少噪声，提高批改准确性
"""

from typing import Dict, Any, List, Optional
import re


class PreFilterResult:
    """前置过滤结果"""
    def __init__(
        self,
        filtered_reference: str,
        confidence: float,
        filter_log: List[str],
        relevance_scores: Optional[Dict[str, float]] = None
    ):
        self.filtered_reference = filtered_reference
        self.confidence = confidence
        self.filter_log = filter_log
        self.relevance_scores = relevance_scores or {}


def extract_key_requirements(reference_text: str) -> List[str]:
    """提取参考答案中的关键要求"""
    requirements = []
    
    # 提取评分要点 (如 "答对得X分", "X分/空")
    score_patterns = [
        r'(\d+)\s*分(?:/|每)[空点题]',
        r'答对(?:得|给)\s*(\d+)\s*分',
        r'(\d+)\s*分\s*(?:给|得)',
        r'每个(?:空|题|点)\s*(\d+)\s*分',
    ]
    for pattern in score_patterns:
        matches = re.findall(pattern, reference_text)
        requirements.extend([f"得分点: {m}分" for m in matches])
    
    # 提取关键步骤
    step_patterns = [
        r'第[一二三四五六七八九十\d]+[步部]',
        r'首先|其次|最后|然后',
        r'解[：:]',
    ]
    for pattern in step_patterns:
        if re.search(pattern, reference_text):
            requirements.append(f"包含步骤: {pattern}")
    
    # 提取关键词
    key_terms = re.findall(r'["""](.+?)["""]|（.+?）', reference_text)
    for term in key_terms[:5]:  # 最多5个
        requirements.append(f"关键术语: {term}")
    
    return requirements


def calculate_relevance(
    reference_text: str,
    question_text: str,
    student_answer: str = ""
) -> Dict[str, float]:
    """计算RAG检索结果与当前题目的相关性"""
    scores = {
        "question_match": 0.0,
        "answer_match": 0.0,
        "keyword_overlap": 0.0,
        "overall": 0.0
    }
    
    if not reference_text:
        return scores
    
    # 问题匹配度
    q_keywords = set(re.findall(r'[\u4e00-\u9fa5a-zA-Z0-9]{2,}', question_text.lower()))
    r_keywords = set(re.findall(r'[\u4e00-\u9fa5a-zA-Z0-9]{2,}', reference_text.lower()))
    
    if q_keywords:
        scores["question_match"] = len(q_keywords & r_keywords) / len(q_keywords)
    
    # 答案匹配度
    if student_answer:
        s_keywords = set(re.findall(r'[\u4e00-\u9fa5a-zA-Z0-9]{2,}', student_answer.lower()))
        if s_keywords:
            scores["answer_match"] = len(s_keywords & r_keywords) / len(s_keywords)
    
    # 关键词重叠度
    if r_keywords:
        all_keywords = q_keywords | r_keywords
        scores["keyword_overlap"] = len(q_keywords & r_keywords) / len(all_keywords)
    
    # 综合评分
    weights = {"question_match": 0.5, "answer_match": 0.3, "keyword_overlap": 0.2}
    scores["overall"] = sum(scores[k] * weights[k] for k in weights)
    
    return scores


def filter_rag_reference(
    rag_references: List[Dict[str, Any]],
    question_text: str,
    student_answer: str = "",
    min_relevance: float = 0.3,
) -> PreFilterResult:
    """过滤RAG检索结果，返回与当前题目最相关的参考答案
    
    Args:
        rag_references: RAG检索返回的参考答案列表
        question_text: 题目文本
        student_answer: 学生答案（可选，用于相关性计算）
        min_relevance: 最低相关性阈值
        
    Returns:
        PreFilterResult: 过滤后的结果
    """
    filter_log = []
    filter_log.append(f"输入: {len(rag_references)} 条RAG检索结果")
    
    if not rag_references:
        filter_log.append("无RAG检索结果，返回空")
        return PreFilterResult(
            filtered_reference="",
            confidence=0.0,
            filter_log=filter_log,
            relevance_scores={}
        )
    
    # 计算每条检索结果的相关性
    scored_refs = []
    for idx, ref in enumerate(rag_references):
        ref_text = ref.get("content", "") or ref.get("text", "") or ref.get("reference_answer", "")
        
        relevance = calculate_relevance(ref_text, question_text, student_answer)
        
        scored_refs.append({
            "index": idx,
            "text": ref_text,
            "relevance": relevance,
            "source": ref.get("source", ""),
        })
        
        filter_log.append(
            f"Ref[{idx}] 相关性: {relevance['overall']:.2f} "
            f"(问题:{relevance['question_match']:.2f}, "
            f"答案:{relevance['answer_match']:.2f})"
        )
    
    # 按相关性排序
    scored_refs.sort(key=lambda x: x["relevance"]["overall"], reverse=True)
    
    # 过滤低相关性结果
    filtered_refs = [r for r in scored_refs if r["relevance"]["overall"] >= min_relevance]
    
    if not filtered_refs:
        filter_log.append(f"无相关性>= {min_relevance}的结果，使用最高相关性结果")
        filtered_refs = [scored_refs[0]] if scored_refs else []
    
    filter_log.append(f"过滤后保留: {len(filtered_refs)} 条结果")
    
    # 合并过滤后的参考答案
    if filtered_refs:
        # 取前3条最相关的结果
        top_refs = filtered_refs[:3]
        
        # 构建结构化的参考答案
        reference_parts = []
        for ref in top_refs:
            text = ref["text"]
            if text:
                # 提取关键要求
                key_reqs = extract_key_requirements(text)
                if key_reqs:
                    reference_parts.append(f"要点: {', '.join(key_reqs)}\n答案: {text}")
                else:
                    reference_parts.append(text)
        
        filtered_reference = "\n\n".join(reference_parts)
        
        # 计算置信度（基于最高相关性）
        confidence = top_refs[0]["relevance"]["overall"] if top_refs else 0.0
        
        relevance_scores = top_refs[0]["relevance"]
    else:
        filtered_reference = ""
        confidence = 0.0
        relevance_scores = {}
    
    return PreFilterResult(
        filtered_reference=filtered_reference,
        confidence=confidence,
        filter_log=filter_log,
        relevance_scores=relevance_scores
    )


def enhance_question_region(
    question_region: dict,
    rag_references: List[Dict[str, Any]] = None,
) -> dict:
    """增强题目区域信息，添加过滤后的RAG参考答案
    
    Args:
        question_region: 题目区域数据
        rag_references: RAG检索返回的参考答案列表
        
    Returns:
        增强后的题目区域
    """
    enhanced = dict(question_region)
    enhanced["_prefilter_log"] = []
    
    if not rag_references:
        enhanced["reference_answer_filtered"] = question_region.get("reference_answer", "")
        enhanced["prefilter_confidence"] = 1.0
        return enhanced
    
    question_text = question_region.get("question_text_ocr", "")
    student_answer = question_region.get("answer_text_ocr", "")
    
    # 执行前置过滤
    result = filter_rag_reference(
        rag_references=rag_references,
        question_text=question_text,
        student_answer=student_answer,
    )
    
    # 将过滤结果添加到题目区域
    enhanced["reference_answer_filtered"] = result.filtered_reference
    enhanced["prefilter_confidence"] = result.confidence
    enhanced["_prefilter_log"] = result.filter_log
    enhanced["relevance_scores"] = result.relevance_scores
    
    # 如果有过滤后的参考答案，优先使用
    if result.filtered_reference:
        enhanced["reference_answer"] = result.filtered_reference
    
    return enhanced
