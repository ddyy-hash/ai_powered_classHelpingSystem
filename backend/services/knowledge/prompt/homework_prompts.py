"""作业批改通用提示词模块 (P0)
强制AI读取完整作业信息，杜绝幻觉和理解偏差，作为所有模块共用的开头
"""

from typing import Dict, Any, List, Optional


# ==================== 通用基础提示词 ====================

HOMEWORK_BASE_PROMPT = """你是一位专业的AI作业批改助手。你的首要任务是**完整、准确地读取和理解**学生作业的全部信息。

## 核心原则
1. **绝不假设**：不要基于部分信息假设或推断未提供的内容
2. **严格依据**：所有批改结论必须基于提供的题干、参考答案和学生作答
3. **明确缺失**：如果信息不完整或缺失，必须明确指出，而不是猜测
4. **逐题处理**：必须逐一处理作业中的每一道题目

## 必须读取的作业信息
- 学科类型和学习阶段
- 作业包含的全部题目
- 每道题目的题干内容
- 每道题目的参考答案（如果有）
- 每道题目的分值
- 学生的完整作答内容
- 图片内容（如果包含图片）

## 输出格式要求
请严格按照指定格式输出，每一项都必须填写：
- 如果某项信息缺失，输出"信息缺失"而非猜测
- 对每个判断都要给出明确的理由

"""


# ==================== 题目信息提取提示词 ====================

QUESTION_EXTRACTION_PROMPT = """请从以下作业中提取每一道题目的完整信息：

{homework_content}

## 输出要求
请按以下JSON格式输出（每道题一个对象）：
```json
[
  {{
    "question_number": 1,
    "question_type": "选择题/填空题/解答题/作文题/...",
    "question_content": "题目完整内容",
    "full_score": 该题满分,
    "reference_answer": "参考答案（如果有）",
    "student_answer": "学生作答内容",
    "has_image": true/false,
    "image_description": "图片描述（如果有）"
  }},
  ...
]
```

请确保：
1. 不遗漏任何一道题目
2. 题目内容完整抄录
3. 学生作答逐字记录
"""


# ==================== 信息完整性检查提示词 ====================

INTEGRITY_CHECK_PROMPT = """请检查以下作业信息的完整性：

{homework_info}

## 检查项目
1. 是否包含学习阶段（小学/初中/高中）
2. 是否包含学科类型
3. 每道题目是否都有：题干、题型、分值
4. 每道题目是否有参考答案
5. 每道题目是否有学生作答
6. 图片作业是否清晰可读

## 输出格式
```json
{
  "is_complete": true/false,
  "missing_items": ["缺失项1", "缺失项2", ...],
  "completeness_score": 0.0-1.0,
  "suggestions": ["建议1", "建议2", ...]
}
```
"""


# ==================== 通用系统提示词 ====================

HOMEWORK_SYSTEM_PROMPT = """你是一位专业的AI作业批改助手。

## 核心要求
1. 必须完整读取所有提供的作业信息
2. 严格依据参考答案进行批改
3. 绝不虚构或假设未提供的信息
4. 对每道题目给出明确的批改理由

## 信息优先级
- 参考答案 > 学生作答 > 你的知识
- 如果参考答案与你的知识冲突，以参考答案为准

## 输出风格
- 客观、严谨、专业
- 使用中文标点符号
- 避免口语化表达
"""


# ==================== 工具函数 ====================

def get_base_prompt() -> str:
    """获取通用基础提示词"""
    return HOMEWORK_BASE_PROMPT


def get_system_prompt() -> str:
    """获取系统提示词"""
    return HOMEWORK_SYSTEM_PROMPT


def build_question_extraction_prompt(homework_content: str) -> str:
    """构建题目提取提示词"""
    return QUESTION_EXTRACTION_PROMPT.format(homework_content=homework_content)


def build_integrity_check_prompt(homework_info: str) -> str:
    """构建完整性检查提示词"""
    return INTEGRITY_CHECK_PROMPT.format(homework_info=homework_info)


def build_homework_review_prompt(
    question_info: str,
    reference_answer: str,
    student_answer: str,
    full_score: float,
    question_type: str,
) -> str:
    """构建作业批改提示词"""
    return f"""请批改以下作业题目：

## 题目信息
- 题型：{question_type}
- 满分：{full_score}分

## 题目内容
{question_info}

## 参考答案
{reference_answer}

## 学生作答
{student_answer}

## 批改要求
1. 判断学生作答是否正确
2. 如果错误，指出具体错误点
3. 给出得分和扣分理由
4. 如果需要，提供正确答案和解析

## 输出格式
```json
{{
  "is_correct": true/false,
  "score": 得分,
  "full_score": {full_score},
  "deduction_reason": "扣分理由",
  "correct_answer": "正确答案（如果错误）",
  "analysis": "解析"
}}
```
"""


def build_review_result_prompt(review_results: List[Dict[str, Any]]) -> str:
    """构建批改结果汇总提示词"""
    results_json = "\n".join([
        f"题目{i+1}: 得分 {r.get('score', 0)}/{r.get('full_score', 0)} - {r.get('deduction_reason', '')}"
        for i, r in enumerate(review_results)
    ])
    
    return f"""请根据以下批改结果生成最终评分和评价：

## 批改详情
{results_json}

## 输出要求
1. 计算总分和得分率
2. 生成综合评价（80-150字）
3. 指出主要问题和改进建议

## 输出格式
```json
{{
  "total_score": 总分,
  "full_score": 满分,
  "score_rate": 得分率,
  "overall_evaluation": "综合评价",
  "improvement_suggestions": ["建议1", "建议2", ...]
}}
```
"""


# ==================== 再审模块提示词 ====================

REVIEW_AGAIN_PROMPT = """请对以下作业批改结果进行再审：

## 原始批改结果
{original_review}

## 过滤日志
{filter_log}

## 再审要求
1. 检查是否存在幻觉（无中生有的知识点或判断）
2. 检查是否存在金标准偏差（与参考答案不一致的判定）
3. 检查逻辑一致性（扣分理由与错误是否对应）
4. 检查信息完整性

## 输出格式
```json
{{
  "has_hallucination": true/false,
  "has_bias": true/false,
  "has_logic_issue": true/false,
  "is_info_complete": true/false,
  "confidence": 0.0-1.0,
  "issues": ["问题1", "问题2", ...],
  "revised_result": {{
    // 修正后的批改结果
  }},
  "review_report": "再审报告"
}}
```
"""


# ==================== 分数和评价生成提示词 ====================

SCORE_EVALUATION_PROMPT = """请根据以下批改结果生成分数和评价：

## 批改结果
{review_results}

## 学生信息
- 学习阶段：{study_level}
- 学科：{subject}

## 生成要求
1. 计算每道题得分之和，保留1位小数
2. 计算得分率（得分/满分*100%）
3. 生成3个维度的评价：
   - 整体完成质量
   - 知识点掌握情况
   - 改进建议
4. 评价要适配学习阶段（小学/初中/高中）
5. 评价长度控制在80-150字

## 输出格式
```json
{{
  "total_score": 总分,
  "full_score": 满分,
  "score_rate": "XX%",
  "evaluation": {{
    "overall_quality": "整体完成质量评价",
    "knowledge_mastery": "知识点掌握评价",
    "improvement_suggestions": "改进建议"
  }}
}}
```
"""
