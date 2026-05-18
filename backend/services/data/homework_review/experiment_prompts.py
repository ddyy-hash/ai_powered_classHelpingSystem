"""实验报告专用提示词模块
针对实验报告场景优化提示词，输出标准化错误列表和批注信息
"""

from typing import Dict, Any, List, Optional
import json
import re


# ============================================================
# 面向批注的JSON输出格式
# ============================================================

ANNOTATION_JSON_FORMAT = """
请以JSON格式返回批改结果：

{
    "score": 总分,
    "full_score": 满分,
    "correct": true/false,
    "reason": "主要优点（50字以内）",
    "suggestion": "改进建议（80字以内）",
    "errors": [
        {
            "error_location": "错误位置，如：第三部分第2步、条件格式设置",
            "error_type": "错误类型，如：操作遗漏、步骤错误、格式不规范、表述不清",
            "error_detail": "具体错误描述",
            "correct_answer": "正确答案或正确做法",
            "explanation": "解析说明",
            "severity": "low/medium/high",
            "score_deduction": 扣分分值
        }
    ],
    "item_scores": [
        {"item": "评分项名称", "score": 得分, "max_score": 满分, "comment": "评价"}
    ]
}
"""


# ============================================================
# 实验报告批改提示词
# ============================================================

EXPERIMENT_REPORT_GRADING_PROMPT = """你是一个专业的实验报告批改助手。请严格按照以下要求批改学生提交的实验报告。

## 批改要求

1. **逐项检查**：对照实验要求，检查每个实验步骤是否完成、是否正确
2. **错误识别**：识别操作遗漏、步骤错误、格式不规范、表述不清等问题
3. **精准定位**：明确指出错误的具体位置（如：第几部分、第几步）
4. **详细批注**：为每个错误提供正确答案和解析
5. **公平评分**：严格按照评分标准打分，扣分要有依据

## 评分维度（满分100分）

1. 实验原理描述完整性 (15分) - 是否包含实验目的、原理说明
2. 操作步骤准确性 (35分) - 步骤是否完整、描述是否准确
3. 数据记录规范性 (15分) - 数据记录是否完整、规范
4. 分析结论深度 (25分) - 分析是否有深度、结论是否合理
5. 思考题回答质量 (10分) - 思考题回答是否准确、完整

## 错误类型定义

- **操作遗漏**: 漏做某个实验步骤
- **步骤错误**: 操作步骤不正确或不完整
- **格式不规范**: 格式不符合要求（如公式格式、单元格格式）
- **表述不清**: 描述模糊或不准确
- **缺少分析**: 缺少数据分析或分析不深入
- **逻辑错误**: 前后逻辑矛盾或推理错误
- **引用错误**: 引用内容错误或来源不明

## 学生实验报告内容

{report_content}

## 实验要求

{experiment_requirements}

## 输出要求

{json_format}

请开始批改："""


def build_experiment_report_prompt(
    report_content: str,
    experiment_requirements: str = "",
    course: str = "计算机基础"
) -> str:
    """构建实验报告批改提示词

    Args:
        report_content: 学生报告内容
        experiment_requirements: 实验要求（可选）
        course: 课程名称

    Returns:
        完整的提示词
    """
    # 默认实验要求
    if not experiment_requirements:
        experiment_requirements = _get_default_requirements(course)

    return EXPERIMENT_REPORT_GRADING_PROMPT.format(
        report_content=report_content,
        experiment_requirements=experiment_requirements,
        json_format=ANNOTATION_JSON_FORMAT
    )


def _get_default_requirements(course: str) -> str:
    """获取默认实验要求"""
    return """Excel实验报告要求：
1. 条件格式设置 - 正确设置单元格条件格式
2. 单元格数据录入 - 正确录入分数数据
3. 数组公式计算 - 使用正确公式计算总分和平均分
4. RANK函数排名 - 正确使用RANK函数进行排名
5. 逻辑函数判断 - 使用AND函数判断优等生
6. 统计函数 - 使用COUNTIF/COUNTIFS统计分数段
7. 高级筛选 - 正确设置筛选条件
8. 数据透视表 - 正确创建和配置数据透视表"""


# ============================================================
# 错误类型识别器
# ============================================================

class ErrorTypeClassifier:
    """错误类型分类器"""

    ERROR_TYPE_PATTERNS = {
        "操作遗漏": [
            r"缺少", r"未完成", r"未做", r"遗漏", r"没有",
            r"缺失", r"未填写", r"未进行", r"未输入"
        ],
        "步骤错误": [
            r"步骤不对", r"顺序错误", r"操作错误", r"方法错误",
            r"应该先", r"顺序颠倒", r"错误的操作"
        ],
        "格式不规范": [
            r"格式", r"样式", r"单元格格式", r"字体", r"对齐",
            r"分数格式", r"日期格式", r"公式格式"
        ],
        "表述不清": [
            r"表述不清", r"描述不清楚", r"模糊", r"不明确",
            r"不清楚", r"无法理解", r"表达不准确"
        ],
        "缺少分析": [
            r"缺少分析", r"没有分析", r"分析不深入", r"分析不足",
            r"结论不完整", r"缺少结论", r"没有结论"
        ],
        "逻辑错误": [
            r"逻辑错误", r"矛盾", r"不合理", r"不正确",
            r"推理错误", r"计算错误", r"公式错误"
        ],
        "引用错误": [
            r"引用错误", r"引用来源", r"参考文献", r"引用内容",
            r"数据来源", r"参考依据"
        ]
    }

    SEVERITY_KEYWORDS = {
        "high": ["严重", "完全错误", "重大遗漏", "关键步骤", "必须的"],
        "medium": ["部分错误", "不完整", "需要改进", "次要问题"],
        "low": ["小问题", "轻微", "可优化", "建议改进"]
    }

    @classmethod
    def classify(cls, error_text: str) -> Dict[str, Any]:
        """分类错误类型

        Args:
            error_text: 错误描述文本

        Returns:
            错误类型和置信度
        """
        error_lower = error_text.lower()

        # 匹配错误类型
        matched_types = []
        for error_type, patterns in cls.ERROR_TYPE_PATTERNS.items():
            for pattern in patterns:
                if pattern.lower() in error_lower:
                    matched_types.append(error_type)
                    break

        error_type = matched_types[0] if matched_types else "未分类"

        # 判断严重程度
        severity = "medium"
        for sev, keywords in cls.SEVERITY_KEYWORDS.items():
            for kw in keywords:
                if kw in error_lower:
                    severity = sev
                    break

        return {
            "error_type": error_type,
            "severity": severity,
            "confidence": 0.9 if matched_types else 0.5
        }

    @classmethod
    def estimate_deduction(cls, error_type: str, severity: str) -> float:
        """估算扣分

        Args:
            error_type: 错误类型
            severity: 严重程度

        Returns:
            扣分分值
        """
        base_deduction = {
            "操作遗漏": 5,
            "步骤错误": 4,
            "格式不规范": 2,
            "表述不清": 2,
            "缺少分析": 3,
            "逻辑错误": 5,
            "引用错误": 3,
            "未分类": 2
        }

        severity_multiplier = {
            "high": 1.5,
            "medium": 1.0,
            "low": 0.5
        }

        base = base_deduction.get(error_type, 2)
        return base * severity_multiplier.get(severity, 1.0)


# ============================================================
# 步骤级错误定位器
# ============================================================

class StepLocator:
    """步骤级错误定位器"""

    STEP_PATTERNS = [
        r'第[一二三四五六七八九十\d]+[步部]',
        r'①|②|③|④|⑤|⑥|⑦|⑧|⑨|⑩',
        r'\d+\.',
        r'\(\d+\)',
        r'步骤\s*\d+',
        r'step\s*\d+',
    ]

    SECTION_PATTERNS = [
        r'^[一二三四五六七八九十]+、',
        r'^第[一二三四五六七八九十]+部分',
        r'^[一二三四五六七八九十]+、',
    ]

    @classmethod
    def extract_steps(cls, text: str) -> List[Dict[str, Any]]:
        """提取文本中的步骤

        Args:
            text: 文本内容

        Returns:
            步骤列表
        """
        steps = []
        lines = text.split('\n')

        for line in lines:
            # 检查是否是步骤
            for pattern in cls.SECTION_PATTERNS:
                match = re.match(pattern, line.strip())
                if match:
                    steps.append({
                        "type": "section",
                        "label": match.group(),
                        "content": line.strip()
                    })
                    break

            for pattern in cls.STEP_PATTERNS:
                if re.search(pattern, line):
                    steps.append({
                        "type": "step",
                        "content": line.strip()
                    })
                    break

        return steps

    @classmethod
    def locate_error(cls, error_description: str, standard_steps: List[str], student_steps: List[str]) -> Optional[str]:
        """定位错误步骤

        Args:
            error_description: 错误描述
            standard_steps: 标准步骤列表
            student_steps: 学生步骤列表

        Returns:
            错误位置描述
        """
        error_lower = error_description.lower()

        # 尝试从错误描述中提取步骤号
        step_match = re.search(r'第[一二三四五六七八九十\d]+[步部]?', error_description)
        if step_match:
            return step_match.group()

        # 检查缺少的步骤
        for std_step in standard_steps:
            found = False
            for stu_step in student_steps:
                # 简单匹配：检查关键内容
                std_keywords = set(re.findall(r'[\u4e00-\u9fa5]{2,}', std_step))
                stu_keywords = set(re.findall(r'[\u4e00-\u9fa5]{2,}', stu_step))

                if std_keywords & stu_keywords:  # 有重叠
                    found = True
                    break

            if not found:
                # 提取该步骤的关键内容
                return f"缺少步骤: {std_step[:30]}..."

        return "位置未知"


# ============================================================
# 分数评估
# ============================================================

class ScoreEvaluator:
    """分数评估器"""

    SCORING_CRITERIA = {
        "实验报告": {
            "实验原理描述完整性": 15,
            "操作步骤准确性": 35,
            "数据记录规范性": 15,
            "分析结论深度": 25,
            "思考题回答质量": 10,
        }
    }

    @classmethod
    def calculate_total_score(cls, item_scores: List[Dict[str, Any]]) -> float:
        """计算总分

        Args:
            item_scores: 分项评分列表

        Returns:
            总分
        """
        return sum(item.get("score", 0) for item in item_scores)

    @classmethod
    def calculate_score_rate(cls, total_score: float, full_score: float = 100) -> str:
        """计算得分率

        Args:
            total_score: 总分
            full_score: 满分

        Returns:
            得分率字符串
        """
        if full_score <= 0:
            return "0%"

        rate = total_score / full_score
        return f"{rate * 100:.1f}%"

    @classmethod
    def get_grade_level(cls, score_rate: float) -> str:
        """获取等级

        Args:
            score_rate: 得分率 (0-1)

        Returns:
            等级
        """
        if score_rate >= 0.9:
            return "A+"
        elif score_rate >= 0.8:
            return "A"
        elif score_rate >= 0.7:
            return "B+"
        elif score_rate >= 0.6:
            return "B"
        elif score_rate >= 0.5:
            return "C"
        else:
            return "D"


def parse_grading_result(response_text: str) -> Dict[str, Any]:
    """解析批改结果文本

    Args:
        response_text: AI返回的文本

    Returns:
        解析后的字典
    """
    # 尝试提取JSON
    try:
        json_start = response_text.find('{')
        json_end = response_text.rfind('}') + 1

        if json_start >= 0 and json_end > json_start:
            json_str = response_text[json_start:json_end]
            return json.loads(json_str)
    except json.JSONDecodeError:
        pass

    # 如果没有JSON，返回原始文本
    return {
        "raw_response": response_text,
        "score": 0,
        "errors": []
    }
