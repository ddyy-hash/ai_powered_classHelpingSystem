#!/usr/bin/env python3
"""
学生答题数据接入接口。

提供内容：
1. 学生答题数据结构 `StudentAnswer`
2. 抽象数据提供者基类 `StudentDataProvider`
3. 面向开发与测试的 JSON 模拟提供者 `MockProvider`
4. 预留给数据库接入的 `SQLiteProvider` 骨架实现

用法示例：
    # 测试环境使用模拟数据提供者
    from src.student_data_interface import MockProvider
    provider = MockProvider("data/student_data/mock_answers.json")
    edges = provider.generate_graph_edges()

    # 数据库接入完成后可切换为 SQLiteProvider
    from src.student_data_interface import SQLiteProvider
    provider = SQLiteProvider("data/student_data/student.db")
"""

from dotenv import load_dotenv

load_dotenv()

import json
import logging
import sys
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# 将项目根目录加入 PYTHONPATH
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.exit_codes import (
    EXIT_RUNTIME_ERROR,
    EXIT_SUCCESS,
)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


# ============================================================================
# 数据结构
# ============================================================================


@dataclass
class StudentAnswer:
    """
    单条学生答题记录的数据结构。

    字段说明：
        id: 答题记录唯一标识
        student_id: 学生标识
        question_node_id: 题目节点 ID，例如 `java101:q:0:1`
        timestamp: 提交时间，使用 ISO 8601 格式
        is_correct: 是否答对
        score: 得分，范围通常为 0 到 100
        attempts: 完成该题前的尝试次数
        time_spent_seconds: 本题耗时，单位为秒
        hints_used: 使用提示次数
        book_slug: 来源教材标识，例如 `java101`、`cs_intro`
        metadata: 附加自定义数据
    """

    id: str
    student_id: str
    question_node_id: str
    timestamp: str
    is_correct: bool
    score: float = 0.0
    attempts: int = 1
    time_spent_seconds: float = 0.0
    hints_used: int = 0
    book_slug: str = "unknown"
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StudentAnswer":
        """Create from dictionary."""
        return cls(
            id=data["id"],
            student_id=data["student_id"],
            question_node_id=data["question_node_id"],
            timestamp=data["timestamp"],
            is_correct=data["is_correct"],
            score=data.get("score", 0.0),
            attempts=data.get("attempts", 1),
            time_spent_seconds=data.get("time_spent_seconds", 0.0),
            hints_used=data.get("hints_used", 0),
            book_slug=data.get("book_slug", "unknown"),
            metadata=data.get("metadata", {}),
        )

    def validate(self) -> List[str]:
        """
        Validate answer data.

        Returns:
            List of error messages (empty if valid)
        """
        errors = []

        if not self.id or not self.id.strip():
            errors.append("id cannot be empty")

        if not self.student_id or not self.student_id.strip():
            errors.append("student_id cannot be empty")

        if not self.question_node_id or not self.question_node_id.strip():
            errors.append("question_node_id cannot be empty")

        if not self.timestamp:
            errors.append("timestamp cannot be empty")
        else:
            try:
                datetime.fromisoformat(self.timestamp)
            except (ValueError, TypeError):
                errors.append(f"Invalid timestamp format: {self.timestamp}")

        if not 0 <= self.score <= 100:
            errors.append(f"Score must be 0-100, got {self.score}")

        if self.attempts < 1:
            errors.append(f"Attempts must be >= 1, got {self.attempts}")

        if self.time_spent_seconds < 0:
            errors.append(f"time_spent_seconds cannot be negative, got {self.time_spent_seconds}")

        if self.hints_used < 0:
            errors.append(f"hints_used cannot be negative, got {self.hints_used}")

        return errors


# ============================================================================
# 抽象提供者接口
# ============================================================================


class StudentDataProvider(ABC):
    """
    Abstract interface for student answer data providers.

    Implement this interface to connect to different data sources:
    - MockProvider: JSON file-based (for testing)
    - SQLiteProvider: SQLite database
    - PostgreSQLProvider: PostgreSQL database (future)
    """

    @abstractmethod
    def load_data(self) -> List[StudentAnswer]:
        """
        Load student answer data from the source.

        Returns:
            List of StudentAnswer objects
        """
        pass

    @abstractmethod
    def get_answers_by_student(self, student_id: str) -> List[StudentAnswer]:
        """
        Get all answers for a specific student.

        Args:
            student_id: Student identifier

        Returns:
            List of StudentAnswer objects for the student
        """
        pass

    @abstractmethod
    def get_answers_by_question(self, question_node_id: str) -> List[StudentAnswer]:
        """
        Get all answers for a specific question.

        Args:
            question_node_id: Assessment node ID

        Returns:
            List of StudentAnswer objects for the question
        """
        pass

    @abstractmethod
    def get_question_stats(self, question_node_id: str) -> Dict[str, Any]:
        """
        Get aggregate statistics for a question.

        Args:
            question_node_id: Assessment node ID

        Returns:
            Dictionary with stats: total_attempts, correct_rate, avg_score, avg_time, avg_attempts
        """
        pass

    @abstractmethod
    def generate_graph_edges(self) -> List[Dict[str, Any]]:
        """
        Generate graph edges based on student answer patterns.

        Edges represent knowledge mastery relationships inferred from
        student performance data. Edge types:
        - MASTERS: High score/correct rate on a question
        - STRUGGLES_WITH: Low score/high attempts on a question
        - PREREQUISITE_GAP: Incorrect on Q1 but correct on harder Q2

        Returns:
            List of edge dictionaries compatible with LearningChunkGraph
        """
        pass

    def get_all_students(self) -> List[str]:
        """
        Get list of all student IDs.

        Returns:
            List of unique student IDs
        """
        data = self.load_data()
        return list({a.student_id for a in data})

    def get_all_questions(self) -> List[str]:
        """
        Get list of all question node IDs.

        Returns:
            List of unique question node IDs
        """
        data = self.load_data()
        return list({a.question_node_id for a in data})


# ============================================================================
# 模拟数据提供者（基于 JSON 文件）
# ============================================================================


class MockProvider(StudentDataProvider):
    """
    Mock provider that reads from a JSON file.

    Expected JSON format:
    {
        "answers": [
            {
                "id": "ans_001",
                "student_id": "student_1",
                "question_node_id": "java101:q:0:1",
                "timestamp": "2024-01-15T10:30:00",
                "is_correct": true,
                "score": 90.0,
                "attempts": 1,
                "time_spent_seconds": 120.5,
                "hints_used": 0,
                "book_slug": "java101"
            }
        ]
    }
    """

    def __init__(self, data_file: str):
        """
        Initialize mock provider.

        Args:
            data_file: Path to JSON file with answer data
        """
        self.data_file = Path(data_file)
        self._cache: Optional[List[StudentAnswer]] = None

    def load_data(self) -> List[StudentAnswer]:
        """Load answers from JSON file."""
        if self._cache is not None:
            return self._cache

        if not self.data_file.exists():
            logger.warning(f"Data file not found: {self.data_file}, returning empty list")
            self._cache = []
            return self._cache

        with open(self.data_file, encoding="utf-8") as f:
            raw_data = json.load(f)

        answers = []
        for item in raw_data.get("answers", []):
            try:
                answer = StudentAnswer.from_dict(item)
                errors = answer.validate()
                if errors:
                    logger.warning(f"Validation errors for answer {answer.id}: {errors}")
                else:
                    answers.append(answer)
            except (KeyError, TypeError) as e:
                logger.warning(f"Skipping invalid answer: {e}")

        self._cache = answers
        logger.info(f"Loaded {len(answers)} answers from {self.data_file}")
        return answers

    def get_answers_by_student(self, student_id: str) -> List[StudentAnswer]:
        """Get all answers for a student."""
        data = self.load_data()
        return [a for a in data if a.student_id == student_id]

    def get_answers_by_question(self, question_node_id: str) -> List[StudentAnswer]:
        """Get all answers for a question."""
        data = self.load_data()
        return [a for a in data if a.question_node_id == question_node_id]

    def get_question_stats(self, question_node_id: str) -> Dict[str, Any]:
        """Get aggregate stats for a question."""
        answers = self.get_answers_by_question(question_node_id)

        if not answers:
            return {
                "question_node_id": question_node_id,
                "total_attempts": 0,
                "correct_rate": 0.0,
                "avg_score": 0.0,
                "avg_time": 0.0,
                "avg_attempts": 0.0,
            }

        total = len(answers)
        correct_count = sum(1 for a in answers if a.is_correct)

        return {
            "question_node_id": question_node_id,
            "total_attempts": total,
            "correct_rate": correct_count / total,
            "avg_score": sum(a.score for a in answers) / total,
            "avg_time": sum(a.time_spent_seconds for a in answers) / total,
            "avg_attempts": sum(a.attempts for a in answers) / total,
        }

    def generate_graph_edges(self) -> List[Dict[str, Any]]:
        """
        Generate graph edges from student answer data.

        Logic:
        - For each question, compute mastery level from correct_rate and avg_score
        - High mastery (>=0.8) → MASTERS edge
        - Low mastery (<0.4) → STRUGGLES_WITH edge
        - Edges connect Assessment nodes to students (conceptual)
        """
        data = self.load_data()
        questions = list({a.question_node_id for a in data})

        edges = []
        for question_id in questions:
            stats = self.get_question_stats(question_id)

            if stats["total_attempts"] == 0:
                continue

            mastery = stats["correct_rate"] * 0.6 + (stats["avg_score"] / 100) * 0.4

            if mastery >= 0.8:
                edge_type = "MASTERS"
                weight = mastery
            elif mastery < 0.4:
                edge_type = "STRUGGLES_WITH"
                weight = 1.0 - mastery
            else:
                # 中等掌握度不强行连边，避免引入方向不明确的关系
                continue

            edges.append(
                {
                    "source": question_id,
                    "target": f"student_cohort:mastery_{int(mastery * 10)}",
                    "type": edge_type,
                    "weight": round(weight, 3),
                    "data_source": "student_answers",
                    "stats": {
                        "correct_rate": round(stats["correct_rate"], 3),
                        "avg_score": round(stats["avg_score"], 1),
                        "total_attempts": stats["total_attempts"],
                    },
                }
            )

        logger.info(f"Generated {len(edges)} edges from student data")
        return edges

    def save_data(self, answers: List[StudentAnswer]) -> None:
        """Save answers back to JSON file."""
        self.data_file.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "answers": [a.to_dict() for a in answers],
            "metadata": {
                "total_answers": len(answers),
                "updated_at": datetime.now().isoformat(),
            },
        }

        with open(self.data_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        logger.info(f"Saved {len(answers)} answers to {self.data_file}")


# ============================================================================
# SQLite 提供者骨架（预留后续实现）
# ============================================================================


class SQLiteProvider(StudentDataProvider):
    """
    SQLite provider for student answer data.

    说明：当前仅保留接口骨架。
    待 SQLite 数据库接入完成后，再补充真实连接与查询逻辑。

    预期表结构：
    CREATE TABLE student_answers (
        id TEXT PRIMARY KEY,
        student_id TEXT NOT NULL,
        question_node_id TEXT NOT NULL,
        timestamp TEXT NOT NULL,
        is_correct INTEGER NOT NULL,
        score REAL DEFAULT 0.0,
        attempts INTEGER DEFAULT 1,
        time_spent_seconds REAL DEFAULT 0.0,
        hints_used INTEGER DEFAULT 0,
        book_slug TEXT DEFAULT 'unknown',
        metadata TEXT DEFAULT '{}'
    );
    """

    def __init__(self, db_path: str):
        """
        初始化 SQLite 提供者。

        参数：
            db_path: SQLite 数据库文件路径
        """
        self.db_path = Path(db_path)
        self._connection = None

    def _get_connection(self):
        """
        获取或创建数据库连接。

        待数据库接入完成后实现。
        """
        if not self.db_path.exists():
            raise FileNotFoundError(f"Database file not found: {self.db_path}")

        # 待补充 sqlite3 连接逻辑
        raise NotImplementedError(
            "SQLiteProvider 当前仅保留骨架，请在数据库就绪后实现连接逻辑。"
        )

    def load_data(self) -> List[StudentAnswer]:
        """从 SQLite 读取全部答题记录。"""
        # 待补充 `SELECT * FROM student_answers`
        raise NotImplementedError("SQLiteProvider.load_data() 尚未实现")

    def get_answers_by_student(self, student_id: str) -> List[StudentAnswer]:
        """按学生查询答题记录。"""
        # 待补充按 student_id 查询的过滤条件
        raise NotImplementedError("SQLiteProvider.get_answers_by_student() 尚未实现")

    def get_answers_by_question(self, question_node_id: str) -> List[StudentAnswer]:
        """按题目查询答题记录。"""
        # 待补充按 question_node_id 查询的过滤条件
        raise NotImplementedError("SQLiteProvider.get_answers_by_question() 尚未实现")

    def get_question_stats(self, question_node_id: str) -> Dict[str, Any]:
        """查询题目统计信息。"""
        # 待补充聚合统计查询
        raise NotImplementedError("SQLiteProvider.get_question_stats() 尚未实现")

    def generate_graph_edges(self) -> List[Dict[str, Any]]:
        """根据学生数据生成图谱连边。"""
        # `load_data` 实现后可复用 MockProvider 的连边生成逻辑
        raise NotImplementedError("SQLiteProvider.generate_graph_edges() 尚未实现")

    def create_tables(self) -> None:
        """
        创建 `student_answers` 表。

        待数据库接入完成后实现。
        """
        # 待补充 `CREATE TABLE IF NOT EXISTS`
        raise NotImplementedError("SQLiteProvider.create_tables() 尚未实现")

    def close(self) -> None:
        """关闭数据库连接。"""
        if self._connection:
            # 待补充连接关闭逻辑
            pass


# ============================================================================
# 命令行接口
# ============================================================================


def main(argv=None):
    """学生答题数据接口的命令行入口。"""
    import argparse

    parser = argparse.ArgumentParser(
        description="K2-18 知识图谱的学生答题数据接口",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  # 根据模拟数据生成连边
  python -m src.student_data_interface --mock-data data/student_data/mock_answers.json

  # 将连边结果输出到指定文件
  python -m src.student_data_interface --mock-data data/student_data/mock_answers.json \\
      --output data/out/student_graph_edges.json
        """,
    )

    parser.add_argument(
        "--mock-data",
        type=Path,
        help="模拟 JSON 数据文件路径",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/out/student_graph_edges.json"),
        help="生成连边结果的输出文件路径",
    )
    parser.add_argument(
        "--stats",
        type=str,
        help="查看指定题目节点 ID 的统计信息",
    )

    args = parser.parse_args(argv)

    try:
        if args.mock_data:
            provider = MockProvider(str(args.mock_data))
            data = provider.load_data()

            if args.stats:
                # 输出指定题目的统计信息
                stats = provider.get_question_stats(args.stats)
                print(json.dumps(stats, ensure_ascii=False, indent=2))
            else:
                # 生成连边结果
                edges = provider.generate_graph_edges()

                output_data = {
                    "edges": edges,
                    "metadata": {
                        "source": "student_answers",
                        "provider": "mock",
                        "total_answers": len(data),
                        "edges_generated": len(edges),
                    },
                }

                args.output.parent.mkdir(parents=True, exist_ok=True)
                with open(args.output, "w", encoding="utf-8") as f:
                    json.dump(output_data, f, ensure_ascii=False, indent=2)

                logger.info(f"Generated {len(edges)} edges → {args.output}")
                print(f"\n✓ Generated {len(edges)} edges → {args.output}")

        else:
            parser.print_help()

        return EXIT_SUCCESS

    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        return EXIT_RUNTIME_ERROR


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
