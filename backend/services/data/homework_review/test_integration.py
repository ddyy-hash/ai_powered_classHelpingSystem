"""集成测试模块
测试Qwen批改系统的完整流程
"""

import asyncio
import os
import sys
from typing import Dict, Any, List
from dataclasses import dataclass

# 设置环境变量
os.environ["USE_QWEN"] = "true"
os.environ["QWEN_API_KEY"] = "sk-08fb1971bf6f42878db19ac43bfa964f"


@dataclass
class TestCase:
    """测试用例"""
    name: str
    question_text: str
    student_answer: str
    reference_answer: str
    full_score: float
    expected_min_score: float = 0


class IntegrationTest:
    """集成测试"""

    def __init__(self):
        self.results = []
        self.passed = 0
        self.failed = 0

    async def run_all_tests(self):
        """运行所有测试"""
        print("=" * 60)
        print("开始集成测试")
        print("=" * 60)

        # 测试用例
        test_cases = [
            TestCase(
                name="简单计算题",
                question_text="计算: 25 × 4 = ?",
                student_answer="100",
                reference_answer="25×4=100，每个步骤1分，共10分",
                full_score=10,
                expected_min_score=8,
            ),
            TestCase(
                name="选择题",
                question_text="下列哪个是偶数？A.3 B.4 C.5 D.7",
                student_answer="B",
                reference_answer="正确答案B，偶数是4，得10分",
                full_score=10,
                expected_min_score=8,
            ),
            TestCase(
                name="填空题",
                question_text="黄河是中国第____大河流。",
                student_answer="第二",
                reference_answer="第二长河，得5分",
                full_score=5,
                expected_min_score=4,
            ),
            TestCase(
                name="解答题",
                question_text="解方程: x + 5 = 12",
                student_answer="x = 7",
                reference_answer="移项得x=12-5=7，得10分",
                full_score=10,
                expected_min_score=8,
            ),
        ]

        # 运行每个测试
        for tc in test_cases:
            result = await self.run_single_test(tc)
            self.results.append(result)

            if result["passed"]:
                self.passed += 1
                print(f"✓ {tc.name}: 通过")
            else:
                self.failed += 1
                print(f"✗ {tc.name}: 失败 - {result.get('error', '未知错误')}")

        # 打印总结
        self.print_summary()

    async def run_single_test(self, test_case: TestCase) -> Dict[str, Any]:
        """运行单个测试"""
        result = {
            "name": test_case.name,
            "passed": False,
            "score": 0,
            "evaluation": "",
            "error": None,
        }

        try:
            # 构建题目区域
            question_region = {
                "question_text_ocr": test_case.question_text,
                "answer_text_ocr": test_case.student_answer,
                "reference_answer": test_case.reference_answer,
                "full_score": test_case.full_score,
            }

            # 导入模块
            from qwen_homework_adapter import grade_question_with_qwen
            from common.integration.qwen_client import QwenClient

            # 创建客户端
            client = QwenClient()

            # 执行批改
            grading_result = await grade_question_with_qwen(
                question_region=question_region,
                course="数学",
                qwen_client=client,
            )

            # 验证结果
            score = grading_result.get("score", 0)
            evaluation = grading_result.get("evaluation", "")

            result["score"] = score
            result["evaluation"] = evaluation
            result["grading_result"] = grading_result

            # 检查分数是否在预期范围内
            if score >= test_case.expected_min_score:
                result["passed"] = True

        except Exception as e:
            result["error"] = str(e)
            import traceback
            result["traceback"] = traceback.format_exc()

        return result

    def print_summary(self):
        """打印测试总结"""
        print("\n" + "=" * 60)
        print(f"测试完成: {self.passed} 通过, {self.failed} 失败")
        print("=" * 60)

        if self.failed > 0:
            print("\n失败的测试:")
            for r in self.results:
                if not r["passed"]:
                    print(f"  - {r['name']}: {r.get('error', '未知错误')}")


async def test_prefilter():
    """测试前置过滤"""
    print("\n测试前置过滤...")

    from pre_filter import filter_rag_reference, calculate_relevance

    # 测试数据
    rag_refs = [
        {"content": "25×4=100，每个步骤1分", "source": "math"},
        {"content": "黄河是中国第二长河", "source": "geo"},
        {"content": "解方程要移项", "source": "math"},
    ]

    question = "计算: 25 × 4 = ?"
    answer = "100"

    # 计算相关性
    for ref in rag_refs:
        relevance = calculate_relevance(ref["content"], question, answer)
        print(f"  {ref['content'][:20]}... -> 相关性: {relevance['overall']:.2f}")

    # 过滤
    result = filter_rag_reference(rag_refs, question, answer)
    print(f"  过滤后保留: {result.filtered_reference[:50]}...")
    print(f"  置信度: {result.confidence:.2f}")

    print("✓ 前置过滤测试完成")


async def test_postfilter():
    """测试后置过滤"""
    print("\n测试后置过滤...")

    from post_filter import filter_grading_result

    # 测试用例
    test_cases = [
        {
            "result": {"score": 8, "evaluation": "回答正确"},
            "expected_valid": True,
        },
        {
            "result": {"score": 15, "evaluation": "很好"},  # 分数超出满分
            "expected_valid": False,
        },
        {
            "result": {"score": -5, "evaluation": "错误"},  # 负分
            "expected_valid": False,
        },
    ]

    for i, tc in enumerate(test_cases):
        filter_result = filter_grading_result(
            result=tc["result"],
            question_text="测试题目",
            reference_answer="参考答案",
            full_score=10,
        )

        status = "✓" if filter_result.is_valid == tc["expected_valid"] else "✗"
        print(f"  {status} Case {i+1}: valid={filter_result.is_valid}, expected={tc['expected_valid']}")

    print("✓ 后置过滤测试完成")


async def test_confidence_evaluator():
    """测试置信度评估"""
    print("\n测试置信度评估...")

    from grading_exceptions import ConfidenceEvaluator

    evaluator = ConfidenceEvaluator()

    # 测试用例
    test_cases = [
        {
            "result": {
                "score": 8,
                "full_score": 10,
                "evaluation": "回答正确，步骤完整",
                "is_correct": True,
            },
            "region": {"question_text_ocr": "测试"},
        },
        {
            "result": {
                "score": 5,
                "full_score": 10,
                "evaluation": "部分正确",
            },
            "region": {"question_text_ocr": "测试"},
        },
    ]

    for i, tc in enumerate(test_cases):
        assessment = evaluator.evaluate(tc["result"], tc["region"])
        print(f"  Case {i+1}: 置信度={assessment.score:.2f}, 级别={assessment.level.value}")
        print(f"    建议: {assessment.recommendation}")

    print("✓ 置信度评估测试完成")


async def test_rag_optimizer():
    """测试RAG优化器"""
    print("\n测试RAG优化器...")

    from rag_optimizer import RAGOptimizer

    optimizer = RAGOptimizer()

    # 测试题目类型提取
    test_questions = [
        "计算: 25 × 4 = ?",
        "下列哪个是偶数？A.3 B.4",
        "解方程: x + 5 = 12",
    ]

    for q in test_questions:
        q_types = optimizer.extract_question_type(q)
        subjects = optimizer.extract_subject(q)
        print(f"  '{q[:15]}...' -> 类型={q_types}, 学科={subjects}")

    # 测试相关性计算
    ref = "25×4=100，每个步骤1分"
    relevance = optimizer.calculate_advanced_relevance(ref, test_questions[0], "100")
    print(f"  增强相关性: {relevance['overall']:.2f}")

    print("✓ RAG优化器测试完成")


async def test_qwen_api():
    """测试Qwen API连接"""
    print("\n测试Qwen API...")

    try:
        from common.integration.qwen_client import QwenClient

        client = QwenClient()

        # 简单测试
        response = await client.chat(
            model="qwen-plus",
            messages=[{"role": "user", "content": "你好"}],
        )

        print(f"  ✓ API连接成功")
        print(f"  响应: {response.get('choices', [{}])[0].get('message', {}).get('content', '')[:50]}...")

    except Exception as e:
        print(f"  ✗ API连接失败: {e}")

    print("✓ Qwen API测试完成")


async def main():
    """主测试函数"""
    print("\n" + "=" * 60)
    print("Qwen作业批改系统 - 集成测试")
    print("=" * 60)

    # 运行各项测试
    await test_qwen_api()
    await test_prefilter()
    await test_postfilter()
    await test_confidence_evaluator()
    await test_rag_optimizer()

    # 运行完整流程测试
    print("\n" + "=" * 60)
    test = IntegrationTest()
    await test.run_all_tests()

    print("\n所有测试完成!")


if __name__ == "__main__":
    asyncio.run(main())
