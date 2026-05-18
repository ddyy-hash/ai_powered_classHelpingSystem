"""测试真实作业批改 - Excel实验报告"""
import asyncio
import os
import sys
from docx import Document

# 设置环境变量
os.environ["USE_QWEN"] = "true"
os.environ["QWEN_API_KEY"] = "sk-08fb1971bf6f42878db19ac43bfa964f"
sys.path.insert(0, "/srv/ai-edu/backend")

# 本地文件路径
REPORT_PATH = r"C:\Users\31897\Desktop\赛题材料\作业、实验报告批改案例\计算机科学与技术专业导论（实验报告）\Excel实验报告-未批改.docx"


def extract_report_content(doc_path):
    """从实验报告中提取内容"""
    doc = Document(doc_path)

    sections = {
        "title": "",
        "course_info": "",
        "experiment_content": [],
        "instrument": "",
        "data_record": [],
        "analysis": [],
        "thinking_questions": [],
    }

    current_section = None

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue

        # 识别章节
        if "实验报告" in text and len(text) < 10:
            sections["title"] = text
        elif "实验课程" in text or "实验名称" in text:
            sections["course_info"] = text
        elif text.startswith("一、实验原理"):
            current_section = "experiment_content"
            sections["experiment_content"].append(text)
        elif text.startswith("二、实验仪器"):
            current_section = "instrument"
            sections["instrument"] = text
        elif text.startswith("三、实验数据"):
            current_section = "data_record"
            sections["data_record"].append(text)
        elif text.startswith("四、实验数据"):
            current_section = "analysis"
            sections["analysis"].append(text)
        elif text.startswith("五、思考题"):
            current_section = "thinking_questions"
            sections["thinking_questions"].append(text)
        elif current_section:
            if current_section == "experiment_content":
                sections["experiment_content"].append(text)
            elif current_section == "data_record":
                sections["data_record"].append(text)
            elif current_section == "analysis":
                sections["analysis"].append(text)
            elif current_section == "thinking_questions":
                sections["thinking_questions"].append(text)

    return sections


async def grade_experiment_report(sections, qwen_client):
    """使用Qwen批改实验报告"""
    from qwen_homework_adapter import grade_question_with_qwen

    # 构建批改提示
    prompt = f"""
请批改以下Excel实验报告作业：

## 实验内容
{chr(10).join(sections['experiment_content'][:10])}

## 实验仪器
{sections['instrument']}

## 数据记录
{chr(10).join(sections['data_record'][:10])}

## 分析与结论
{chr(10).join(sections['analysis'][:10])}

## 思考题
{chr(10).join(sections['thinking_questions'][:5])}

请根据以下标准进行评分（满分100分）：
1. 实验原理描述完整性 (20分)
2. 操作步骤准确性 (30分)
3. 数据记录规范性 (20分)
4. 分析结论深度 (20分)
5. 思考题回答质量 (10分)

请返回JSON格式的评分结果：
{{
    "score": 总分,
    "correct": true/false,
    "reason": "主要优点",
    "suggestion": "改进建议"
}}
"""

    # 构建题目区域
    question_region = {
        "question_text_ocr": prompt[:500],
        "answer_text_ocr": prompt[:2000],
        "reference_answer": "Excel实验报告评分标准",
        "full_score": 100,
    }

    # 调用Qwen批改
    result = await grade_question_with_qwen(
        question_region=question_region,
        course="计算机基础",
        qwen_client=qwen_client,
    )

    return result


async def main():
    print("=" * 60)
    print("Excel实验报告批改测试")
    print("=" * 60)

    # 1. 提取报告内容
    print("\n[1] 提取实验报告内容...")
    sections = extract_report_content(REPORT_PATH)
    print(f"  实验内容: {len(sections['experiment_content'])} 项")
    print(f"  数据记录: {len(sections['data_record'])} 项")
    print(f"  分析结论: {len(sections['analysis'])} 项")
    print(f"  思考题: {len(sections['thinking_questions'])} 项")

    # 2. 连接Qwen
    print("\n[2] 连接Qwen API...")
    from common.integration.qwen_client import QwenClient
    client = QwenClient()
    print(f"  ✓ 已连接 (模型: {client.model})")

    # 3. 批改报告
    print("\n[3] 开始批改...")
    result = await grade_experiment_report(sections, client)

    print("\n[4] 批改结果:")
    print(f"  得分: {result.get('score', 'N/A')}")
    print(f"  正确: {result.get('correct', 'N/A')}")
    print(f"  评价: {result.get('reason', 'N/A')}")
    print(f"  建议: {result.get('suggestion', 'N/A')}")

    print("\n" + "=" * 60)
    print("批改完成!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
