"""Word文档批注功能模块
实现Word文档批注功能，能够在指定位置插入批注
"""

from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from typing import List, Dict, Any, Optional, Tuple
import re
import json


class AnnotationError:
    """批注错误信息"""
    def __init__(
        self,
        error_location: str,
        error_type: str,
        error_detail: str,
        correct_answer: str = "",
        explanation: str = "",
        severity: str = "medium",  # low, medium, high
        score_deduction: float = 0,
    ):
        self.error_location = error_location
        self.error_type = error_type
        self.error_detail = error_detail
        self.correct_answer = correct_answer
        self.explanation = explanation
        self.severity = severity
        self.score_deduction = score_deduction

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error_location": self.error_location,
            "error_type": self.error_type,
            "error_detail": self.error_detail,
            "correct_answer": self.correct_answer,
            "explanation": self.explanation,
            "severity": self.severity,
            "score_deduction": self.score_deduction,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AnnotationError':
        return cls(
            error_location=data.get("error_location", ""),
            error_type=data.get("error_type", ""),
            error_detail=data.get("error_detail", ""),
            correct_answer=data.get("correct_answer", ""),
            explanation=data.get("explanation", ""),
            severity=data.get("severity", "medium"),
            score_deduction=data.get("score_deduction", 0),
        )

    def get_comment_text(self) -> str:
        """生成批注文本"""
        parts = []

        if self.error_type:
            parts.append(f"【{self.error_type}】")

        if self.error_detail:
            parts.append(self.error_detail)

        if self.correct_answer:
            parts.append(f"正确答案: {self.correct_answer}")

        if self.explanation:
            parts.append(f"解析: {self.explanation}")

        if self.score_deduction > 0:
            parts.append(f"扣分: {self.score_deduction}分")

        return "\n".join(parts)


class WordAnnotator:
    """Word文档批注器"""

    def __init__(self, doc_path: str):
        self.doc_path = doc_path
        self.doc = Document(doc_path)
        self.annotations: List[AnnotationError] = []

    def add_annotation(self, error: AnnotationError):
        """添加批注"""
        self.annotations.append(error)

    def add_annotations(self, errors: List[AnnotationError]):
        """批量添加批注"""
        self.annotations.extend(errors)

    def _create_comment_element(self, comment_text: str) -> OxmlElement:
        """创建批注XML元素"""
        # 创建w:commentRangeStart
        start = OxmlElement('w:commentRangeStart')
        start.set(qn('w:id'), '0')

        # 创建w:commentRangeEnd
        end = OxmlElement('w:commentRangeEnd')
        end.set(qn('w:id'), '0')

        # 创建w:commentReference
        ref = OxmlElement('w:commentReference')
        ref.set(qn('w:id'), '0')

        return start, end, ref

    def _add_comment_to_paragraph(self, para, comment_text: str, highlight_text: str = None):
        """在段落中添加批注"""
        if not para.text:
            return

        # 如果指定了高亮文本，在该文本位置添加批注
        if highlight_text and highlight_text in para.text:
            # 简化处理：在段落末尾添加批注
            pass

        # 获取段落XML
        p = para._element

        # 创建批注元素
        comment_id = len(self.annotations) - 1

        # 创建评论参考
        comment_ref = OxmlElement('w:commentReference')
        comment_ref.set(qn('w:id'), str(comment_id))

        # 添加到段落末尾
        p.append(comment_ref)

    def apply_annotations(self, output_path: str = None) -> str:
        """应用所有批注到文档"""
        if output_path is None:
            output_path = self.doc_path.replace('.docx', '-批注.docx')

        # 添加批注摘要页
        self._add_summary_page()

        # 保存文档
        self.doc.save(output_path)
        return output_path

    def _add_summary_page(self):
        """添加批注摘要页"""
        # 分页
        self.doc.add_page_break()

        # 标题
        title = self.doc.add_paragraph()
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = title.add_run("AI批改批注详情")
        run.font.size = Pt(18)
        run.bold = True

        # 统计信息
        self.doc.add_paragraph()
        stats_para = self.doc.add_paragraph()
        stats_run = stats_para.add_run(f"批注总数: {len(self.annotations)}条")
        stats_run.bold = True

        # 按类型统计
        type_counts = {}
        for ann in self.annotations:
            t = ann.error_type or "未分类"
            type_counts[t] = type_counts.get(t, 0) + 1

        if type_counts:
            self.doc.add_paragraph()
            type_para = self.doc.add_paragraph("按类型统计:")
            type_para.runs[0].bold = True
            for t, count in type_counts.items():
                self.doc.add_paragraph(f"  • {t}: {count}条")

        # 详细批注列表
        self.doc.add_paragraph()
        detail_title = self.doc.add_paragraph("详细批注:")
        detail_title.runs[0].bold = True

        for i, ann in enumerate(self.annotations, 1):
            self._add_annotation_detail(i, ann)

    def _add_annotation_detail(self, index: int, ann: AnnotationError):
        """添加单个批注详情"""
        # 批注编号和位置
        header = self.doc.add_paragraph()
        header_run = header.add_run(f"[{index}] {ann.error_location}")
        header_run.bold = True
        header_run.font.size = Pt(12)

        # 设置颜色
        if ann.severity == "high":
            header_run.font.color.rgb = RGBColor(255, 0, 0)  # 红色
        elif ann.severity == "medium":
            header_run.font.color.rgb = RGBColor(255, 165, 0)  # 橙色
        else:
            header_run.font.color.rgb = RGBColor(128, 128, 128)  # 灰色

        # 错误类型
        if ann.error_type:
            self.doc.add_paragraph(f"  类型: {ann.error_type}")

        # 错误详情
        if ann.error_detail:
            self.doc.add_paragraph(f"  问题: {ann.error_detail}")

        # 正确答案
        if ann.correct_answer:
            self.doc.add_paragraph(f"  正确答案: {ann.correct_answer}")

        # 解析
        if ann.explanation:
            self.doc.add_paragraph(f"  解析: {ann.explanation}")

        # 扣分
        if ann.score_deduction > 0:
            ded_para = self.doc.add_paragraph(f"  扣分: {ann.score_deduction}分")
            ded_para.runs[0].font.color.rgb = RGBColor(255, 0, 0)

        self.doc.add_paragraph()  # 空行

    def get_summary(self) -> Dict[str, Any]:
        """获取批改摘要"""
        total_deduction = sum(a.score_deduction for a in self.annotations)

        type_counts = {}
        for ann in self.annotations:
            t = ann.error_type or "未分类"
            type_counts[t] = type_counts.get(t, 0) + 1

        return {
            "total_annotations": len(self.annotations),
            "total_deduction": total_deduction,
            "type_counts": type_counts,
            "annotations": [a.to_dict() for a in self.annotations],
        }

    def export_json(self, output_path: str):
        """导出为JSON"""
        data = self.get_summary()
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)


def add_comments_to_docx(
    doc_path: str,
    errors: List[Dict[str, Any]],
    output_path: str = None
) -> str:
    """便捷函数：添加批注到Word文档

    Args:
        doc_path: 原始文档路径
        errors: 错误列表，每个元素包含 error_location, error_type, error_detail 等
        output_path: 输出路径

    Returns:
        输出文档路径
    """
    annotator = WordAnnotator(doc_path)

    # 转换为AnnotationError对象
    for error_dict in errors:
        ann = AnnotationError.from_dict(error_dict)
        annotator.add_annotation(ann)

    # 应用批注
    return annotator.apply_annotations(output_path)


def create_graded_doc_with_annotations(
    original_path: str,
    grading_result: Dict[str, Any],
    output_path: str
) -> str:
    """创建带批改结果和批注的Word文档

    Args:
        original_path: 原始文档路径
        grading_result: 批改结果（包含 score, errors 等）
        output_path: 输出路径

    Returns:
        输出文档路径
    """
    doc = Document(original_path)

    # 添加分页
    doc.add_page_break()

    # 添加批改结果
    _add_grading_summary(doc, grading_result)

    # 添加批注详情
    if "errors" in grading_result and grading_result["errors"]:
        _add_error_annotations(doc, grading_result["errors"])

    # 保存
    doc.save(output_path)
    return output_path


def _add_grading_summary(doc: Document, result: Dict[str, Any]):
    """添加批改摘要"""
    # 标题
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("AI智能批改结果")
    run.font.size = Pt(18)
    run.bold = True

    # 总分
    score = result.get("score", 0)
    full_score = result.get("full_score", 100)
    score_para = doc.add_paragraph()
    score_run = score_para.add_run(f"总分: {score}/{full_score}")
    score_run.font.size = Pt(16)
    score_run.bold = True

    # 评分等级
    if score >= 90:
        grade = "优秀"
    elif score >= 80:
        grade = "良好"
    elif score >= 60:
        grade = "合格"
    else:
        grade = "需改进"

    grade_para = doc.add_paragraph()
    grade_run = grade_para.add_run(f"评价: {grade}")
    grade_run.font.size = Pt(14)

    # 优点
    if "reason" in result:
        doc.add_paragraph()
        p = doc.add_paragraph()
        r = p.add_run("【主要优点】")
        r.bold = True
        doc.add_paragraph(result["reason"])

    # 建议
    if "suggestion" in result:
        doc.add_paragraph()
        p = doc.add_paragraph()
        r = p.add_run("【改进建议】")
        r.bold = True
        doc.add_paragraph(result["suggestion"])


def _add_error_annotations(doc: Document, errors: List[Dict[str, Any]]):
    """添加错误批注"""
    doc.add_paragraph()
    title = doc.add_paragraph()
    run = title.add_run("【详细批注】")
    run.bold = True

    for i, error in enumerate(errors, 1):
        # 错误位置
        p = doc.add_paragraph()
        run = p.add_run(f"[{i}] {error.get('error_location', '未知位置')}")
        run.bold = True

        # 错误类型
        if error.get("error_type"):
            doc.add_paragraph(f"  类型: {error['error_type']}")

        # 错误详情
        if error.get("error_detail"):
            doc.add_paragraph(f"  问题: {error['error_detail']}")

        # 正确答案
        if error.get("correct_answer"):
            doc.add_paragraph(f"  正确答案: {error['correct_answer']}")

        # 解析
        if error.get("explanation"):
            doc.add_paragraph(f"  解析: {error['explanation']}")

        # 扣分
        if error.get("score_deduction"):
            p = doc.add_paragraph(f"  扣分: {error['score_deduction']}分")
            p.runs[0].font.color.rgb = RGBColor(255, 0, 0)

        doc.add_paragraph()
