from services.knowledge.graph.workspace_builder import build_graph_workspace


def test_build_graph_workspace_focuses_on_weak_point_and_builds_domains():
    knowledge_points = [
        {
            "point_id": "p1",
            "name": "Python基础",
            "parent_id": None,
            "level": 1,
            "course_id": "Python",
            "description": "变量、输入输出与基础语法",
        },
        {
            "point_id": "p2",
            "name": "控制流",
            "parent_id": "p1",
            "level": 2,
            "course_id": "Python",
            "description": "条件与循环",
        },
        {
            "point_id": "p3",
            "name": "循环控制",
            "parent_id": "p2",
            "level": 3,
            "course_id": "Python",
            "description": "for 与 while",
        },
        {
            "point_id": "j1",
            "name": "面向对象",
            "parent_id": None,
            "level": 1,
            "course_id": "Java",
            "description": "类与对象",
        },
    ]

    weak_points = [
        {"knowledge_point": "循环控制", "issue_count": 3, "latest_source": "最近一次作业批改"},
    ]

    graph_steps = [
        {"title": "巩固 Python基础", "description": "先回看基础语法"},
        {"title": "巩固 控制流", "description": "梳理条件与循环"},
        {"title": "突破 循环控制", "description": "完成循环专项练习"},
    ]

    workspace = build_graph_workspace(
        knowledge_points,
        weak_points=weak_points,
        graph_steps=graph_steps,
    )

    assert workspace["stats"]["total_nodes"] == 4
    assert workspace["stats"]["total_edges"] == 2
    assert workspace["focus_node"]["label"] == "循环控制"
    assert workspace["focus_node"]["priority"] == 3
    assert workspace["domains"][0]["name"] == "Python"
    assert workspace["domains"][0]["count"] == 3
    assert workspace["learning_paths"][0]["title"] == "巩固 Python基础"
    assert "循环控制" in workspace["insights"][0]["description"]


def test_build_graph_workspace_marks_prerequisites_and_successors():
    knowledge_points = [
        {"point_id": "a", "name": "数据结构基础", "parent_id": None, "level": 1, "course_id": "算法"},
        {"point_id": "b", "name": "树", "parent_id": "a", "level": 2, "course_id": "算法"},
        {"point_id": "c", "name": "二叉树遍历", "parent_id": "b", "level": 3, "course_id": "算法"},
    ]

    workspace = build_graph_workspace(knowledge_points)
    focus = workspace["focus_node"]

    assert focus["label"] == "数据结构基础"
    target = next(node for node in workspace["nodes"] if node["label"] == "二叉树遍历")
    assert target["prerequisites"] == ["数据结构基础", "树"]
    tree = next(node for node in workspace["nodes"] if node["label"] == "树")
    assert tree["successors"] == ["二叉树遍历"]
