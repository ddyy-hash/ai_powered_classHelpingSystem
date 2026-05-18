"""分数和评价生成模块
根据批改结果生成最终评分和综合评价
"""

from typing import Dict, Any, List, Optional
import json


def calculate_total_score(
    results: List[Dict[str, Any]],
    full_scores: List[float] = None,
) -> Dict[str, float]:
    """计算总分和得分率
    
    Args:
        results: 批改结果列表
        full_scores: 每题满分列表（可选）
        
    Returns:
        包含total_score, full_score, score_rate的字典
    """
    total_score = 0.0
    full_score = 0.0
    
    for i, result in enumerate(results):
        score = result.get("score", 0.0)
        
        if full_scores and i < len(full_scores):
            fs = full_scores[i]
        else:
            fs = result.get("full_score", 1.0)
        
        total_score += score if score is not None else 0.0
        full_score += fs if fs else 1.0
    
    score_rate = (total_score / full_score * 100) if full_score > 0 else 0.0
    
    return {
        "total_score": round(total_score, 1),
        "full_score": full_score,
        "score_rate": round(score_rate, 1),
    }


def analyze_knowledge_points(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """分析知识点掌握情况
    
    Args:
        results: 批改结果列表
        
    Returns:
        知识点分析结果
    """
    correct_count = 0
    incorrect_count = 0
    total_confidence = 0.0
    
    for result in results:
        correct = result.get("correct")
        confidence = result.get("confidence", result.get("grading_confidence", 0.8))
        
        if correct is True:
            correct_count += 1
        elif correct is False:
            incorrect_count += 1
        
        total_confidence += confidence
    
    avg_confidence = total_confidence / len(results) if results else 0.0
    
    # 分析问题类型
    weak_points = []
    for result in results:
        if result.get("correct") is False:
            reason = result.get("reason", "")
            # 提取关键词作为薄弱点
            if "计算" in reason:
                weak_points.append("计算能力")
            if "概念" in reason or "理解" in reason:
                weak_points.append("概念理解")
            if "步骤" in reason or "过程" in reason:
                weak_points.append("解题步骤")
            if "格式" in reason or "规范" in reason:
                weak_points.append("格式规范")
    
    # 去重
    weak_points = list(set(weak_points))[:3]
    
    return {
        "correct_count": correct_count,
        "incorrect_count": incorrect_count,
        "total_questions": len(results),
        "accuracy_rate": round(correct_count / len(results) * 100, 1) if results else 0,
        "avg_confidence": round(avg_confidence, 2),
        "weak_points": weak_points,
    }


def generate_improvement_suggestions(
    analysis: Dict[str, Any],
    study_level: str = "初中",
) -> List[str]:
    """生成改进建议
    
    Args:
        analysis: 知识点分析结果
        study_level: 学习阶段
        
    Returns:
        改进建议列表
    """
    suggestions = []
    
    accuracy = analysis.get("accuracy_rate", 0)
    weak_points = analysis.get("weak_points", [])
    avg_confidence = analysis.get("avg_confidence", 0)
    
    # 根据正确率生成建议
    if accuracy >= 90:
        suggestions.append("整体表现优秀，请继续保持认真的学习态度")
    elif accuracy >= 70:
        suggestions.append("基础知识掌握较好，建议针对错题进行巩固练习")
    elif accuracy >= 50:
        suggestions.append("需要加强基础知识的学习，建议回顾课本相关内容")
    else:
        suggestions.append("建议重新学习本章内容，从基础概念开始")
    
    # 根据薄弱点生成建议
    if "计算能力" in weak_points:
        suggestions.append("加强计算训练，注意运算细节和验算")
    if "概念理解" in weak_points:
        suggestions.append("深入理解基本概念，可通过举例加深印象")
    if "解题步骤" in weak_points:
        suggestions.append("规范解题步骤，养成良好的解题习惯")
    if "格式规范" in weak_points:
        suggestions.append("注意书写规范，按照要求格式作答")
    
    # 根据置信度生成建议
    if avg_confidence < 0.6:
        suggestions.append("部分题目批改置信度较低，建议请教老师确认")
    
    return suggestions[:3]


def generate_evaluation(
    total_score: float,
    full_score: float,
    score_rate: float,
    analysis: Dict[str, Any],
    study_level: str = "初中",
    course: str = "",
) -> Dict[str, Any]:
    """生成综合评价
    
    Args:
        total_score: 总分
        full_score: 满分
        score_rate: 得分率
        analysis: 知识点分析结果
        study_level: 学习阶段
        course: 学科
        
    Returns:
        综合评价字典
    """
    # 生成整体评价
    if score_rate >= 90:
        evaluation = f"本次{course}作业完成非常出色，正确率高达{analysis['accuracy_rate']}%。"
    elif score_rate >= 80:
        evaluation = f"本次{course}作业完成较好，正确率为{analysis['accuracy_rate']}%。"
    elif score_rate >= 70:
        evaluation = f"本次{course}作业完成一般，正确率为{analysis['accuracy_rate']}%，还有提升空间。"
    elif score_rate >= 60:
        evaluation = f"本次{course}作业完成不太理想，正确率为{analysis['accuracy_rate']}%，需要加强练习。"
    else:
        evaluation = f"本次{course}作业存在较多问题，正确率仅为{analysis['accuracy_rate']}%，建议及时复习。"
    
    # 添加知识点评价
    weak_points = analysis.get("weak_points", [])
    if weak_points:
        evaluation += f"建议加强{weak_points[0]}方面的训练。"
    
    # 生成改进建议
    suggestions = generate_improvement_suggestions(analysis, study_level)
    
    return {
        "total_score": total_score,
        "full_score": full_score,
        "score_rate": score_rate,
        "evaluation": evaluation,
        "knowledge_analysis": {
            "correct_count": analysis["correct_count"],
            "incorrect_count": analysis["incorrect_count"],
            "total_questions": analysis["total_questions"],
            "accuracy_rate": analysis["accuracy_rate"],
            "weak_points": analysis["weak_points"],
        },
        "improvement_suggestions": suggestions,
    }


async def generate_score_and_evaluation(
    results: List[Dict[str, Any]],
    course: str = "",
    study_level: str = "初中",
    qwen_client = None,
) -> Dict[str, Any]:
    """生成最终分数和评价
    
    Args:
        results: 批改结果列表
        course: 学科
        study_level: 学习阶段
        qwen_client: Qwen客户端（可选，用于AI生成评价）
        
    Returns:
        包含分数和评价的字典
    """
    # 提取满分
    full_scores = [r.get("full_score", 1.0) for r in results]
    
    # 计算总分
    score_info = calculate_total_score(results, full_scores)
    
    # 分析知识点
    analysis = analyze_knowledge_points(results)
    
    # 如果有Qwen客户端，使用AI生成更详细的评价
    if qwen_client:
        prompt = f"""请根据以下作业批改信息生成综合评价：

## 基本信息
- 学科：{course}
- 学习阶段：{study_level}
- 总分：{score_info['total_score']} / {score_info['full_score']}
- 得分率：{score_info['score_rate']}%
- 正确题数：{analysis['correct_count']} / {analysis['total_questions']}

## 知识点分析
- 正确率：{analysis['accuracy_rate']}%
- 薄弱点：{', '.join(analysis['weak_points']) if analysis['weak_points'] else '无明显薄弱点'}
- 平均置信度：{analysis['avg_confidence']}

## 输出要求
生成80-150字的中文综合评价，包括：
1. 整体完成质量评价
2. 知识点掌握情况
3. 改进建议

请只返回一个JSON对象：
{{
  "total_score": {score_info['total_score']},
  "full_score": {score_info['full_score']},
  "score_rate": "{score_info['score_rate']}%",
  "evaluation": "综合评价内容",
  "knowledge_mastery": "知识点掌握情况",
  "improvement_suggestions": ["建议1", "建议2"]
}}
"""
        messages = [
            {"role": "system", "content": "你是专业的作业批改评价助手。"},
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = await qwen_client.chat(
                messages=messages,
                model="qwen-max",
                temperature=0.3,
                max_tokens=512,
            )
            
            if "choices" in response and response["choices"]:
                content = response["choices"][0]["message"]["content"]
                try:
                    ai_eval = json.loads(content)
                    return ai_eval
                except json.JSONDecodeError:
                    pass
        except Exception:
            pass
    
    # 使用规则生成评价
    return generate_evaluation(
        total_score=score_info["total_score"],
        full_score=score_info["full_score"],
        score_rate=score_info["score_rate"],
        analysis=analysis,
        study_level=study_level,
        course=course,
    )
