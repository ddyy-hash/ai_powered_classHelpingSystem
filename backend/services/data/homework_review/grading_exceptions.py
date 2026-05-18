"""异常处理和置信度增强模块
提供统一的异常处理、置信度评估、重试机制
"""

import asyncio
import time
from typing import Dict, Any, Optional, Callable, TypeVar, List
from dataclasses import dataclass, field
from enum import Enum
import random

T = TypeVar('T')


class ConfidenceLevel(Enum):
    """置信度级别"""
    VERY_HIGH = "very_high"  # > 0.9
    HIGH = "high"  # 0.7-0.9
    MEDIUM = "medium"  # 0.5-0.7
    LOW = "low"  # 0.3-0.5
    VERY_LOW = "very_low"  # < 0.3


class GradingError(Exception):
    """批改基础异常"""
    def __init__(self, message: str, confidence: float = 0.0, recoverable: bool = True):
        super().__init__(message)
        self.confidence = confidence
        self.recoverable = recoverable


class APIError(GradingError):
    """API调用异常"""
    pass


class ParseError(GradingError):
    """结果解析异常"""
    pass


class ValidationError(GradingError):
    """验证异常"""
    pass


@dataclass
class RetryConfig:
    """重试配置"""
    max_attempts: int = 3
    base_delay: float = 1.0
    max_delay: float = 10.0
    exponential_base: float = 2.0
    jitter: bool = True
    retry_on: tuple = (APIError, ConnectionError, TimeoutError)


@dataclass
class ConfidenceAssessment:
    """置信度评估结果"""
    level: ConfidenceLevel
    score: float
    factors: Dict[str, float] = field(default_factory=dict)
    recommendation: str = ""
    details: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "level": self.level.value,
            "score": self.score,
            "factors": self.factors,
            "recommendation": self.recommendation,
            "details": self.details,
        }


class ConfidenceEvaluator:
    """置信度评估器"""

    def __init__(
        self,
        high_threshold: float = 0.7,
        low_threshold: float = 0.4,
    ):
        self.high_threshold = high_threshold
        self.low_threshold = low_threshold

        # 置信度因子权重
        self.factor_weights = {
            "rag_confidence": 0.2,
            "prefilter_confidence": 0.15,
            "answer_completeness": 0.2,
            "score_consistency": 0.15,
            "model_response_quality": 0.2,
            "postfilter_validity": 0.1,
        }

    def evaluate(
        self,
        grading_result: Dict[str, Any],
        question_region: Dict[str, Any],
    ) -> ConfidenceAssessment:
        """评估批改结果的置信度"""
        factors = {}
        details = []

        # 1. RAG置信度
        rag_conf = grading_result.get("rag_confidence", 
                      grading_result.get("prefilter_confidence", 0.5))
        factors["rag_confidence"] = rag_conf

        # 2. 答案完整性
        completeness = self._evaluate_completeness(grading_result, question_region)
        factors["answer_completeness"] = completeness

        # 3. 分数一致性
        consistency = self._evaluate_consistency(grading_result)
        factors["score_consistency"] = consistency

        # 4. 模型响应质量
        response_quality = self._evaluate_response_quality(grading_result)
        factors["model_response_quality"] = response_quality

        # 5. 后置过滤有效性
        postfilter_valid = grading_result.get("postfilter_valid", True)
        factors["postfilter_validity"] = 1.0 if postfilter_valid else 0.3

        # 计算加权置信度
        overall_score = sum(
            factors.get(k, 0.5) * self.factor_weights.get(k, 0)
            for k in self.factor_weights
        )

        # 调整置信度
        if not postfilter_valid:
            overall_score *= 0.7

        # 添加详细说明
        if rag_conf < 0.3:
            details.append("RAG检索置信度较低，可能缺少参考答案")
        if completeness < 0.5:
            details.append("答案不完整，可能漏答部分题目")
        if consistency < 0.5:
            details.append("分数逻辑不一致，需要检查")
        if response_quality < 0.5:
            details.append("模型响应质量较低")

        # 确定置信度级别
        if overall_score >= self.high_threshold:
            level = ConfidenceLevel.VERY_HIGH
            recommendation = "结果可靠，可直接使用"
        elif overall_score >= 0.5:
            level = ConfidenceLevel.HIGH
            recommendation = "结果较可靠，建议复核"
        elif overall_score >= self.low_threshold:
            level = ConfidenceLevel.MEDIUM
            recommendation = "结果可信度一般，建议人工复核"
        else:
            level = ConfidenceLevel.LOW
            recommendation = "结果可信度低，强烈建议人工复核"

        return ConfidenceAssessment(
            level=level,
            score=overall_score,
            factors=factors,
            recommendation=recommendation,
            details=details,
        )

    def _evaluate_completeness(
        self,
        result: Dict[str, Any],
        question_region: Dict[str, Any],
    ) -> float:
        """评估答案完整性"""
        has_score = "score" in result or "graded_score" in result
        has_evaluation = "evaluation" in result or "comment" in result
        has_correctness = "is_correct" in result or "correctness" in result

        score = 0.0
        if has_score:
            score += 0.4
        if has_evaluation:
            score += 0.3
        if has_correctness:
            score += 0.3

        # 检查空答案
        answer_text = result.get("answer_text", result.get("student_answer", ""))
        if not answer_text or answer_text.strip() == "":
            score *= 0.5

        return score

    def _evaluate_consistency(self, result: Dict[str, Any]) -> float:
        """评估分数一致性"""
        score = result.get("score", result.get("graded_score", 0))
        full_score = result.get("full_score", 0)

        if full_score <= 0:
            return 0.5

        rate = score / full_score

        # 检查分数是否在合理范围
        if rate > 1.0 or rate < 0.0:
            return 0.0

        # 检查分数是否与正确性一致
        is_correct = result.get("is_correct", None)
        if is_correct is not None:
            if is_correct and rate < 0.5:
                return 0.3  # 标记正确但分数低
            if not is_correct and rate > 0.8:
                return 0.3  # 标记错误但分数高

        return 1.0

    def _evaluate_response_quality(self, result: Dict[str, Any]) -> float:
        """评估模型响应质量"""
        score = 0.5

        # 检查是否有评价内容
        evaluation = result.get("evaluation", result.get("comment", ""))
        if evaluation and len(evaluation) > 10:
            score += 0.2

        # 检查是否有详细的批改理由
        reason = result.get("reason", result.get("grading_reason", ""))
        if reason and len(reason) > 20:
            score += 0.15

        # 检查响应是否包含必要字段
        required_fields = ["score", "evaluation"]
        has_all = all(result.get(f) for f in required_fields)
        if has_all:
            score += 0.15

        return min(score, 1.0)


class RetryHandler:
    """重试处理器"""

    def __init__(self, config: RetryConfig = None):
        self.config = config or RetryConfig()

    async def execute_with_retry(
        self,
        func: Callable[..., T],
        *args,
        **kwargs
    ) -> T:
        """执行带重试的异步函数"""
        last_exception = None

        for attempt in range(self.config.max_attempts):
            try:
                if asyncio.iscoroutinefunction(func):
                    return await func(*args, **kwargs)
                else:
                    return func(*args, **kwargs)

            except self.config.retry_on as e:
                last_exception = e

                if attempt < self.config.max_attempts - 1:
                    delay = self._calculate_delay(attempt)
                    await asyncio.sleep(delay)
                else:
                    raise APIError(
                        f"重试{self.config.max_attempts}次后仍失败: {str(e)}",
                        confidence=0.0,
                        recoverable=False
                    )

        raise last_exception

    def _calculate_delay(self, attempt: int) -> float:
        """计算重试延迟"""
        delay = self.config.base_delay * (self.config.exponential_base ** attempt)
        delay = min(delay, self.config.max_delay)

        if self.config.jitter:
            delay *= (0.5 + random.random())

        return delay


class ExceptionHandler:
    """统一异常处理器"""

    def __init__(self, logger=None):
        self.logger = logger

    def handle(
        self,
        error: Exception,
        context: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """处理异常并返回标准化错误响应"""
        context = context or {}

        error_type = type(error).__name__
        message = str(error)

        # 记录日志
        if self.logger:
            self.logger.log_error(
                question_id=context.get("question_id", "unknown"),
                error=error,
                context=context,
            )

        # 根据异常类型构建响应
        if isinstance(error, GradingError):
            return {
                "success": False,
                "error_type": error_type,
                "message": message,
                "confidence": error.confidence,
                "recoverable": error.recoverable,
                "context": context,
            }
        else:
            return {
                "success": False,
                "error_type": error_type,
                "message": message,
                "confidence": 0.0,
                "recoverable": False,
                "context": context,
            }

    def wrap_async(self, func: Callable):
        """包装异步函数添加异常处理"""
        async def wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                return self.handle(e, {"function": func.__name__})

        return wrapper


def enhance_confidence(
    base_confidence: float,
    factors: Dict[str, float],
    weights: Dict[str, float] = None,
) -> float:
    """增强置信度计算

    Args:
        base_confidence: 基础置信度
        factors: 因子及得分
        weights: 因子权重

    Returns:
        增强后的置信度
    """
    if not factors:
        return base_confidence

    weights = weights or {
        "rag": 0.3,
        "prefilter": 0.2,
        "postfilter": 0.2,
        "consistency": 0.3,
    }

    # 计算加权增强因子
    enhancement = sum(
        factors.get(k, 1.0) * weights.get(k, 0)
        for k in weights
    )

    # 综合置信度
    enhanced = 0.5 * base_confidence + 0.5 * enhancement

    return min(max(enhanced, 0.0), 1.0)
