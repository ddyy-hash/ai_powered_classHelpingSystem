"""再审模块 - 批改结果复查
对低置信度的批改结果进行二次审查，提高整体批改质量
"""

from typing import Dict, Any, List, Optional
import json


class ReReviewResult:
    """再审结果"""
    def __init__(
        self,
        needs_review: bool,
        original_result: Dict[str, Any],
        revised_result: Optional[Dict[str, Any]],
        review_report: str,
        confidence: float,
        issues: List[str] = None,
    ):
        self.needs_review = needs_review
        self.original_result = original_result
        self.revised_result = revised_result
        self.review_report = review_report
        self.confidence = confidence
        self.issues = issues or []


def should_review(
    confidence: float,
    has_issues: bool = False,
    postfilter_valid: bool = True,
) -> bool:
    """判断是否需要再审
    
    Args:
        confidence: 当前置信度
        has_issues: 后置过滤是否发现问题
        postfilter_valid: 后置过滤是否有效
        
    Returns:
        是否需要再审
    """
    # 低置信度需要再审
    if confidence < 0.5:
        return True
    
    # 后置过滤发现问题且未通过验证
    if has_issues and not postfilter_valid:
        return True
    
    # 置信度在临界区间，需要人工复核
    if 0.5 <= confidence < 0.7:
        return True
    
    return False


async def review_grading_result(
    result: Dict[str, Any],
    question_region: dict,
    qwen_client,
    review_prompt: str = None,
) -> ReReviewResult:
    """对单个批改结果进行再审
    
    Args:
        result: 原始批改结果
        question_region: 题目区域信息
        qwen_client: Qwen客户端
        review_prompt: 自定义再审提示词
        
    Returns:
        ReReviewResult: 再审结果
    """
    # 构建再审提示词
    if review_prompt is None:
        review_prompt = """你是一位严谨的作业批改审核员。请对以下批改结果进行复查，检
查是否存在问题。

## 原始批改结果
{result_json}

## 题目信息
- 题目内容：{question_text}
- 学生作答：{student_answer}
- 参考答案：{reference_answer}

## 复查要求
1. 检查是否存在幻觉（无中生有的知识点或判断）
2. 检查是否存在金标准偏差（与参考答案不一致的判定）
3. 检查逻辑一致性（扣分理由与错误是否对应）
4. 检查信息完整性

## 输出格式
请返回一个JSON对象：
{{
  "needs_review": true/false,
  "confidence": 0.0-1.0,
  "issues": ["问题1", "问题2", ...],
  "revised_result": {{
    // 修正后的批改结果（如果有）
  }},
  "review_report": "复查报告"
}}
"""
    
    question_text = question_region.get("question_text_ocr", "")
    student_answer = question_region.get("answer_text_ocr", "")
    reference_answer = question_region.get("reference_answer", question_region.get("reference_answer_filtered", ""))
    
    result_json = json.dumps({
        "correct": result.get("correct"),
        "score": result.get("score"),
        "reason": result.get("reason"),
        "suggestion": result.get("suggestion"),
    }, ensure_ascii=False, indent=2)
    
    prompt = review_prompt.format(
        result_json=result_json,
        question_text=question_text,
        student_answer=student_answer,
        reference_answer=reference_answer or "无",
    )
    
    messages = [
        {
            "role": "system",
            "content": "你是严格的作业批改审核员，只根据提供的题目和学生作答进行复查。"
        },
        {
            "role": "user",
            "content": prompt
        }
    ]
    
    try:
        response = await qwen_client.chat(
            messages=messages,
            model="qwen-max",
            temperature=0.2,
            max_tokens=1024,
        )
        
        if "choices" not in response or not response["choices"]:
            return ReReviewResult(
                needs_review=False,
                original_result=result,
                revised_result=None,
                review_report="再审请求失败",
                confidence=result.get("confidence", result.get("grading_confidence", 0.8)),
                issues=["再审API调用失败"]
            )
        
        content = response["choices"][0]["message"]["content"]
        
        # 解析JSON响应
        try:
            # 尝试直接解析
            review_data = json.loads(content)
        except json.JSONDecodeError:
            # 尝试从文本中提取
            import re
            match = re.search(r'\{[\s\S]*\}', content)
            if match:
                try:
                    review_data = json.loads(match.group(0))
                except json.JSONDecodeError:
                    return ReReviewResult(
                        needs_review=False,
                        original_result=result,
                        revised_result=None,
                        review_report=f"解析失败: {content[:200]}",
                        confidence=result.get("confidence", 0.8),
                        issues=["解析再审响应失败"]
                    )
            else:
                return ReReviewResult(
                    needs_review=False,
                    original_result=result,
                    revised_result=None,
                    review_report=f"无法提取JSON: {content[:200]}",
                    confidence=result.get("confidence", 0.8),
                    issues=["无法提取再审响应"]
                )
        
        needs_review = review_data.get("needs_review", False)
        confidence = review_data.get("confidence", 0.8)
        issues = review_data.get("issues", [])
        review_report = review_data.get("review_report", "")
        revised_result = review_data.get("revised_result")
        
        return ReReviewResult(
            needs_review=needs_review,
            original_result=result,
            revised_result=revised_result,
            review_report=review_report,
            confidence=confidence,
            issues=issues,
        )
        
    except Exception as e:
        return ReReviewResult(
            needs_review=False,
            original_result=result,
            revised_result=None,
            review_report=f"再审异常: {str(e)}",
            confidence=result.get("confidence", 0.8),
            issues=[str(e)]
        )


async def review_batch_results(
    results: List[Dict[str, Any]],
    question_regions: List[Dict[str, Any]],
    qwen_client,
    min_confidence: float = 0.5,
    max_review_count: int = 5,
) -> List[Dict[str, Any]]:
    """批量再审批改结果
    
    对低置信度或后置过滤失败的结果进行再审
    
    Args:
        results: 批改结果列表
        question_regions: 题目区域列表
        qwen_client: Qwen客户端
        min_confidence: 再审阈值
        max_review_count: 最大再审数量
        
    Returns:
        处理后的结果列表
    """
    # 筛选需要再审的结果
    review_candidates = []
    for i, result in enumerate(results):
        region = question_regions[i] if i < len(question_regions) else {}
        
        confidence = result.get("confidence", result.get("grading_confidence", 0.8))
        has_issues = bool(result.get("_postfilter_issues"))
        postfilter_valid = result.get("postfilter_valid", True)
        
        if should_review(confidence, has_issues, postfilter_valid):
            review_candidates.append((i, result, region))
    
    # 限制再审数量
    review_candidates = review_candidates[:max_review_count]
    
    review_log = []
    review_log.append(f"待再审: {len(review_candidates)} / {len(results)} 条")
    
    # 执行再审
    reviewed_indices = set()
    for i, result, region in review_candidates:
        review_result = await review_grading_result(result, region, qwen_client)
        
        if review_result.needs_review and review_result.revised_result:
            # 应用修正后的结果
            results[i].update(review_result.revised_result)
            results[i]["rereview_confidence"] = review_result.confidence
            results[i]["rereview_report"] = review_result.review_report
            results[i]["rereview_issues"] = review_result.issues
        else:
            # 保持原结果
            results[i]["rereview_confidence"] = review_result.confidence
            results[i]["rereview_report"] = review_result.review_report
        
        reviewed_indices.add(i)
        review_log.append(f"结果{i}: 需修正={review_result.needs_review}, 置信度={review_result.confidence:.2f}")
    
    # 记录再审日志
    for i in range(len(results)):
        if i in reviewed_indices:
            results[i]["_rereview_log"] = review_log
        else:
            results[i]["_rereview_log"] = ["无需再审"]
    
    return results
