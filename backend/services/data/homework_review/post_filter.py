"""后置过滤模块 - 批改结果过滤
验证LLM返回的批改结果的合理性，过滤异常结果，提高批改质量
"""

from typing import Dict, Any, List, Optional, Tuple
import re


class PostFilterResult:
    """后置过滤结果"""
    def __init__(
        self,
        is_valid: bool,
        corrected_result: Dict[str, Any],
        filter_log: List[str],
        issues: List[str],
        confidence: float = 1.0
    ):
        self.is_valid = is_valid
        self.corrected_result = corrected_result
        self.filter_log = filter_log
        self.issues = issues
        self.confidence = confidence


def validate_score(score: Any, full_score: float = None) -> Tuple[bool, float]:
    """验证分数的合理性"""
    try:
        score_float = float(score)
        
        # 检查是否在有效范围内
        if score_float < 0:
            return False, 0.0
        
        # 如果有满分限制
        if full_score is not None:
            if score_float > full_score:
                return False, full_score
        
        return True, score_float
    except (TypeError, ValueError):
        return False, 0.0


def validate_correct_flag(correct: Any) -> Tuple[bool, Optional[bool]]:
    """验证correct标志的合理性"""
    if correct is None:
        return True, None
    
    if isinstance(correct, bool):
        return True, correct
    
    # 尝试解析字符串
    if isinstance(correct, str):
        lower = correct.strip().lower()
        if lower in ("true", "1", "yes", "correct", "right", "正确", "对", "t"):
            return True, True
        if lower in ("false", "0", "no", "incorrect", "wrong", "错误", "错", "f"):
            return True, False
    
    # 尝试数值转换
    try:
        val = int(correct)
        return True, bool(val)
    except (TypeError, ValueError):
        pass
    
    return False, None


def check_hallucination(result: Dict[str, Any], question_text: str, reference_answer: str = "") -> List[str]:
    """检查是否存在幻觉（无中生有的知识点或判断）
    
    Returns:
        发现的问题列表
    """
    issues = []
    
    reason = result.get("reason", "")
    suggestion = result.get("suggestion", "")
    
    # 检查reason是否为空（对于错误题目）
    if result.get("correct") is False and not reason:
        issues.append("错误题目缺少批改理由")
    
    # 检查suggestion是否为空
    if not suggestion:
        issues.append("缺少改进建议")
    
    # 检查reason长度是否过短
    if reason and len(reason) < 5:
        issues.append(f"批改理由过短: '{reason}'")
    
    # 检查是否包含不确定的表述（可能表示模型不确定）
    uncertain_phrases = [
        "不确定", "可能是", "也许", "大概", "应该", "可能对", 
        "unable", "uncertain", "maybe", "perhaps"
    ]
    combined_text = (reason + suggestion).lower()
    for phrase in uncertain_phrases:
        if phrase in combined_text:
            issues.append(f"包含不确定表述: '{phrase}'")
    
    return issues


def check_bias(result: Dict[str, Any], reference_answer: str = "", prefilter_confidence: float = 1.0) -> List[str]:
    """检查是否存在金标准偏差（与参考答案不一致的判定）
    
    Returns:
        发现的问题列表
    """
    issues = []
    
    # 如果有参考答案，进行比对
    if not reference_answer:
        return issues
    
    # 提取参考答案中的关键判断词
    ref_lower = reference_answer.lower()
    
    # 常见答案模式
    is_correct_ref = any(kw in ref_lower for kw in ["正确", "对", "正确答案为", "答案是", "答案：", "true", "correct", "yes"])
    is_incorrect_ref = any(kw in ref_lower for kw in ["错误", "错", "不正确", "false", "incorrect", "wrong", "no"])
    
    if is_correct_ref or is_incorrect_ref:
        correct = result.get("correct")
        
        # 如果参考答案说正确，但模型判断错误
        if is_correct_ref and correct is False:
            issues.append("与参考答案不一致: 参考答案正确，但判定为错误")
        
        # 如果参考答案说错误，但模型判断正确
        if is_incorrect_ref and correct is True:
            issues.append("与参考答案不一致: 参考答案错误，但判定为正确")
    
    # 如果前置过滤置信度低，标记可能的偏差
    if prefilter_confidence < 0.5 and reference_answer:
        issues.append(f"参考答案相关性低({prefilter_confidence:.2f})，可能存在偏差")
    
    return issues


def check_logic_consistency(result: Dict[str, Any]) -> List[str]:
    """检查逻辑一致性（扣分理由与错误是否对应）
    
    Returns:
        发现的问题列表
    """
    issues = []
    
    correct = result.get("correct")
    score = result.get("score", 0)
    reason = result.get("reason", "")
    
    # 如果判断正确，分数应该较高
    if correct is True and score < 0.5:
        issues.append(f"逻辑不一致: 判定正确但得分很低({score})")
    
    # 如果判断错误，分数应该较低
    if correct is False and score >= 0.9:
        issues.append(f"逻辑不一致: 判定错误但得分很高({score})")
    
    # 如果有扣分理由，但分数很高
    if "扣分" in reason or "错误" in reason:
        if score >= 0.8:
            issues.append(f"逻辑不一致: 有扣分理由但得分很高({score})")
    
    return issues


def filter_grading_result(
    result: Dict[str, Any],
    question_text: str = "",
    reference_answer: str = "",
    full_score: float = None,
    prefilter_confidence: float = 1.0,
) -> PostFilterResult:
    """过滤批改结果，修正异常值
    
    Args:
        result: LLM返回的原始批改结果
        question_text: 题目文本（用于幻觉检测）
        reference_answer: 参考答案（用于偏差检测）
        full_score: 满分
        prefilter_confidence: 前置过滤置信度
        
    Returns:
        PostFilterResult: 过滤后的结果
    """
    filter_log = []
    all_issues = []
    
    corrected = dict(result)
    
    # 1. 验证并修正correct标志
    is_valid, corrected_correct = validate_correct_flag(result.get("correct"))
    if not is_valid:
        filter_log.append(f"correct标志异常: {result.get('correct')} -> {corrected_correct}")
        all_issues.append("correct标志异常，已修正")
    corrected["correct"] = corrected_correct
    
    # 2. 验证并修正score
    is_valid, corrected_score = validate_score(result.get("score"), full_score)
    if not is_valid:
        filter_log.append(f"分数异常: {result.get('score')} -> {corrected_score}")
        all_issues.append(f"分数已修正: {corrected_score}")
    corrected["score"] = corrected_score
    
    # 3. 幻觉检测
    hallucination_issues = check_hallucination(corrected, question_text, reference_answer)
    if hallucination_issues:
        filter_log.extend([f"幻觉: {i}" for i in hallucination_issues])
        all_issues.extend(hallucination_issues)
    
    # 4. 偏差检测
    bias_issues = check_bias(corrected, reference_answer, prefilter_confidence)
    if bias_issues:
        filter_log.extend([f"偏差: {i}" for i in bias_issues])
        all_issues.extend(bias_issues)
    
    # 5. 逻辑一致性检测
    logic_issues = check_logic_consistency(corrected)
    if logic_issues:
        filter_log.extend([f"逻辑: {i}" for i in logic_issues])
        all_issues.extend(logic_issues)
    
    # 计算置信度
    base_confidence = result.get("confidence", result.get("grading_confidence", 0.8))
    if all_issues:
        # 有问题时降低置信度
        confidence = max(0.3, base_confidence - len(all_issues) * 0.15)
        filter_log.append(f"最终置信度: {confidence:.2f} (原始: {base_confidence})")
    else:
        confidence = base_confidence
    
    is_valid = len(all_issues) == 0
    
    return PostFilterResult(
        is_valid=is_valid,
        corrected_result=corrected,
        filter_log=filter_log,
        issues=all_issues,
        confidence=confidence
    )


def filter_batch_results(
    results: List[Dict[str, Any]],
    question_regions: List[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """批量过滤批改结果
    
    Args:
        results: 批改结果列表
        question_regions: 题目区域列表（用于获取参考答案）
        
    Returns:
        过滤后的结果列表
    """
    if question_regions is None:
        question_regions = [{}] * len(results)
    
    filtered_results = []
    
    for i, result in enumerate(results):
        region = question_regions[i] if i < len(question_regions) else {}
        
        question_text = region.get("question_text_ocr", "")
        reference_answer = region.get("reference_answer", region.get("reference_answer_filtered", ""))
        full_score = region.get("full_score")
        prefilter_confidence = region.get("prefilter_confidence", 1.0)
        
        filter_result = filter_grading_result(
            result=result,
            question_text=question_text,
            reference_answer=reference_answer,
            full_score=full_score,
            prefilter_confidence=prefilter_confidence,
        )
        
        # 添加过滤日志
        filtered_result = filter_result.corrected_result
        filtered_result["_postfilter_log"] = filter_result.filter_log
        filtered_result["_postfilter_issues"] = filter_result.issues
        filtered_result["postfilter_confidence"] = filter_result.confidence
        filtered_result["postfilter_valid"] = filter_result.is_valid
        
        filtered_results.append(filtered_result)
    
    return filtered_results
