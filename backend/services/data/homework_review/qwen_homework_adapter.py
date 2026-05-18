"""作业批改 - Qwen模型适配器
将Kimi替换为Qwen，适配Qwen特有的提示词风格
"""

import os
from typing import Dict, Any, Optional


# ==================== 配置 ====================

# 环境变量控制：设置 USE_QWEN=true 启用Qwen
USE_QWEN = os.environ.get("USE_QWEN", "false").lower() == "true"


# ==================== Qwen批改提示词 ====================

QWEN_GRADING_SYSTEM_PROMPT = """你是通义千问，一位专业的AI作业批改助手。

## 核心要求
1. 必须完整读取所有提供的作业信息
2. 严格按照参考答案进行批改
3. 绝不虚构或假设未提供的信息
4. 对每道题目给出明确的批改理由

## 信息优先级
- 参考答案 > 学生作答 > 你的知识
- 如果参考答案与你的知识冲突，以参考答案为准

## 输出格式
返回JSON格式的批改结果，包含以下字段：
- correct: boolean - 是否正确
- score: float - 得分
- reason: string - 批改理由
- suggestion: string - 改进建议
- confidence: float - 置信度 (0.0-1.0)
"""


def build_qwen_question_prompt(
    question_region: dict,
    course: str,
) -> str:
    """构建Qwen题目批改提示词"""
    question_number = question_region.get("question_number", 1)
    question_text = question_region.get("question_text_ocr", "")
    answer_text = question_region.get("answer_text_ocr", "")
    formula_latex = question_region.get("formula_latex", "")
    
    # 从region中提取参考答案（如果有）
    reference_answer = question_region.get("reference_answer", "")
    
    # 基础提示词
    base_prompt = """你是一位专业的AI作业批改助手。你的首要任务是**完整、准确地读取和理解**学生作业的全部信息。

## 核心原则
1. **绝不假设**：不要基于部分信息假设或推断未提供的内容
2. **严格依据**：所有批改结论必须基于提供的题干、参考答案和学生作答
3. **明确缺失**：如果信息不完整或缺失，必须明确指出，而不是猜测
4. **逐题处理**：必须逐一处理作业中的每一道题目
"""
    
    return f"""{base_prompt}

请批改以下作业题目：

## 题目信息
- 学科：{course}
- 题号：{question_number}
- 题目内容：{question_text}
- 学生作答：{answer_text}
- 公式/图表：{formula_latex}
- 参考答案：{reference_answer if reference_answer else '无'}

## 批改要求
1. 判断学生作答是否正确
2. 如果错误，指出具体错误点
3. 给出得分和扣分理由
4. 如果需要，提供正确答案和解析

## 输出格式
请只返回一个JSON对象，不要返回Markdown：
{{"correct":true,"score":1.0,"reason":"...","suggestion":"...","confidence":0.9}}
"""


def parse_qwen_json_content(content: str) -> Optional[dict]:
    """解析Qwen返回的JSON内容"""
    import json
    import re
    
    # 尝试直接解析
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        pass
    
    # 尝试从Markdown代码块中提取
    json_match = re.search(r'```json\s*([\s\S]*?)\s*```', content)
    if json_match:
        try:
            return json.loads(json_match.group(1))
        except json.JSONDecodeError:
            pass
    
    # 尝试从大括号中提取
    brace_match = re.search(r'\{[\s\S]*\}', content)
    if brace_match:
        try:
            return json.loads(brace_match.group(0))
        except json.JSONDecodeError:
            pass
    
    return None


def _normalize_correct_flag(correct_flag) -> Optional[bool]:
    """标准化correct标志"""
    if correct_flag is None:
        return None
    if isinstance(correct_flag, bool):
        return correct_flag
    if isinstance(correct_flag, str):
        lower = correct_flag.lower().strip()
        if lower in ("true", "1", "yes", "correct", "right", "正确"):
            return True
        if lower in ("false", "0", "no", "incorrect", "wrong", "错误"):
            return False
    try:
        return bool(int(correct_flag))
    except (TypeError, ValueError):
        pass
    return None


async def grade_question_with_qwen(
    question_region: dict,
    course: str,
    qwen_client,
) -> dict:
    """使用Qwen批改题目"""
    prompt = build_qwen_question_prompt(question_region, course)
    
    result = await qwen_client.chat(
        messages=[
            {
                "role": "system",
                "content": QWEN_GRADING_SYSTEM_PROMPT,
            },
            {
                "role": "user", 
                "content": prompt,
            },
        ],
        model="qwen-max",
        temperature=0.3,
        max_tokens=1024,
    )
    
    if "choices" not in result or not result["choices"]:
        return {
            **question_region,
            "correct": None,
            "score": 0.0,
            "reason": result.get("error", "Qwen question review failed"),
            "suggestion": "请人工批改",
            "grading_confidence": 0.0,
            "decision_source": "qwen_question_error",
        }
    
    raw_content = result["choices"][0]["message"]["content"]
    parsed = parse_qwen_json_content(raw_content) or {}
    
    confidence = parsed.get("confidence", parsed.get("grading_confidence", 0.82))
    try:
        confidence = round(float(confidence), 4)
    except (TypeError, ValueError):
        confidence = 0.82
    
    return {
        **question_region,
        "correct": _normalize_correct_flag(parsed.get("correct")),
        "score": parsed.get("score", 1.0 if _normalize_correct_flag(parsed.get("correct")) else 0.0),
        "reason": parsed.get("reason") or parsed.get("analysis") or "",
        "suggestion": parsed.get("suggestion") or "请根据参考答案修正答案",
        "grading_confidence": confidence,
        "anchor_confidence": 0.9 if question_region.get("answer_bbox_px") else 0.0,
        "decision_source": "qwen_question_review",
        "qwen_verdict": "document_question_reviewed",
    }


def is_qwen_enabled() -> bool:
    """检查是否启用Qwen"""
    return USE_QWEN
