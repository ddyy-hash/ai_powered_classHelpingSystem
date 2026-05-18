"""简单测试 - 仅测试Qwen API调用"""

import asyncio
import os
import sys

# 设置环境变量
os.environ["USE_QWEN"] = "true"
os.environ["QWEN_API_KEY"] = "sk-08fb1971bf6f42878db19ac43bfa964f"
sys.path.insert(0, "/srv/ai-edu/backend")

async def test_qwen_direct():
    """直接测试Qwen API"""
    print("=" * 60)
    print("直接测试Qwen API")
    print("=" * 60)

    # 导入必要的模块
    try:
        from common.integration.qwen_client import QwenClient

        print("✓ QwenClient 导入成功")

        # 创建客户端
        client = QwenClient()
        print(f"✓ 客户端创建成功")
        print(f"  API端点: {client.endpoint}")
        print(f"  模型: {client.model}")

        # 测试简单的聊天
        messages = [
            {"role": "system", "content": "你是一个作业批改助手"},
            {"role": "user", "content": "你好，请介绍一下自己"}
        ]

        print("\n发送测试请求...")
        response = await client.chat(messages, max_tokens=500)

        if "error" in response:
            print(f"✗ API调用失败: {response.get('error')}")
        else:
            content = response.get("choices", [{}])[0].get("message", {}).get("content", "")
            print(f"✓ API调用成功!")
            print(f"  响应: {content[:200]}...")

        return response

    except Exception as e:
        print(f"✗ 错误: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return None


async def test_grading_scenario():
    """测试批改场景"""
    print("\n" + "=" * 60)
    print("测试批改场景")
    print("=" * 60)

    try:
        from qwen_homework_adapter import grade_question_with_qwen
        from common.integration.qwen_client import QwenClient

        # 模拟题目数据
        question_region = {
            "question_text_ocr": "请解答这道数学题：25 × 4 = ?",
            "answer_text_ocr": "100",
            "reference_answer": "25×4=100，得10分",
            "full_score": 10,
        }

        client = QwenClient()

        print("调用 grade_question_with_qwen...")
        result = await grade_question_with_qwen(
            question_region=question_region,
            course="数学",
            qwen_client=client,
        )

        print(f"✓ 批改完成!")
        print(f"  结果: {result}")

        return result

    except Exception as e:
        print(f"✗ 错误: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return None


async def main():
    """主函数"""
    print("开始测试...\n")

    # 测试1: 直接API调用
    await test_qwen_direct()

    # 测试2: 批改场景
    await test_grading_scenario()

    print("\n测试完成!")


if __name__ == "__main__":
    asyncio.run(main())
