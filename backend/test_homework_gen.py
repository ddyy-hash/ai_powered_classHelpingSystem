"""测试 AI 生成作业完整流程"""
import requests
import json
import time

BASE = "http://localhost:8001/api/v1"

def test_workflow():
    # 1. 登录
    print("\n=== 1. 登录 ===")
    r = requests.post(f"{BASE}/auth/login", data={
        "username": "demo",
        "password": "demo123"
    }, headers={"Content-Type": "application/x-www-form-urlencoded"})
    print(f"登录: {r.status_code}")
    if r.status_code != 200:
        print(f"登录失败: {r.text}")
        return
    data = r.json()
    token = data["data"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f"登录成功，token: {token[:30]}...")

    # 2. 查看可选课程
    print("\n=== 2. 可选课程列表 ===")
    r = requests.get(f"{BASE}/homework-gen/courses", headers=headers)
    print(f"课程列表: {r.status_code}")
    courses = r.json()
    print(json.dumps(courses, ensure_ascii=False, indent=2))

    # 3. 生成作业（无知识库，用默认）
    print("\n=== 3. 生成作业 ===")
    gen_payload = {
        "title": "Python基础测试",
        "question_count": 3,
        "question_types": ["choice", "blank"],
        "difficulty": "easy",
        "include_answers": True,
        "created_by": "demo"
    }
    print(f"请求: {json.dumps(gen_payload, ensure_ascii=False)}")
    r = requests.post(f"{BASE}/homework-gen/generate", json=gen_payload, headers=headers)
    print(f"生成: {r.status_code}")
    try:
        print(json.dumps(r.json(), ensure_ascii=False, indent=2))
    except:
        print(r.text[:500])

    if r.status_code == 200:
        result = r.json()["data"]
        hw_id = result.get("homework_id") or result.get("homework_id")
        print(f"作业ID: {hw_id}")
    else:
        hw_id = None

    # 4. 列出作业
    print("\n=== 4. 作业列表 ===")
    r = requests.get(f"{BASE}/homework-gen/list?page=1&page_size=10", headers=headers)
    print(f"列表: {r.status_code}")
    try:
        items = r.json()
        print(json.dumps(items, ensure_ascii=False, indent=2))
    except:
        print(r.text[:500])

    # 5. 下载（如果作业存在）
    if hw_id:
        print(f"\n=== 5. 下载作业 PDF ({hw_id}) ===")
        r = requests.get(f"{BASE}/homework-gen/download/{hw_id}", headers=headers)
        print(f"下载: {r.status_code}")
        print(f"Content-Type: {r.headers.get('Content-Type')}")
        print(f"Content-Length: {r.headers.get('Content-Length')}")
        if r.status_code == 200:
            fname = f"test_hw_{hw_id}.pdf"
            with open(fname, "wb") as f:
                f.write(r.content)
            print(f"文件已保存: {fname} ({len(r.content)} bytes)")
        else:
            print(r.text[:300])

    print("\n=== 测试完成 ===")

if __name__ == "__main__":
    test_workflow()
