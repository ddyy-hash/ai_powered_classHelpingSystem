"""
题目难度评分算法模块

基于五个维度综合评估题目难度：
- C (Concept): 知识点复杂度
- L (Length): 题目长度/信息量
- R (Reasoning): 推理深度
- S (Structure): 题型结构复杂度
- A (Ambiguity): 歧义/开放性

总评分: D = w1*C + w2*L + w3*R + w4*S + w5*A
"""

import re
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass


@dataclass
class DifficultyScore:
    """难度评分结果"""
    total_score: float          # 总难度分 (0-100)
    concept_score: float         # C: 知识点复杂度
    length_score: float          # L: 题目长度
    reasoning_score: float       # R: 推理深度
    structure_score: float       # S: 题型结构
    ambiguity_score: float       # A: 歧义程度

    # 原始分 (0-1)
    concept_raw: float
    length_raw: float
    reasoning_raw: float
    structure_raw: float
    ambiguity_raw: float

    # 难度等级
    level: str                  # easy / medium / hard / expert

    # 详细分析
    details: Dict[str, str]


# 默认权重配置 (可根据课程/学科调整)
DEFAULT_WEIGHTS = {
    "C": 0.25,  # 知识点复杂度 - 最重要
    "L": 0.10,  # 题目长度 - 辅助参考
    "R": 0.30,  # 推理深度 - 次重要
    "S": 0.20,  # 题型结构 - 中等重要
    "A": 0.15,  # 歧义程度 - 辅助参考
}


class DifficultyScorer:
    """
    题目难度评分器

    用法示例:
        scorer = DifficultyScorer()
        score = scorer.evaluate(question_text="...", options=[...], question_type="choice")
        print(f"难度等级: {score.level}, 总分: {score.total_score}")
    """

    def __init__(self, weights: Optional[Dict[str, float]] = None):
        """
        初始化评分器

        Args:
            weights: 各维度权重，默认为 DEFAULT_WEIGHTS
        """
        self.weights = weights or DEFAULT_WEIGHTS.copy()
        # 确保权重和为1
        total = sum(self.weights.values())
        if abs(total - 1.0) > 0.01:
            for k in self.weights:
                self.weights[k] /= total

    # ==================== C: 知识点复杂度 ====================

    def _extract_concept_markers(self, text: str) -> List[str]:
        """提取知识点标记词"""
        markers = []

        # 高级概念词
        high_complexity = [
            "分析", "比较", "评价", "设计", "实现", "综合",
            "推导", "证明", "优化", "重构", "架构", "模式",
            "策略", "机制", "原理", "本质", "核心", "基础",
            "多态", "继承", "封装", "抽象", "聚合", "组合",
            "事务", "并发", "分布式", "一致性", "容错", "负载均衡"
        ]

        # 中级概念词
        mid_complexity = [
            "理解", "应用", "使用", "调用", "创建", "定义",
            "修改", "删除", "查询", "执行", "调用", "传递",
            "返回", "循环", "判断", "赋值", "初始化", "声明",
            "封装", "继承", "重写", "重载", "接口", "抽象类"
        ]

        # 基础概念词
        low_complexity = [
            "是", "属于", "指", "称为", "用于", "包含",
            "特点", "概念", "定义", "组成", "要素", "基本",
            "什么", "哪个", "哪些", "如何", "怎样", "多少"
        ]

        text_lower = text.lower()
        for word in high_complexity:
            if word in text_lower:
                markers.append(f"high:{word}")

        for word in mid_complexity:
            if word in text_lower:
                markers.append(f"mid:{word}")

        for word in low_complexity:
            if word in text_lower:
                markers.append(f"low:{word}")

        return markers

    def _score_concept(self, text: str, options: Optional[List[str]] = None) -> Tuple[float, float, Dict]:
        """
        评估知识点复杂度

        Returns:
            (raw_score, normalized_score, details)
            raw_score: 0-1, normalized_score: 0-100
        """
        markers = self._extract_concept_markers(text)
        if options:
            for opt in options:
                markers.extend(self._extract_concept_markers(opt))

        # 计算复杂度
        high_count = sum(1 for m in markers if m.startswith("high:"))
        mid_count = sum(1 for m in markers if m.startswith("mid:"))
        low_count = sum(1 for m in markers if m.startswith("low:"))

        # 检测知识点融合（同一题中包含多个不同知识点）
        knowledge_keywords = [
            "类", "对象", "方法", "属性", "继承", "接口", "抽象",
            "多态", "封装", "构造", "析构", "重写", "重载",
            "线程", "进程", "同步", "异步", "锁", "事务",
            "数组", "链表", "树", "图", "哈希", "堆", "栈",
            "查询", "插入", "删除", "更新", "索引", "事务"
        ]

        found_knowledge = set()
        for kw in knowledge_keywords:
            if kw in text:
                found_knowledge.add(kw)

        fusion_count = len(found_knowledge)

        # 原始分计算
        raw_score = 0.3 * (high_count / max(1, high_count + mid_count + 1)) \
                   + 0.4 * min(1.0, fusion_count / 4) \
                   + 0.3 * (mid_count / max(1, high_count + mid_count + low_count + 1))

        raw_score = min(1.0, raw_score)

        # 描述
        if fusion_count >= 4:
            detail = f"多知识点融合({fusion_count}个)"
        elif high_count >= 3:
            detail = "高阶概念密集"
        elif mid_count >= 3:
            detail = "中等复杂度"
        else:
            detail = "基础概念"

        return raw_score, raw_score * 100, {"markers": markers[:5], "detail": detail}

    # ==================== L: 题目长度 ====================

    def _score_length(self, text: str, options: Optional[List[str]] = None) -> Tuple[float, float, Dict]:
        """
        评估题目长度/信息量

        Returns:
            (raw_score, normalized_score, details)
        """
        # 计算字符数
        char_count = len(text)
        lines = text.split('\n')
        line_count = len(lines)

        if options:
            for opt in options:
                char_count += len(opt)

        # 检测信息密度
        # 代码片段
        code_blocks = len(re.findall(r'[{}\[\]();]', text))
        # 数字/数据
        numbers = len(re.findall(r'\d+', text))
        # 专业术语
        terms = len(re.findall(r'[A-Z][a-z]+|[a-z]+\([a-z]+\)', text))

        # 公式/表达式
        formulas = len(re.findall(r'[=+\-*/<>]', text))

        info_density = (code_blocks + numbers + terms * 2 + formulas) / max(1, char_count / 10)

        # 原始分：长度和信息量的综合
        # 适中长度难度适中，过短过长的都降低难度
        length_ratio = char_count / 200  # 200字符为基准
        length_score = min(1.0, length_ratio) * 0.7 + min(1.0, info_density / 10) * 0.3

        # 过长的题目降低难度（信息过多可能反而简单）
        if char_count > 500:
            length_score *= 0.8

        length_score = min(1.0, length_score)

        # 描述
        if char_count < 50:
            detail = f"简短({char_count}字)"
        elif char_count < 150:
            detail = f"中等({char_count}字)"
        elif char_count < 300:
            detail = f"较长({char_count}字)"
        else:
            detail = f"冗长({char_count}字)"

        return length_score, length_score * 100, {
            "char_count": char_count,
            "line_count": line_count,
            "info_density": round(info_density, 2),
            "detail": detail
        }

    # ==================== R: 推理深度 ====================

    def _score_reasoning(self, text: str, options: Optional[List[str]] = None) -> Tuple[float, float, Dict]:
        """
        评估推理深度

        Returns:
            (raw_score, normalized_score, details)
        """
        text_lower = text.lower()

        # 推理步骤标记
        reasoning_markers = {
            # 单步推理
            0.2: ["如果", "假设", "已知", "给定", "前提", "条件"],
            # 两步推理
            0.4: ["因此", "所以", "从而", "可得", "推出", "得出",
                  "首先", "然后", "接着", "最后", "第一步", "第二步"],
            # 多步推理
            0.6: ["综合", "综上", "综上所述", "由以上", "根据以上",
                  "分析可知", "推理可得", "证明", "推导"],
            # 复杂推理
            0.8: ["分类讨论", "反证法", "归纳", "递归", "迭代",
                  "回溯", "最优解", "最坏情况", "时间复杂度", "空间复杂度"]
        }

        # 因果关系检测
        cause_effect = len(re.findall(r'(因为|由于|所以|因此|导致|造成)', text_lower))

        # 条件嵌套检测
        condition_nesting = len(re.findall(r'如果.*且|如果.*并且|当.*且|且.*则', text_lower))

        # 否定检测
        negations = len(re.findall(r'(不是|不属于|不能|不会|不可以|错误|不正确|除了|非)', text_lower))

        # 代码逻辑复杂度
        logic_ops = len(re.findall(r'(\band\b|\bor\b|\bnot\b|&&|\|\||!)', text_lower))

        # 计算原始分
        max_depth = 0.2
        found_depths = []

        for threshold, markers in reasoning_markers.items():
            for marker in markers:
                if marker in text_lower:
                    if threshold > max_depth:
                        max_depth = threshold
                    found_depths.append(marker)

        # 嵌套条件增加难度
        depth_bonus = min(0.2, condition_nesting * 0.1)
        max_depth += depth_bonus

        # 否定和逻辑运算增加难度
        if negations >= 2:
            max_depth += 0.1
        if logic_ops >= 2:
            max_depth += 0.1

        raw_score = min(1.0, max_depth + cause_effect * 0.05)

        # 描述
        if max_depth >= 0.8:
            detail = "复杂推理/证明"
        elif max_depth >= 0.6:
            detail = "多步推理"
        elif max_depth >= 0.4:
            detail = "两步推理"
        else:
            detail = "单步/直接判断"

        return raw_score, raw_score * 100, {
            "depth_level": max_depth,
            "cause_effect": cause_effect,
            "negations": negations,
            "logic_ops": logic_ops,
            "detail": detail
        }

    # ==================== S: 题型结构 ====================

    def _score_structure(self, text: str, options: Optional[List[str]], question_type: str) -> Tuple[float, float, Dict]:
        """
        评估题型结构复杂度

        Returns:
            (raw_score, normalized_score, details)
        """
        # 题型基础分
        type_scores = {
            "choice": 0.2,      # 选择题 - 相对简单
            "blank": 0.3,       # 填空题 - 中等
            "judge": 0.2,       # 判断题 - 简单
            "short_answer": 0.5, # 简答题 - 较难
            "coding": 0.7,      # 编程题 - 难
            "comprehensive": 0.8, # 综合题 - 最难
            "analysis": 0.6,    # 分析题 - 较难
        }

        base_score = type_scores.get(question_type.lower(), 0.4)

        # 结构复杂度检测
        complexity_factors = []

        # 检测子问题数量
        sub_questions = len(re.findall(r'(1\.|2\.|3\.|一、|二、|三、|①|②|③)', text))
        if sub_questions > 1:
            complexity_factors.append(("子问题", sub_questions))
            base_score += min(0.2, sub_questions * 0.05)

        # 检测条件数量
        conditions = len(re.findall(r'(如果|当|若|假设|前提|条件)', text.lower()))
        if conditions >= 2:
            complexity_factors.append(("多条件", conditions))
            base_score += min(0.15, conditions * 0.03)

        # 检测选项数量（选择题）
        if options and question_type.lower() == "choice":
            opt_count = len(options)
            if opt_count > 4:
                base_score += 0.1
            elif opt_count < 4:
                base_score -= 0.05
            complexity_factors.append(("选项数", opt_count))

        # 选项相似度（选择题干扰项质量）
        if options and len(options) >= 2:
            # 检测选项间的关系词（相似结构暗示高相似度）
            similarity_markers = ["都", "相同", "一致", "等价"]
            similarity_count = sum(1 for m in similarity_markers if m in text.lower())
            if similarity_count >= 2:
                base_score += 0.1
                complexity_factors.append(("高相似度", similarity_count))

        raw_score = min(1.0, base_score)

        # 描述
        type_names = {
            "choice": "选择题", "blank": "填空题", "judge": "判断题",
            "short_answer": "简答题", "coding": "编程题",
            "comprehensive": "综合题", "analysis": "分析题"
        }
        detail = type_names.get(question_type.lower(), question_type)
        if complexity_factors:
            detail += " " + ", ".join([f"{k}({v})" for k, v in complexity_factors])

        return raw_score, raw_score * 100, {
            "question_type": question_type,
            "complexity_factors": complexity_factors,
            "detail": detail
        }

    # ==================== A: 歧义/开放性 ====================

    def _score_ambiguity(self, text: str, options: Optional[List[str]] = None) -> Tuple[float, float, Dict]:
        """
        评估歧义/开放性

        Returns:
            (raw_score, normalized_score, details)
        """
        text_lower = text.lower()

        # 开放性标记
        open_markers = {
            # 主观题标记
            0.7: ["讨论", "评价", "分析", "阐述", "说明理由",
                  "你怎么看", "你的看法", "观点", "见解"],
            # 多解标记
            0.5: ["可能", "可以", "也许", "或者", "任选", "均可",
                  "多种", "若干", "不同方法", "其他方案"],
            # 模糊标记
            0.3: ["适当", "合理", "合适", "恰当", "正确的方法",
                  "最优", "最佳", "合理的方式"]
        }

        # 歧义检测
        ambiguity_indicators = []

        # 缺少明确条件
        if not re.search(r'(必须|应当|应该|需要|要求|规定)', text):
            ambiguity_indicators.append("缺明确条件")

        # 表述模糊
        vague_words = ["某些", "部分", "个别", "有时", "偶尔"]
        vague_count = sum(1 for w in vague_words if w in text_lower)
        if vague_count >= 2:
            ambiguity_indicators.append(f"表述模糊({vague_count})")

        # 计算原始分
        max_openness = 0.0
        found_markers = []

        for threshold, markers in open_markers.items():
            for marker in markers:
                if marker in text_lower:
                    if threshold > max_openness:
                        max_openness = threshold
                    found_markers.append(marker)

        # 歧义指标增加难度
        if ambiguity_indicators:
            max_openness += 0.1

        raw_score = min(1.0, max_openness)

        # 描述
        if raw_score >= 0.7:
            detail = "高度开放/主观"
        elif raw_score >= 0.5:
            detail = "多解/可选"
        elif raw_score >= 0.3:
            detail = "轻微模糊"
        else:
            detail = "明确无歧义"

        return raw_score, raw_score * 100, {
            "openness_markers": found_markers[:3],
            "ambiguity_indicators": ambiguity_indicators,
            "detail": detail
        }

    # ==================== 主评估函数 ====================

    def evaluate(
        self,
        question_text: str,
        options: Optional[List[str]] = None,
        question_type: str = "choice",
        course_type: Optional[str] = None
    ) -> DifficultyScore:
        """
        综合评估题目难度

        Args:
            question_text: 题干文本
            options: 选项列表（选择题需要）
            question_type: 题目类型
            course_type: 课程类型（用于调整权重）

        Returns:
            DifficultyScore 对象
        """
        # 各维度评分
        c_raw, c_score, c_details = self._score_concept(question_text, options)
        l_raw, l_score, l_details = self._score_length(question_text, options)
        r_raw, r_score, r_details = self._score_reasoning(question_text, options)
        s_raw, s_score, s_details = self._score_structure(question_text, options, question_type)
        a_raw, a_score, a_details = self._score_ambiguity(question_text, options)

        # 加权总分
        total_raw = (
            self.weights["C"] * c_raw +
            self.weights["L"] * l_raw +
            self.weights["R"] * r_raw +
            self.weights["S"] * s_raw +
            self.weights["A"] * a_raw
        )

        total_score = total_raw * 100

        # 难度等级
        if total_score < 30:
            level = "easy"
        elif total_score < 55:
            level = "medium"
        elif total_score < 75:
            level = "hard"
        else:
            level = "expert"

        # 构建详细信息
        details = {
            "C_concept": c_details,
            "L_length": l_details,
            "R_reasoning": r_details,
            "S_structure": s_details,
            "A_ambiguity": a_details,
            "weights_used": self.weights.copy()
        }

        return DifficultyScore(
            total_score=round(total_score, 1),
            concept_score=round(c_score, 1),
            length_score=round(l_score, 1),
            reasoning_score=round(r_score, 1),
            structure_score=round(s_score, 1),
            ambiguity_score=round(a_score, 1),
            concept_raw=round(c_raw, 3),
            length_raw=round(l_raw, 3),
            reasoning_raw=round(r_raw, 3),
            structure_raw=round(s_raw, 3),
            ambiguity_raw=round(a_raw, 3),
            level=level,
            details=details
        )

    def get_level_description(self, level: str) -> str:
        """获取难度等级描述"""
        descriptions = {
            "easy": "基础题 - 考察单一知识点，直接判断/记忆",
            "medium": "中等题 - 需要理解概念，进行简单应用",
            "hard": "困难题 - 需要多步推理，综合分析",
            "expert": "专家题 - 复杂推理，设计实现，综合应用"
        }
        return descriptions.get(level, level)

    def adjust_weights(self, dimension: str, weight: float) -> None:
        """调整某个维度的权重"""
        if dimension in self.weights:
            self.weights[dimension] = weight
            # 重新归一化
            total = sum(self.weights.values())
            if abs(total - 1.0) > 0.01:
                for k in self.weights:
                    self.weights[k] /= total

    def to_prompt_context(self, score: DifficultyScore) -> str:
        """生成用于LLM的提示词上下文"""
        return f"""题目难度分析结果：
- 难度等级: {score.level} ({self.get_level_description(score.level)})
- 总难度分: {score.total_score}/100
- 各维度得分:
  * C(知识点复杂度): {score.concept_score} - {score.details['C_concept']['detail']}
  * L(题目长度): {score.length_score} - {score.details['L_length']['detail']}
  * R(推理深度): {score.reasoning_score} - {score.details['R_reasoning']['detail']}
  * S(题型结构): {score.structure_score} - {score.details['S_structure']['detail']}
  * A(歧义程度): {score.ambiguity_score} - {score.details['A_ambiguity']['detail']}
"""


# 全局单例
_default_scorer: Optional[DifficultyScorer] = None


def get_difficulty_scorer(weights: Optional[Dict[str, float]] = None) -> DifficultyScorer:
    """获取难度评分器实例"""
    global _default_scorer
    if _default_scorer is None or weights is not None:
        _default_scorer = DifficultyScorer(weights)
    return _default_scorer


def evaluate_difficulty(
    question_text: str,
    options: Optional[List[str]] = None,
    question_type: str = "choice",
    weights: Optional[Dict[str, float]] = None
) -> Dict:
    """
    便捷函数：评估题目难度

    Args:
        question_text: 题干
        options: 选项
        question_type: 题目类型
        weights: 权重配置

    Returns:
        包含难度信息的字典
    """
    scorer = get_difficulty_scorer(weights)
    score = scorer.evaluate(question_text, options, question_type)

    return {
        "level": score.level,
        "total_score": score.total_score,
        "dimensions": {
            "C_concept": {"score": score.concept_score, "raw": score.concept_raw},
            "L_length": {"score": score.length_score, "raw": score.length_raw},
            "R_reasoning": {"score": score.reasoning_score, "raw": score.reasoning_raw},
            "S_structure": {"score": score.structure_score, "raw": score.structure_raw},
            "A_ambiguity": {"score": score.ambiguity_score, "raw": score.ambiguity_raw},
        },
        "level_description": scorer.get_level_description(score.level),
        "details": score.details
    }


# 课程特定权重预设
COURSE_WEIGHT_PRESETS = {
    "计算机科学与技术专业导论": {
        # 大一新生入门课程，偏重基础概念
        "C": 0.30,  # 概念最重要
        "L": 0.15,  # 适当阅读量
        "R": 0.20,  # 推理适中
        "S": 0.20,  # 题型结构
        "A": 0.15,  # 歧义度
    },
    "面向对象程序设计（Java）": {
        # 编程语言课程，偏重实际推理和应用
        "C": 0.20,  # 概念
        "L": 0.10,  # 代码长度
        "R": 0.35,  # 推理最重要
        "S": 0.20,  # 题型结构
        "A": 0.15,  # 歧义度
    },
    "intro-cs": {
        # 计算机导论（英文别名）
        "C": 0.30,
        "L": 0.15,
        "R": 0.20,
        "S": 0.20,
        "A": 0.15,
    },
    "OOP-Java": {
        # Java面向对象（英文别名）
        "C": 0.20,
        "L": 0.10,
        "R": 0.35,
        "S": 0.20,
        "A": 0.15,
    },
}


# 课程难度特征配置
COURSE_DIFFICULTY_CONFIG = {
    "计算机科学与技术专业导论": {
        "easy": {
            "description": "基础概念识别，直接回忆相关知识点",
            "C_range": (0.0, 0.4),
            "R_range": (0.0, 0.3),
            "keywords": ["计算机", "基础", "概念", "定义", "是什么", "属于"]
        },
        "medium": {
            "description": "理解概念并进行简单应用",
            "C_range": (0.3, 0.6),
            "R_range": (0.2, 0.5),
            "keywords": ["理解", "应用", "使用", "区别", "比较", "如何"]
        },
        "hard": {
            "description": "综合分析、设计方案或解决实际问题",
            "C_range": (0.5, 0.8),
            "R_range": (0.4, 0.7),
            "keywords": ["分析", "设计", "实现", "综合", "评价", "为什么"]
        }
    },
    "面向对象程序设计（Java）": {
        "easy": {
            "description": "语法基础、单一概念识别",
            "C_range": (0.0, 0.35),
            "R_range": (0.0, 0.25),
            "keywords": ["定义", "语法", "格式", "关键字", "作用"]
        },
        "medium": {
            "description": "概念理解、方法调用、简单编程",
            "C_range": (0.3, 0.55),
            "R_range": (0.2, 0.45),
            "keywords": ["调用", "创建", "使用", "继承", "重写", "实现"]
        },
        "hard": {
            "description": "多态应用、设计模式、复杂系统设计",
            "C_range": (0.5, 0.85),
            "R_range": (0.4, 0.75),
            "keywords": ["多态", "抽象", "接口", "设计", "架构", "优化", "重构"]
        }
    }
}
