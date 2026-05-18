"""作业批改完整工作流
整合前置过滤、后置过滤、再审机制和分数评价生成
"""

import os
from typing import Dict, Any, List, Optional

from pre_filter import enhance_question_region, filter_rag_reference
from post_filter import filter_grading_result, filter_batch_results
from review_again import review_batch_results, should_review
from score_eval import generate_score_and_evaluation, calculate_total_score


class HomeworkGradingPipeline:
    """作业批改完整流程"""
    
    def __init__(
        self,
        qwen_client,
        enable_prefilter: bool = True,
        enable_postfilter: bool = True,
        enable_rereview: bool = True,
        min_confidence: float = 0.5,
    ):
        """
        Args:
            qwen_client: Qwen客户端
            enable_prefilter: 启用前置过滤
            enable_postfilter: 启用后置过滤
            enable_rereview: 启用再审机制
            min_confidence: 再审置信度阈值
        """
        self.qwen_client = qwen_client
        self.enable_prefilter = enable_prefilter
        self.enable_postfilter = enable_postfilter
        self.enable_rereview = enable_rereview
        self.min_confidence = min_confidence
    
    async def process_single_question(
        self,
        question_region: dict,
        course: str,
        rag_references: List[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """处理单个题目
        
        Args:
            question_region: 题目区域
            course: 学科
            rag_references: RAG检索的参考答案
            
        Returns:
            处理后的批改结果
        """
        # 1. 前置过滤 - 增强题目信息
        if self.enable_prefilter and rag_references:
            enhanced_region = enhance_question_region(question_region, rag_references)
        else:
            enhanced_region = question_region
            enhanced_region["_prefilter_log"] = ["前置过滤未启用"]
            enhanced_region["prefilter_confidence"] = 1.0
        
        # 2. 调用Qwen进行批改
        from qwen_homework_adapter import grade_question_with_qwen
        
        result = await grade_question_with_qwen(
            enhanced_region,
            course,
            self.qwen_client
        )
        
        # 3. 后置过滤 - 验证批改结果
        if self.enable_postfilter:
            filter_result = filter_grading_result(
                result=result,
                question_text=enhanced_region.get("question_text_ocr", ""),
                reference_answer=enhanced_region.get("reference_answer", ""),
                full_score=enhanced_region.get("full_score"),
                prefilter_confidence=enhanced_region.get("prefilter_confidence", 1.0),
            )
            
            result["_postfilter_log"] = filter_result.filter_log
            result["_postfilter_issues"] = filter_result.issues
            result["postfilter_confidence"] = filter_result.confidence
            result["postfilter_valid"] = filter_result.is_valid
            
            if not filter_result.is_valid:
                result = filter_result.corrected_result
        
        # 4. 必要时进行再审
        confidence = result.get("confidence", result.get("grading_confidence", 0.8))
        has_issues = bool(result.get("_postfilter_issues"))
        postfilter_valid = result.get("postfilter_valid", True)
        
        if self.enable_rereview and should_review(confidence, has_issues, postfilter_valid):
            from review_again import review_grading_result
            
            review_result = await review_grading_result(
                result=result,
                question_region=enhanced_region,
                qwen_client=self.qwen_client,
            )
            
            if review_result.needs_review and review_result.revised_result:
                result.update(review_result.revised_result)
            
            result["rereview_confidence"] = review_result.confidence
            result["rereview_report"] = review_result.review_report
        
        return result
    
    async def process_homework(
        self,
        question_regions: List[dict],
        course: str,
        study_level: str = "初中",
        rag_references: List[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """处理整份作业
        
        Args:
            question_regions: 题目区域列表
            course: 学科
            study_level: 学习阶段
            rag_references: RAG检索的参考答案
            
        Returns:
            完整的批改结果和评价
        """
        results = []
        
        # 逐题处理
        for region in question_regions:
            result = await self.process_single_question(region, course, rag_references)
            results.append(result)
        
        # 生成最终分数和评价
        evaluation = await generate_score_and_evaluation(
            results=results,
            course=course,
            study_level=study_level,
            qwen_client=self.qwen_client,
        )
        
        return {
            "questions": results,
            "evaluation": evaluation,
            "total_score": evaluation.get("total_score", 0),
            "full_score": evaluation.get("full_score", 0),
            "score_rate": evaluation.get("score_rate", "0%"),
        }


def create_grading_pipeline(
    use_qwen: bool = None,
    enable_prefilter: bool = True,
    enable_postfilter: bool = True,
    enable_rereview: bool = True,
) -> Optional[HomeworkGradingPipeline]:
    """创建批改流程实例
    
    Args:
        use_qwen: 是否使用Qwen（默认从环境变量读取）
        enable_prefilter: 启用前置过滤
        enable_postfilter: 启用后置过滤
        enable_rereview: 启用再审
        
    Returns:
        HomeworkGradingPipeline实例，如果Qwen未配置则返回None
    """
    if use_qwen is None:
        use_qwen = os.environ.get("USE_QWEN", "false").lower() == "true"
    
    if not use_qwen:
        return None
    
    try:
        from common.integration.qwen_client import QwenClient
        qwen_client = QwenClient()
        
        return HomeworkGradingPipeline(
            qwen_client=qwen_client,
            enable_prefilter=enable_prefilter,
            enable_postfilter=enable_postfilter,
            enable_rereview=enable_rereview,
        )
    except ImportError:
        return None
