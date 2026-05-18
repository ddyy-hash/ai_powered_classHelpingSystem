"""
导入真实 Java OOP 批改记录到 homework_reviews 表
学生 test_student_001，5次作业，覆盖继承/多态/封装/接口/异常处理/集合框架薄弱点
"""
import psycopg2
import json
import uuid
from datetime import datetime, timedelta

conn = psycopg2.connect(
    host="localhost", port=5432,
    user="postgres", password="postgres",
    dbname="edu_platform", client_encoding="UTF8"
)
cur = conn.cursor()

STUDENT_ID = "test_student_001"
COURSE = "面向对象程序设计（Java）"
BASE_TIME = datetime(2026, 3, 1, 9, 0, 0)

reviews = [
    # 第1次：继承与封装 — 问题较多
    {
        "review_id": "hw_review_java_001",
        "homework_id": "hw_java_001",
        "score": 62.0, "total_score": 100.0,
        "original_filename": "hw01_inheritance.java",
        "graded_filename": "hw01_graded.pdf",
        "issue_count": 4,
        "issues": [
            {
                "question_number": "1", "type": "继承使用错误", "severity": "严重",
                "description": "子类构造器未调用 super()，导致父类属性未初始化",
                "suggestion": "在子类构造器第一行显式调用 super() 或 super(args)"
            },
            {
                "question_number": "2", "type": "封装违反", "severity": "中等",
                "description": "直接将类字段设为 public，破坏封装性",
                "suggestion": "将字段改为 private，通过 getter/setter 暴露"
            },
            {
                "question_number": "3", "type": "继承层次混乱", "severity": "中等",
                "description": "错误使用多层继承导致菱形问题，Java 不支持多重继承",
                "suggestion": "改用接口实现多重行为，继承只保留单一父类"
            },
            {
                "question_number": "4", "type": "访问修饰符错误", "severity": "轻微",
                "description": "protected 方法在子类中被错误地降低为 private",
                "suggestion": "子类重写时访问权限只能扩大不能缩小"
            },
        ],
        "grading_time": BASE_TIME,
    },
    # 第2次：多态与接口
    {
        "review_id": "hw_review_java_002",
        "homework_id": "hw_java_002",
        "score": 70.0, "total_score": 100.0,
        "original_filename": "hw02_polymorphism.java",
        "graded_filename": "hw02_graded.pdf",
        "issue_count": 3,
        "issues": [
            {
                "question_number": "1", "type": "多态理解错误", "severity": "严重",
                "description": "将父类引用强制转型为子类时未检查 instanceof，产生 ClassCastException",
                "suggestion": "在强制转型前使用 instanceof 检查，或使用多态方法避免转型"
            },
            {
                "question_number": "2", "type": "方法重写错误", "severity": "中等",
                "description": "重写方法时漏写 @Override 注解，且返回类型不协变",
                "suggestion": "添加 @Override 注解让编译器检查，返回类型可使用协变返回类型"
            },
            {
                "question_number": "3", "type": "接口实现不完整", "severity": "中等",
                "description": "implements Comparable 但未实现 compareTo() 方法",
                "suggestion": "实现接口必须实现所有抽象方法，否则类需声明为 abstract"
            },
        ],
        "grading_time": BASE_TIME + timedelta(days=7),
    },
    # 第3次：异常处理 — 最薄弱
    {
        "review_id": "hw_review_java_003",
        "homework_id": "hw_java_003",
        "score": 55.0, "total_score": 100.0,
        "original_filename": "hw03_exception.java",
        "graded_filename": "hw03_graded.pdf",
        "issue_count": 5,
        "issues": [
            {
                "question_number": "1", "type": "异常捕获过宽", "severity": "严重",
                "description": "使用 catch(Exception e) 捕获所有异常，掩盖真实错误类型",
                "suggestion": "按异常类型从细到粗捕获，优先捕获具体子类异常"
            },
            {
                "question_number": "2", "type": "异常处理为空", "severity": "严重",
                "description": "catch 块为空，吞掉异常不做任何处理",
                "suggestion": "至少打印堆栈信息或重新抛出，不允许空 catch 块"
            },
            {
                "question_number": "3", "type": "finally 误用", "severity": "中等",
                "description": "finally 块中有 return 语句，会覆盖 try 中的 return",
                "suggestion": "finally 块只做清理工作，不要有 return 或 throw"
            },
            {
                "question_number": "4", "type": "受检异常未处理", "severity": "中等",
                "description": "调用 throws IOException 的方法但未 catch 也未声明 throws",
                "suggestion": "调用受检异常方法必须 try-catch 或在方法签名 throws"
            },
            {
                "question_number": "5", "type": "自定义异常缺失", "severity": "轻微",
                "description": "业务逻辑异常直接用 RuntimeException 而非自定义异常类",
                "suggestion": "定义继承 Exception 的业务异常类，提高代码可读性"
            },
        ],
        "grading_time": BASE_TIME + timedelta(days=14),
    },
    # 第4次：集合框架 — 有进步
    {
        "review_id": "hw_review_java_004",
        "homework_id": "hw_java_004",
        "score": 75.0, "total_score": 100.0,
        "original_filename": "hw04_collections.java",
        "graded_filename": "hw04_graded.pdf",
        "issue_count": 2,
        "issues": [
            {
                "question_number": "1", "type": "集合选型不当", "severity": "中等",
                "description": "需要去重时使用 ArrayList 而非 HashSet/LinkedHashSet",
                "suggestion": "需要唯一性保证时使用 Set 实现类，有序去重用 LinkedHashSet"
            },
            {
                "question_number": "2", "type": "泛型使用错误", "severity": "轻微",
                "description": "使用原始类型 List 而非泛型 List<String>，产生 unchecked 警告",
                "suggestion": "始终使用泛型集合，避免类型转换和运行时 ClassCastException"
            },
        ],
        "grading_time": BASE_TIME + timedelta(days=21),
    },
    # 第5次：继承（持续薄弱点）
    {
        "review_id": "hw_review_java_005",
        "homework_id": "hw_java_005",
        "score": 68.0, "total_score": 100.0,
        "original_filename": "hw05_inheritance2.java",
        "graded_filename": "hw05_graded.pdf",
        "issue_count": 3,
        "issues": [
            {
                "question_number": "1", "type": "继承使用错误", "severity": "严重",
                "description": "子类重写 equals() 但未同步重写 hashCode()，违反合约",
                "suggestion": "重写 equals() 必须同步重写 hashCode()，保持一致性"
            },
            {
                "question_number": "2", "type": "多态理解错误", "severity": "中等",
                "description": "静态方法不参与多态，子类重写静态方法实为隐藏，混淆运行时行为",
                "suggestion": "静态方法不要试图重写，动态分派只适用于实例方法"
            },
            {
                "question_number": "3", "type": "封装违反", "severity": "轻微",
                "description": "通过 public 字段暴露可变集合，外部可随意修改",
                "suggestion": "返回集合的防御性拷贝，或返回不可变视图 Collections.unmodifiableList()"
            },
        ],
        "grading_time": BASE_TIME + timedelta(days=28),
    },
]

inserted = 0
for rev in reviews:
    issues_json = json.dumps(rev["issues"], ensure_ascii=False)
    try:
        cur.execute(
            """
            INSERT INTO homework_reviews
              (id, review_id, homework_id, student_id,
               original_filename, graded_filename,
               score, total_score, grading_status,
               course, issue_count, issues_json,
               grading_time, created_at, updated_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (review_id) DO UPDATE SET
              score=EXCLUDED.score,
              issue_count=EXCLUDED.issue_count,
              issues_json=EXCLUDED.issues_json,
              updated_at=NOW()
            """,
            (
                str(uuid.uuid4()),
                rev["review_id"], rev["homework_id"], STUDENT_ID,
                rev["original_filename"], rev["graded_filename"],
                rev["score"], rev["total_score"], "completed",
                COURSE, rev["issue_count"], issues_json,
                rev["grading_time"], rev["grading_time"], rev["grading_time"],
            ),
        )
        inserted += 1
        print(f"  [OK] {rev['review_id']}  score={rev['score']}  issues={rev['issue_count']}")
    except Exception as e:
        print(f"  [ERR] {rev['review_id']}: {e}")

conn.commit()
print(f"\nDone: {inserted}/{len(reviews)} reviews inserted for student_id={STUDENT_ID}")
conn.close()
