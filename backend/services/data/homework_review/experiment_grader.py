"""实验报告批改完整工作流
集成批改、批注生成、分数评估等所有功能
"""

import asyncio
import json
import os
from typing import Dict, Any, List, Optional
from docx import Document

# 导入本地模块
from word_annotator import WordAnnotator, AnnotationError, create_graded_doc_with_annotations
from experiment_prompts import (
    build_experiment_report_prompt,
    ErrorTypeClassifier,
    StepLocator,
    ScoreEvaluator,
    parse_grading_result,
)


class ExperimentReportGrader:
    """实验报告批改器"""

    def __init__(
        self,
        qwen_client=None,
        api_key: str = None,
        endpoint: str = None,
        model: str = "qwen-max"
    ):
        """
        Args:
            qwen_client: Qwen客户端实例
            api_key: API密钥
            endpoint: API端点
            model: 模型名称
        """
        self.qwen_client = qwen_client
        self.api_key = api_key or os.environ.get("QWEN_API_KEY", "sk-08fb1971bf6f42878db19ac43bfa964f")
        self.endpoint = endpoint or "https://dashscope.aliyuncs.com/compatible-mode/v1"
        self.model = model

    async def grade_document(
        self,
        doc_path: str,
        output_path: str = None,
        experiment_requirements: str = None,
        course: str = "计算机基础"
    ) -> Dict[str, Any]:
        """
        批改实验报告文档

        Args:
            doc_path: 文档路径
            output_path: 输出路径
            experiment_requirements: 实验要求
            course: 课程名称

        Returns:
            批改结果
        """
        # 1. 读取文档内容
        print("[1] 读取文档...")
        content = self._extract_content(doc_path)
        print(f"  内容长度: {len(content)} 字符")

        # 2. 构建提示词
        print("[2] 构建提示词...")
        prompt = build_experiment_report_prompt(
            report_content=content,
            experiment_requirements=experiment_requirements,
            course=course
        )

        # 3. 调用Qwen API
        print("[3] 调用Qwen API...")
        response = await self._call_qwen(prompt)
        print(f"  API响应长度: {len(response)} 字符")

        # 4. 解析结果
        print("[4] 解析批改结果...")
        grading_result = parse_grading_result(response)

        # 5. 处理错误列表
        if "errors" in grading_result:
            errors = grading_result["errors"]
            # 补充错误类型和扣分
            for error in errors:
                if "error_type" not in error or not error.get("error_type"):
                    classified = ErrorTypeClassifier.classify(error.get("error_detail", ""))
                    error["error_type"] = classified["error_type"]
                    error["severity"] = classified["severity"]

                if "score_deduction" not in error or error.get("score_deduction", 0) == 0:
                    error["score_deduction"] = ErrorTypeClassifier.estimate_deduction(
                        error.get("error_type", "未分类"),
                        error.get("severity", "medium")
                    )

        # 6. 生成输出文档
        if output_path is None:
            output_path = doc_path.replace('.docx', '-批改.docx')

        print(f"[5] 生成批改文档: {output_path}")
        create_graded_doc_with_annotations(doc_path, grading_result, output_path)

        # 7. 生成批注摘要
        summary = {
            "doc_path": doc_path,
            "output_path": output_path,
            "total_score": grading_result.get("score", 0),
            "full_score": grading_result.get("full_score", 100),
            "error_count": len(grading_result.get("errors", [])),
            "grading_result": grading_result
        }

        print("\n" + "=" * 50)
        print("批改完成!")
        print(f"  总分: {summary['total_score']}/{summary['full_score']}")
        print(f"  错误数量: {summary['error_count']}条")
        print(f"  输出文件: {output_path}")
        print("=" * 50)

        return summary

    def _extract_content(self, doc_path: str) -> str:
        """提取文档内容"""
        doc = Document(doc_path)
        content = []

        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                content.append(text)

        return '\n'.join(content)

    async def _call_qwen(self, prompt: str) -> str:
        """调用Qwen API"""
        import requests

        messages = [
            {"role": "system", "content": "你是一个专业的实验报告批改助手。请严格按照JSON格式输出批改结果。"},
            {"role": "user", "content": prompt}
        ]

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 3000
        }

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        url = f"{self.endpoint}/chat/completions"

        response = requests.post(url, json=payload, headers=headers, timeout=120)

        if response.status_code == 200:
            result = response.json()
            return result.get("choices", [{}])[0].get("message", {}).get("content", "")
        else:
            raise Exception(f"API调用失败: {response.status_code} - {response.text}")


async def batch_grade_reports(
    doc_paths: List[str],
    output_dir: str = None,
    experiment_requirements: str = None,
    course: str = "计算机基础"
) -> List[Dict[str, Any]]:
    """批量批改实验报告

    Args:
        doc_paths: 文档路径列表
        output_dir: 输出目录
        experiment_requirements: 实验要求
        course: 课程名称

    Returns:
        批改结果列表
    """
    grader = ExperimentReportGrader()
    results = []

    for doc_path in doc_paths:
        print(f"\n{'=' * 50}")
        print(f"批改: {os.path.basename(doc_path)}")
        print('=' * 50)

        # 生成输出路径
        if output_dir:
            filename = os.path.basename(doc_path)
            output_path = os.path.join(output_dir, filename.replace('.docx', '-批改.docx'))
        else:
            output_path = None

        # 批改
        result = await grader.grade_document(
            doc_path=doc_path,
            output_path=output_path,
            experiment_requirements=experiment_requirements,
            course=course
        )

        results.append(result)

    return results


# ============================================================
# 主函数
# ============================================================

async def main():
    """主函数 - 测试批改功能"""
    # 测试文档路径
    doc_path = r"C:\Users\31897\Desktop\赛题材料\作业、实验报告批改案例\计算机科学与技术专业导论（实验报告）\Excel实验报告-未批改.docx"
    output_path = r"C:\Users\31897\Desktop\赛题材料\作业、实验报告批改案例\计算机科学与技术专业导论（实验报告）\Excel实验报告-AI批改-详细版.docx"

    # 创建批改器
    grader = ExperimentReportGrader()

    # 执行批改
    result = await grader.grade_document(
        doc_path=doc_path,
        output_path=output_path,
        course="计算机科学与技术专业导论"
    )

    print("\n批改结果:")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
