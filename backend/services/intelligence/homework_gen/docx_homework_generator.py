"""
基于DOCX批注的作业生成服务

功能：从带批注的作业文件中提取错误信息，一次性传给Kimi生成补救练习PDF
"""

from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
import uuid
import json
import io
import zipfile
import logging

router = APIRouter(prefix="/homework-from-docx", tags=["Homework from DOCX"])

logger = logging.getLogger(__name__)


# ==================== DOCX批注提取 ====================
def extract_comments_from_docx(content: bytes) -> List[Dict[str, Any]]:
    """从docx文件中提取批注信息"""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            if "word/comments.xml" not in zf.namelist():
                return []

            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}

            # 读取批注
            comments_root = __import__("xml.etree.ElementTree", fromlist=["ElementTree"]).fromstring(zf.read("word/comments.xml"))
            comments = {}
            for comment in comments_root.findall("w:comment", ns):
                cid = comment.attrib.get(f"{{{ns['w']}}}id")
                comment_text = "".join(t.text or "" for t in comment.findall(".//w:t", ns))
                comments[cid] = comment_text

            # 读取文档内容
            doc_root = __import__("xml.etree.ElementTree", fromlist=["ElementTree"]).fromstring(zf.read("word/document.xml"))

            records = []
            for para in doc_root.findall(".//w:p", ns):
                paragraph = "".join(t.text or "" for t in para.findall(".//w:t", ns)).strip()
                if not paragraph:
                    continue

                comment_starts = para.findall("w:commentRangeStart", ns)
                if not comment_starts:
                    continue

                for start_elem in comment_starts:
                    cid = start_elem.attrib.get(f"{{{ns['w']}}}id")
                    comment_text = comments.get(cid, "")
                    if comment_text:
                        records.append({
                            "paragraph": paragraph[:200] if len(paragraph) > 200 else paragraph,
                            "comment": comment_text,
                            "source": "docx_comment"
                        })

            return records
    except Exception as e:
        logger.error(f"提取批注失败: {e}")
        return []


# ==================== 批注过滤 ====================
import re

# 需要过滤的关键词模式（正则表达式）- 非课程知识点相关
FILTER_PATTERNS = [
    # 个人信息类
    r"学号", r"姓名", r"班级", r"座位号", r"未填写", r"缺失",
    r"未写", r"漏写", r"没写", r"没填", r"忘了写",
    r"第.{0,3}题", r"题号", r"得分", r"总分",
    r"日期", r"年.{0,2}月", r"班级名称",
    # 格式/排版类
    r"字体", r"字号", r"行距", r"对齐", r"缩进", r"排版",
    r"格式不对", r"格式错误", r"样式", r"颜色", r"加粗",
    r"标点", r"空格", r"首行缩进", r"段落",
    r"页眉", r"页脚", r"页码", r"页边距",
    # 拼写类
    r"拼写", r"错字", r"别字", r"写错了", r"写错",
    r"拼错了", r"字母.*错", r"少写", r"多写",
    # 其他非知识点类
    r"迟到", r"缺勤", r"作业未交", r"抄袭", r"雷同",
    r"态度", r"认真", r"潦草", r"工整",
    # 纯符号/无意义
    r"^[\s,.。;；:：!！?？]+$",  # 纯标点符号
    r"^[\d]+$",  # 纯数字
]

# 课程知识点关键词（用于判断是否保留）
COURSE_KEYWORDS = [
    # Excel相关
    r"函数", r"公式", r"单元格", r"引用", r"求和", r"条件",
    r"VLOOKUP", r"SUM", r"IF", r"MAX", r"MIN", r"AVERAGE",
    r"绝对引用", r"相对引用", r"混合引用", r"条件格式",
    r"数据透视", r"图表", r"筛选", r"排序",
    r"SUMIF", r"SUMIFS", r"COUNTIF", r"COUNTIFS",
    r"MATCH", r"INDEX", r"INDIRECT", r"OFFSET",
    r"日期.*函数", r"文本.*函数", r"逻辑.*函数",
    # Java相关
    r"类", r"对象", r"继承", r"多态", r"封装", r"接口",
    r"方法", r"变量", r"数据类型", r"循环", r"数组",
    r"异常", r"集合", r"泛型", r"lambda", r"stream",
    r"构造方法", r"getter", r"setter", r"private", r"public",
    # 通用
    r"概念", r"原理", r"应用", r"分析", r"设计", r"实现",
    r"算法", r"数据结构", r"逻辑", r"思路", r"步骤",
    r"错误", r"问题", r"不对", r"混淆", r"理解",
    r"掌握", r"巩固", r"区分", r"区别",
]


def _is_course_related(text: str) -> bool:
    """检查文本是否与课程知识点相关"""
    text_lower = text.lower()

    # 检查是否匹配课程关键词
    for keyword in COURSE_KEYWORDS:
        if re.search(keyword, text, re.IGNORECASE):
            return True

    return False


def _should_filter(text: str) -> tuple[bool, str]:
    """
    检查批注是否应该被过滤

    返回: (是否过滤, 过滤原因)
    """
    text_combined = f"{text.get('paragraph', '')} {text.get('comment', '')}"

    # 检查过滤模式
    for pattern in FILTER_PATTERNS:
        if re.search(pattern, text_combined):
            return True, pattern

    # 检查是否包含课程知识点（如果不包含则过滤）
    if not _is_course_related(text_combined):
        return True, "非课程知识点"

    return False, ""


def filter_comments(comments: List[Dict[str, Any]]) -> dict:
    """
    过滤非课程相关的批注

    返回结构:
    {
        "kept": [...],  # 保留的批注
        "filtered": [...],  # 被过滤的批注（含原因）
        "statistics": {
            "total": 数量,
            "kept_count": 保留数量,
            "filtered_count": 过滤数量,
            "filter_reasons": {原因: 数量, ...}
        }
    }
    """
    kept = []
    filtered = []
    filter_reasons = {}

    for comment in comments:
        should_filter, reason = _should_filter(comment)
        if should_filter:
            filtered.append({
                **comment,
                "filter_reason": reason
            })
            # 统计原因
            filter_reasons[reason] = filter_reasons.get(reason, 0) + 1
        else:
            kept.append(comment)

    return {
        "kept": kept,
        "filtered": filtered,
        "statistics": {
            "total": len(comments),
            "kept_count": len(kept),
            "filtered_count": len(filtered),
            "filter_reasons": filter_reasons
        }
    }


# ==================== 字体配置 ====================
chinese_font_registered = False
cjk_fallback_font_name = "Helvetica"

def _init_fonts():
    """初始化字体（延迟加载）"""
    global chinese_font_registered, cjk_fallback_font_name
    if chinese_font_registered:
        return

    try:
        import os
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.lib.fonts import addMapping

        font_paths = [
            "C:/Windows/Fonts/simsun.ttc",
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/simhei.ttf",
            "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        ]

        for font_path in font_paths:
            if os.path.exists(font_path):
                try:
                    pdfmetrics.registerFont(TTFont('ChineseFont', font_path))
                    if font_path.endswith('.ttc'):
                        try:
                            pdfmetrics.registerFont(TTFont('ChineseFontBold', font_path, 1))
                        except:
                            pass
                    addMapping('ChineseFont', 0, 0, 'ChineseFont')
                    addMapping('ChineseFont', 0, 1, 'ChineseFontBold' if os.path.exists(font_path) else 'ChineseFont')
                    chinese_font_registered = True
                    print(f"成功注册中文字体: {font_path}")
                    return
                except Exception as e:
                    print(f"字体注册失败: {e}")
                    continue

        # 尝试内置CJK字体
        try:
            from reportlab.pdfbase.cidfonts import UnicodeCIDFont
            pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
            cjk_fallback_font_name = "STSong-Light"
            print("使用内置CJK字体")
        except:
            pass
    except Exception as e:
        print(f"字体初始化失败: {e}")


# ==================== PDF生成 ====================
def generate_remedial_pdf(
    title: str,
    errors: List[Dict[str, Any]],
    questions: List[Dict],
    filename: str = "补救练习.pdf"
) -> bytes:
    """生成补救练习PDF"""
    _init_fonts()

    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import cm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        from reportlab.lib import colors
    except ImportError:
        raise ImportError("请安装 reportlab: pip install reportlab")

    buffer = io.BytesIO()

    font_name = 'ChineseFont' if chinese_font_registered else cjk_fallback_font_name

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2*cm, leftMargin=2*cm,
        topMargin=2*cm, bottomMargin=2*cm
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontName=font_name,
        fontSize=18,
        alignment=1,  # 居中
        spaceAfter=20
    )
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontName=font_name,
        fontSize=14,
        spaceAfter=10
    )
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontName=font_name,
        fontSize=11,
        leading=16,
        spaceAfter=8
    )
    code_style = ParagraphStyle(
        'CodeBlock',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=9,
        leading=14,
        spaceAfter=8
    )
    error_style = ParagraphStyle(
        'ErrorStyle',
        parent=styles['Normal'],
        fontName=font_name,
        fontSize=10,
        textColor=colors.red,
        leading=14,
        spaceAfter=6
    )
    question_style = ParagraphStyle(
        'QuestionStyle',
        parent=styles['Normal'],
        fontName=font_name,
        fontSize=11,
        leading=16,
        spaceAfter=12
    )

    story = []

    # 标题
    story.append(Paragraph(title, title_style))
    story.append(Spacer(1, 0.3*cm))

    # 错误分析部分
    if errors:
        story.append(Paragraph("一、作业中存在的问题", heading_style))
        for i, err in enumerate(errors[:10], 1):  # 最多显示10条
            comment = err.get("comment", "")
            # 提取批注中的问题描述（去掉"提示："和"建议："部分）
            problem = comment.split("→")[0].strip() if "→" in comment else comment[:100]
            story.append(Paragraph(f"{i}. {problem}", error_style))
        story.append(Spacer(1, 0.5*cm))

    # 补救练习部分
    story.append(Paragraph("二、补救练习", heading_style))
    for i, q in enumerate(questions, 1):
        q_type_map = {"choice": "选择题", "blank": "填空题", "coding": "编程题", "short_answer": "简答题"}
        q_type = q_type_map.get(q.get("type", ""), q.get("type", ""))
        story.append(Paragraph(f"<b>{i}. {q_type}</b> {q.get('question', '')}", question_style))

        # 选项（选择题）
        options = q.get("options", [])
        if options:
            for opt in options:
                story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;{opt}", normal_style))

        # 编程题提示
        if q.get("type") == "coding":
            story.append(Paragraph("&nbsp;&nbsp;&nbsp;&nbsp;请在下方作答：", normal_style))
            story.append(Spacer(1, 1.5*cm))

        story.append(Spacer(1, 0.3*cm))

    # 答案部分（可选）
    story.append(Spacer(1, 1*cm))
    story.append(Paragraph("参考答案", heading_style))
    for i, q in enumerate(questions, 1):
        answer = q.get("answer", "")
        if answer:
            # 编程题代码块用等宽字体渲染
            if q.get("type") == "coding":
                lines = answer.split('\n')
                in_code = False
                code_lines = []
                story.append(Paragraph(f"{i}. 编程题答案：", normal_style))
                for line in lines:
                    stripped = line.strip()
                    if stripped.startswith('```'):
                        if in_code:
                            for cl in code_lines:
                                story.append(Paragraph(cl, code_style))
                            code_lines = []
                            in_code = False
                        else:
                            in_code = True
                        continue
                    if in_code:
                        code_lines.append(line)
                    else:
                        story.append(Paragraph(line, normal_style))
                if in_code and code_lines:
                    for cl in code_lines:
                        story.append(Paragraph(cl, code_style))
            else:
                story.append(Paragraph(f"{i}. {answer}", normal_style))

    doc.build(story)
    return buffer.getvalue()


# ==================== Kimi API调用（禁用推理）====================
async def generate_questions_from_errors(errors: List[Dict], count: int = 5) -> List[Dict]:
    """根据错误信息生成补救练习，禁用推理加速生成"""
    from common.integration.kimi import kimi_client

    # 构建错误描述文本
    error_texts = []
    for i, err in enumerate(errors, 1):
        comment = err.get("comment", "")
        # 简化批注内容
        if "→" in comment:
            parts = comment.split("→")
            problem = parts[0].strip().replace("提示：", "")
            suggestion = parts[1].split("=>")[0].strip() if "=>" in parts[1] else parts[1].strip()
            error_texts.append(f"问题{i}: {problem}\n建议: {suggestion}")
        else:
            error_texts.append(f"问题{i}: {comment[:150]}")

    errors_context = "\n".join(error_texts)

    system_prompt = """你是一位专业的Excel教学教师，擅长根据学生的作业错误生成针对性的补救练习。

【输出格式要求 - 必须严格遵守】

你必须输出一个有效的JSON对象，其中questions数组包含选择题。格式如下：
{
  "questions": [
    {
      "type": "choice",
      "question": "在这里写题干（只写问题本身，不要写任何选项）",
      "options": ["A. 选项A的内容", "B. 选项B的内容", "C. 选项C的内容", "D. 选项D的内容"],
      "answer": "B",
      "explanation": "解析内容"
    }
  ]
}

【绝对禁止的错误格式】

❌ 错误1 - 选项混入题干：
{
  "question": "在Excel中录入分数'3/8'时，以下哪种操作能确保其正确显示为分数而非日期？A. 直接输入'3/8'后按Enter B. 先设置单元格格式为'分数'，再输入'3/8' C. 输入'3/8'（单引号开头）后按Enter D. 先输入'0 3/8'再按Enter",
  ...
}
原因：选项A/B/C/D出现在了question字段中！

❌ 错误2 - 题干包含选项标识：
{
  "question": "以下哪个是正确的做法？A. xxx B. xxx C. xxx D. xxx",
  ...
}

【正确格式示例】

✅ 正确格式：
{
  "question": "在Excel中录入分数'3/8'时，以下哪种操作能确保其正确显示为分数而非日期？",
  "options": ["A. 直接输入'3/8'后按Enter", "B. 先设置单元格格式为'分数'，再输入'3/8'", "C. 输入'3/8'（单引号开头）后按Enter", "D. 先输入'0 3/8'再按Enter"],
  "answer": "B",
  "explanation": "..."
}

【重要规则】

1. question字段只包含问题描述，结尾是问号，不能出现A. B. C. D.
2. options数组有4个元素，每个元素是完整的选项文本（包含字母前缀和内容）
3. answer字段是单个字母（A/B/C/D）
4. 不要在question中写"请选择"、"下列"、"以下"后直接跟选项
5. 选项要有区分度，不要有歧义
6. 生成3-5道选择题"""

    user_prompt = f"""学生作业中存在的错误如下：

{errors_context}

请根据这些错误，设计{count}道补救练习选择题，帮助学生巩固相关知识点。
每道题要：
1. 针对学生犯的错误类型
2. 考查相关知识点的正确理解
3. 选项要有区分度"""

    try:
        # 使用 kimi-k2.5 并禁用推理（thinking: disabled）
        result = await kimi_client.chat(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=1.0,
            max_tokens=8192,
            thinking={"type": "disabled"}  # 禁用推理，加速生成
        )

        if result.get("error"):
            logger.error(f"Kimi API错误: {result.get('error')}")
            return _get_fallback_questions(errors, count)

        raw_content = ""
        if "choices" in result and len(result["choices"]) > 0:
            raw_content = result["choices"][0]["message"]["content"]
        elif "content" in result:
            raw_content = result["content"]

        if not raw_content:
            return _get_fallback_questions(errors, count)

        # 解析JSON
        json_str = raw_content.strip()
        if json_str.startswith("```"):
            lines = json_str.split("\n")
            json_str = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])

        parsed = json.loads(json_str)
        questions = parsed.get("questions", [])

        # 校验并修复选项格式
        questions = _validate_and_fix_options(questions)

        return questions[:count]

    except json.JSONDecodeError as e:
        logger.error(f"JSON解析失败: {e}")
        return _get_fallback_questions(errors, count)
    except Exception as e:
        logger.error(f"生成失败: {e}")
        return _get_fallback_questions(errors, count)


def _validate_and_fix_options(questions: List[Dict]) -> List[Dict]:
    """
    校验并修复选项格式问题：
    1. 去除题干中的A/B/C/D选项内容（特别是题干末尾的完整选项）
    2. 修复"A. A. xxx"这种双字母问题
    3. 确保选项是有效内容（非占位符）
    """
    import re

    placeholder_patterns = [
        r'^a{1,3}$', r'^b{1,3}$', r'^c{1,3}$', r'^d{1,3}$',  # aa, bb, aaa 等
        r'^A{1,3}$', r'^B{1,3}$', r'^C{1,3}$', r'^D{1,3}$',
        r'^[abc]{1,3}$', r'^[ABCD]{1,3}$',
    ]

    def is_placeholder(text: str) -> bool:
        """检查是否是无意义的占位符"""
        text = text.strip().upper()
        for pattern in placeholder_patterns:
            if re.match(pattern, text):
                return True
        return False

    def clean_question(question_text: str) -> str:
        """清理题干：移除所有选项内容"""
        if not question_text:
            return question_text

        # 策略1：同一行中包含多个选项的情况（如 "题干？A. xxx B. xxx C. xxx D. xxx"）
        # 匹配模式：问号后跟选项列表，或者直接跟选项列表
        inline_options_pattern = r'([A-D])\.\s*[^A-D\n]{1,500}?\s+([A-D])\.\s*[^A-D\n]{1,500}?\s+([A-D])\.\s*[^A-D\n]{1,500}?\s+([A-D])\.\s*[^A-D\n]{1,500}?'
        
        # 找到所有选项在文本中的位置
        all_options = list(re.finditer(r'\b([A-D])\.\s*([^A-D\n]{1,500}?)(?=\s+[A-D]\.|\s*$)', question_text))
        
        if len(all_options) >= 4:
            # 有4个或更多选项，找到第一个选项的位置
            first_match = all_options[0]
            question_text = question_text[:first_match.start()].strip()
            # 清理末尾可能的残留（如问号后直接跟选项）
            question_text = re.sub(r'[？?]\s*[A-D]\.\s*$', '？', question_text)

        # 策略2：问号后面紧跟选项的情况（如 "题干？A. xxx B. xxx"）
        question_text = re.sub(r'[？?]\s*[A-D]\.\s*[^A-D]*[A-D]\.\s*[^A-D]*[A-D]\.\s*[^A-D]*[A-D]\.\s*[^A-D]*$', '？', question_text)

        # 策略3：按换行分割，处理多行选项
        lines = question_text.split('\n')
        cleaned_lines = []

        for line in lines:
            stripped = line.strip()
            # 如果行以 A./B./C./D. 开头，说明是选项行，移除
            if re.match(r'^[A-D]\.\s', stripped):
                continue
            # 如果行中包含完整的选项列表模式（4个选项），移除整行
            if re.search(r'[A-D]\.\s*\S+\s+[A-D]\.\s*\S+\s+[A-D]\.\s*\S+\s+[A-D]\.\s*\S+', stripped):
                continue
            cleaned_lines.append(line)

        question_text = '\n'.join(cleaned_lines)

        # 移除开头的重复前缀（如 "A. A. xxx"）
        question_text = re.sub(r'^\s*[A-D]\.\s*[A-D]\.\s*', '', question_text)

        # 移除中间的重复模式
        question_text = re.sub(r'\s+[A-D]\.\s*[A-D]\.\s*', ' ', question_text)

        # 移除末尾残留的选项模式（如 "A. B. C. D."）
        question_text = re.sub(r'\s*[A-D]\.\s*[A-D]\.\s*[A-D]\.\s*[A-D]\.\s*$', '', question_text)
        
        # 移除末尾的问号+选项模式
        question_text = re.sub(r'[？?]\s*[A-D]\.\s*[A-D]?\.?\s*', '？', question_text)

        return question_text.strip().rstrip('？').strip() + '？' if question_text.strip() else question_text

    def fix_option(option: str, expected_prefix: str) -> str:
        """修复单个选项：去除重复前缀"""
        option = option.strip()
        # 匹配 "A. A. xxx" 或 "A. xxx" 格式
        match = re.match(r'^([A-D])\.\s*(.+)$', option, re.IGNORECASE)
        if match:
            prefix = match.group(1).upper()
            content = match.group(2).strip()
            # 如果内容还是以字母开头，可能是双字母问题，继续清理
            if re.match(r'^[A-D]\.\s', content, re.IGNORECASE):
                content = re.sub(r'^[A-D]\.\s*', '', content, flags=re.IGNORECASE)
            return f"{prefix}. {content}"
        return option

    def extract_options_from_question(question_text: str, options: list) -> tuple[str, list]:
        """
        如果选项不完整或题干仍包含选项，尝试从题干中提取选项
        返回：(清理后的题干, 提取的选项列表)
        """
        # 检查是否需要从题干中提取选项
        need_extract = len(options) < 4
        
        if not need_extract:
            # 也检查题干是否仍包含选项
            option_markers = re.findall(r'\b[A-D]\.\s', question_text)
            if len(option_markers) >= 4:
                need_extract = True
        
        if not need_extract:
            return question_text, options
        
        # 从题干中提取选项
        # 匹配模式：A. 内容 B. 内容 C. 内容 D. 内容
        pattern = r'\b([A-D])\.\s*([^A-D\n]{1,500}?)(?=\s+[A-D]\.|$)'
        matches = re.findall(pattern, question_text)
        
        if len(matches) >= 4:
            extracted = []
            for prefix, content in matches[:4]:
                content = content.strip()
                if content:
                    extracted.append(f"{prefix}. {content}")
            
            if len(extracted) == 4:
                # 找到了4个选项，清理题干
                # 找到第一个选项的位置
                first_match = re.search(r'\b[A-D]\.\s', question_text)
                if first_match:
                    question_text = question_text[:first_match.start()].strip()
                    # 确保结尾是问号
                    if question_text and not question_text.rstrip().endswith('？') and not question_text.rstrip().endswith('?'):
                        question_text = question_text + '？'
                
                return question_text, extracted
        
        return question_text, options

    fixed_questions = []
    for q in questions:
        if q.get("type") != "choice":
            fixed_questions.append(q)
            continue

        # 0. 尝试从题干中提取选项（如果选项不完整）
        options = q.get("options", [])
        if isinstance(options, list):
            question_text = q.get("question", "")
            question_text, options = extract_options_from_question(question_text, options)
            q["question"] = question_text

        # 1. 清理题干
        if "question" in q:
            q["question"] = clean_question(q["question"])

        # 2. 修复选项
        options = q.get("options", [])
        if isinstance(options, list):
            fixed_options = []
            prefixes = ["A", "B", "C", "D"]

            for i, opt in enumerate(options):
                if not isinstance(opt, str):
                    opt = str(opt)

                # 检查是否是占位符
                if is_placeholder(opt):
                    # 替换为有效内容（这里用通用描述）
                    opt = f"{prefixes[i]}. 选项内容{i+1}"

                # 修复双字母问题
                opt = fix_option(opt, prefixes[i])

                # 确保有前缀
                if not re.match(r'^[A-D]\.\s', opt, re.IGNORECASE):
                    opt = f"{prefixes[i]}. {opt}"

                fixed_options.append(opt)

            q["options"] = fixed_options

        # 计算难度评分
        from services.intelligence.exercise.difficulty_scorer import evaluate_difficulty
        difficulty_result = evaluate_difficulty(
            question_text=q.get("question", ""),
            options=q.get("options"),
            question_type=q.get("type", "choice")
        )
        q["difficulty_score"] = difficulty_result

        fixed_questions.append(q)

    return fixed_questions


def _get_fallback_questions(errors: List[Dict], count: int) -> List[Dict]:
    """生成兜底题目（当Kimi调用失败时使用）"""
    # 根据错误类型生成基础练习题
    templates = [
        {
            "type": "choice",
            "question": "在Excel中，条件格式的阈值设置需要注意什么？",
            "options": ["A. 阈值可以随意设置", "B. 阈值必须严格按照题目要求设置", "C. 阈值越大越好", "D. 阈值设置无关紧要"],
            "answer": "B",
            "explanation": "条件格式的阈值必须严格按照题目要求设置，否则会导致判定结果错误。"
        },
        {
            "type": "choice",
            "question": "在Excel中录入分数（如2/3）时，应该如何操作？",
            "options": ["A. 直接输入2/3即可", "B. 先设置单元格为分数格式，再输入2/3", "C. 输入时加引号", "D. 用空格分隔"],
            "answer": "B",
            "explanation": "直接输入2/3会被Excel识别为日期，需要先设置单元格格式为分数。"
        },
        {
            "type": "choice",
            "question": "SUM函数和数组公式的区别是什么？",
            "options": ["A. 没有任何区别", "B. 数组公式需要按Ctrl+Shift+Enter确认", "C. SUM函数更强大", "D. 数组公式已过时"],
            "answer": "B",
            "explanation": "数组公式需要按Ctrl+Shift+Enter组合键确认，普通SUM函数则不需要。"
        },
        {
            "type": "choice",
            "question": "在Excel中，RANK和RANK.EQ函数的区别是？",
            "options": ["A. 完全相同", "B. RANK.EQ是RANK的等效版本，处理并列情况方式相同", "C. RANK.EQ处理并列情况更规范", "D. RANK.EQ已被弃用"],
            "answer": "C",
            "explanation": "RANK.EQ在处理并列排名时更规范，建议使用RANK.EQ替代RANK。"
        },
        {
            "type": "choice",
            "question": "高级筛选中，多条件AND逻辑应该如何设置？",
            "options": ["A. 条件纵向堆叠在同一列", "B. 条件横向排列在同一行", "C. 条件随意放置", "D. 只需要一个条件"],
            "answer": "B",
            "explanation": "AND条件在同一行表示同时满足，OR条件纵向排列。"
        }
    ]
    return templates[:count]


# ==================== API端点 ====================
class HomeworkGenFromDocxRequest(BaseModel):
    count: int = 5
    difficulty: str = "medium"


@router.post("/generate")
async def generate_homework_from_docx(
    file: UploadFile = File(...),
    count: int = Form(5),
    difficulty: str = Form("medium")
):
    """
    从DOCX批注生成补救练习PDF

    流程：
    1. 解析DOCX批注
    2. 提取错误信息
    3. 传给Kimi生成补救练习（禁用推理）
    4. 生成PDF返回
    """
    # 读取文件
    try:
        content = await file.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"读取文件失败: {str(e)}")

    if not content:
        raise HTTPException(status_code=400, detail="文件内容为空")

    # 提取批注
    errors = extract_comments_from_docx(content)

    if not errors:
        raise HTTPException(
            status_code=400,
            detail="未能从文件中提取到批注信息，请确保文件包含批注"
        )

    # 过滤非课程相关的批注
    filter_result = filter_comments(errors)
    errors = filter_result["kept"]

    if not errors:
        raise HTTPException(
            status_code=400,
            detail=f"批注已过滤，但没有找到课程相关的批注（{filter_result['statistics']['filtered_count']}条非课程批注已忽略）"
        )

    logger.info(f"从 {file.filename} 提取到 {filter_result['statistics']['total']} 条批注，过滤后保留 {filter_result['statistics']['kept_count']} 条")

    # 生成补救练习
    questions = await generate_questions_from_errors(errors, count)

    if not questions:
        raise HTTPException(status_code=500, detail="生成练习失败，请重试")

    # 生成PDF
    title = f"补救练习 - {datetime.now().strftime('%Y-%m-%d')}"
    pdf_bytes = generate_remedial_pdf(
        title=title,
        errors=errors,
        questions=questions,
        filename=f"补救练习_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf"
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{title}.pdf"
        }
    )


@router.post("/generate-json")
async def generate_homework_json(
    file: UploadFile = File(...),
    count: int = Form(5),
    difficulty: str = Form("medium")
):
    """
    从DOCX批注生成补救练习（JSON格式）

    返回JSON而非PDF，便于前端展示
    """
    try:
        content = await file.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"读取文件失败: {str(e)}")

    if not content:
        raise HTTPException(status_code=400, detail="文件内容为空")

    errors = extract_comments_from_docx(content)

    if not errors:
        return {
            "code": 400,
            "message": "未能从文件中提取到批注信息",
            "data": None
        }

    # 过滤非课程相关的批注
    filter_result = filter_comments(errors)

    if not filter_result["kept"]:
        return {
            "code": 400,
            "message": f"批注已过滤，但没有找到课程相关的批注（{filter_result['statistics']['filtered_count']}条非课程批注已忽略）",
            "data": {
                "total": filter_result["statistics"]["total"],
                "kept_count": 0,
                "filtered_count": filter_result["statistics"]["filtered_count"],
                "filter_reasons": filter_result["statistics"]["filter_reasons"]
            }
        }

    questions = await generate_questions_from_errors(filter_result["kept"], count)

    return {
        "code": 200,
        "message": "success",
        "data": {
            "filename": file.filename,
            "errors_count": filter_result["statistics"]["kept_count"],
            "errors_total": filter_result["statistics"]["total"],
            "errors_filtered": filter_result["statistics"]["filtered_count"],
            "filter_reasons": filter_result["statistics"]["filter_reasons"],
            "errors": [
                {
                    "comment": e.get("comment", "")[:200],
                    "source": e.get("paragraph", "")[:100]
                }
                for e in filter_result["kept"]
            ],
            "questions": questions,
            "total": len(questions)
        }
    }
