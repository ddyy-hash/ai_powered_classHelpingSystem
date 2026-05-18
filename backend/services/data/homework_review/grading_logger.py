"""作业批改日志模块
提供结构化日志记录，支持日志级别、输出控制、文件输出
"""

import os
import sys
import logging
import json
from datetime import datetime
from typing import Any, Dict, Optional
from pathlib import Path


class GradingLogger:
    """作业批改日志记录器"""

    def __init__(
        self,
        name: str = "homework_grading",
        log_dir: str = "/srv/ai-edu/backend/logs",
        level: int = logging.INFO,
        console: bool = True,
        file_enabled: bool = True,
        max_file_size: int = 10 * 1024 * 1024,  # 10MB
        backup_count: int = 5,
    ):
        """
        Args:
            name: 日志记录器名称
            log_dir: 日志文件目录
            level: 日志级别
            console: 是否输出到控制台
            file_enabled: 是否输出到文件
            max_file_size: 单个日志文件最大大小
            backup_count: 保留的备份文件数量
        """
        self.name = name
        self.log_dir = log_dir
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)
        self.logger.handlers = []  # 清除已有处理器

        # 设置格式
        self.formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        # 简略格式（用于文件）
        self.simple_formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        # 控制台输出
        if console:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(level)
            console_handler.setFormatter(self.formatter)
            self.logger.addHandler(console_handler)

        # 文件输出
        if file_enabled:
            try:
                os.makedirs(log_dir, exist_ok=True)
                log_file = os.path.join(log_dir, f"{name}.log")

                from logging.handlers import RotatingFileHandler
                file_handler = RotatingFileHandler(
                    log_file,
                    maxBytes=max_file_size,
                    backupCount=backup_count,
                    encoding='utf-8'
                )
                file_handler.setLevel(level)
                file_handler.setFormatter(self.simple_formatter)
                self.logger.addHandler(file_handler)

                # 同时记录详细日志
                detail_file = os.path.join(log_dir, f"{name}_detail.log")
                detail_handler = RotatingFileHandler(
                    detail_file,
                    maxBytes=max_file_size * 2,
                    backupCount=backup_count,
                    encoding='utf-8'
                )
                detail_handler.setLevel(logging.DEBUG)
                detail_handler.setFormatter(self.formatter)
                self.logger.addHandler(detail_handler)

            except Exception as e:
                self.logger.warning(f"日志文件初始化失败: {e}")

        # 统计信息
        self.stats = {
            "total": 0,
            "success": 0,
            "failed": 0,
            "rereview": 0,
            "prefilter_rejected": 0,
            "postfilter_rejected": 0,
        }

    def debug(self, msg: str, **kwargs):
        """调试日志"""
        self._log(logging.DEBUG, msg, kwargs)

    def info(self, msg: str, **kwargs):
        """信息日志"""
        self._log(logging.INFO, msg, kwargs)

    def warning(self, msg: str, **kwargs):
        """警告日志"""
        self._log(logging.WARNING, msg, kwargs)

    def error(self, msg: str, **kwargs):
        """错误日志"""
        self._log(logging.ERROR, msg, kwargs)

    def critical(self, msg: str, **kwargs):
        """严重错误日志"""
        self._log(logging.CRITICAL, msg, kwargs)

    def _log(self, level: int, msg: str, extra: Dict[str, Any]):
        """记录日志"""
        if extra:
            extra_str = " | ".join(f"{k}={v}" for k, v in extra.items())
            full_msg = f"{msg} | {extra_str}"
        else:
            full_msg = msg

        self.logger.log(level, full_msg)

    def log_question_start(self, question_id: str, question_text: str = ""):
        """记录题目开始处理"""
        self.info(
            "开始批改题目",
            question_id=question_id,
            question_preview=question_text[:50] if question_text else ""
        )

    def log_question_complete(
        self,
        question_id: str,
        score: float,
        full_score: float,
        confidence: float,
        duration_ms: float = 0,
    ):
        """记录题目批改完成"""
        self.stats["total"] += 1
        self.stats["success"] += 1

        rate = score / full_score if full_score > 0 else 0
        grade_level = self._get_grade_level(rate)

        self.info(
            "题目批改完成",
            question_id=question_id,
            score=f"{score}/{full_score}",
            rate=f"{rate:.1%}",
            grade=grade_level,
            confidence=f"{confidence:.2f}",
            duration_ms=f"{duration_ms:.0f}"
        )

    def log_rereview(self, question_id: str, reason: str, result_changed: bool):
        """记录再审"""
        self.stats["rereview"] += 1
        self.warning(
            "触发再审",
            question_id=question_id,
            reason=reason,
            result_changed=result_changed
        )

    def log_prefilter(
        self,
        question_id: str,
        input_count: int,
        output_count: int,
        confidence: float,
    ):
        """记录前置过滤"""
        if output_count == 0:
            self.stats["prefilter_rejected"] += 1

        self.debug(
            "前置过滤完成",
            question_id=question_id,
            input_count=input_count,
            output_count=output_count,
            confidence=f"{confidence:.2f}"
        )

    def log_postfilter(
        self,
        question_id: str,
        is_valid: bool,
        issues: list,
        confidence: float,
    ):
        """记录后置过滤"""
        if not is_valid:
            self.stats["postfilter_rejected"] += 1

        self.warning(
            "后置过滤结果",
            question_id=question_id,
            is_valid=is_valid,
            issues_count=len(issues),
            confidence=f"{confidence:.2f}"
        )

    def log_error(
        self,
        question_id: str,
        error: Exception,
        context: Dict[str, Any] = None,
    ):
        """记录错误"""
        self.stats["failed"] += 1
        self.error(
            f"批改异常: {type(error).__name__}: {str(error)}",
            question_id=question_id,
            error_type=type(error).__name__,
            **(context or {})
        )

    def log_api_call(
        self,
        provider: str,
        model: str,
        duration_ms: float,
        success: bool,
        token_count: int = 0,
    ):
        """记录API调用"""
        level = logging.INFO if success else logging.ERROR
        self._log(
            level,
            f"API调用 {'成功' if success else '失败'}",
            provider=provider,
            model=model,
            duration_ms=f"{duration_ms:.0f}",
            tokens=token_count
        )

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = dict(self.stats)
        if stats["total"] > 0:
            stats["success_rate"] = stats["success"] / stats["total"]
            stats["rereview_rate"] = stats["rereview"] / stats["total"]
        return stats

    def _get_grade_level(self, rate: float) -> str:
        """根据得分率获取等级"""
        if rate >= 0.9:
            return "A+"
        elif rate >= 0.8:
            return "A"
        elif rate >= 0.7:
            return "B+"
        elif rate >= 0.6:
            return "B"
        elif rate >= 0.5:
            return "C"
        else:
            return "D"

    def log_batch_complete(
        self,
        total_questions: int,
        total_score: float,
        full_score: float,
        duration_ms: float,
    ):
        """记录批次完成"""
        rate = total_score / full_score if full_score > 0 else 0

        self.info(
            "作业批改完成",
            total_questions=total_questions,
            total_score=f"{total_score}/{full_score}",
            rate=f"{rate:.1%}",
            duration_ms=f"{duration_ms:.0f}",
            stats=json.dumps(self.get_stats())
        )


# 全局日志实例
_global_logger: Optional[GradingLogger] = None


def get_logger(
    name: str = "homework_grading",
    log_dir: str = None,
) -> GradingLogger:
    """获取全局日志实例

    Args:
        name: 日志记录器名称
        log_dir: 日志目录（默认从环境变量读取）

    Returns:
        GradingLogger实例
    """
    global _global_logger

    if _global_logger is None:
        if log_dir is None:
            log_dir = os.environ.get(
                "GRADING_LOG_DIR",
                "/srv/ai-edu/backend/logs"
            )

        level_str = os.environ.get("GRADING_LOG_LEVEL", "INFO").upper()
        level = getattr(logging, level_str, logging.INFO)

        console = os.environ.get("GRADING_LOG_CONSOLE", "true").lower() == "true"

        _global_logger = GradingLogger(
            name=name,
            log_dir=log_dir,
            level=level,
            console=console,
        )

    return _global_logger


def reset_logger():
    """重置全局日志实例（用于测试）"""
    global _global_logger
    _global_logger = None
