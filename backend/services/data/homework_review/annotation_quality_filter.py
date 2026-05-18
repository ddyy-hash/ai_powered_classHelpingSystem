"""Qwen作业批注内容过滤器 - 审查并过滤不合理的批注（Word XML Comments）"""

import json
import re
from typing import List, Dict, Any, Optional
from io import BytesIO
from docx import Document
from lxml import etree
from common.integration.qwen_client import QwenClient

# ==================== Qwen批注审查提示词 ====================

QWEN_ANNOTATION_REVIEW_SYSTEM_PROMPT = """你是通义千问，一位专业的作业批注质量审核专家。

## 核心任务
审查AI自动生成的作业批注，判断批注是否合理、准确，并识别明显错误的批注。

## 审核原则
1. **准确性**: 批注内容是否正确反映了学生的作答情况
2. **合理性**: 批注的打分和评价是否合理
3. **一致性**: 批注与参考答案是否一致
4. **明确性**: 批注是否给出了清晰的反馈

## ⚠️ 实验报告特殊规则
**以下情况必须标记为invalid（无效批注）：**

1. **实验报告不需要心得体会**
   - 如果批注内容是关于"心得体会"、"实验总结"、"感想"、"反思"等内容
   - 或者批注要求学生补充心得体会、实验总结等
   - → 这些都是**误判**，实验报告不需要这些内容，标记为invalid

2. **实验日期不能批注为"未来时间"**
   - 如果批注内容批评学生填写的实验日期是"未来时间"、"尚未到来的时间"
   - 或者批注认为实验日期不合理（因为日期在未来）
   - → 这是**误判**，学生可能提前写报告或日期填写有误，不应作为错误批注，标记为invalid

3. **思考题不需要抄题**
   - 如果批注内容是批评学生"未抄题"、"未完整抄写题目"
   - 或者要求学生"完整抄写题目原文"
   - → 这是**过度要求**，实验报告/作业通常只要求回答问题，不要求抄题，标记为invalid

## 输出格式
返回JSON数组，每个批注对应一个审核结果：
[
  {
    "annotation_id": "批注ID",
    "valid": true/false,  // 批注是否有效
    "reason": "审核理由",
    "new_content": "修正后的批注内容（仅当valid=true但内容有误时填写，否则为空字符串）"
  }
]
"""


def build_annotation_review_prompt(annotations: list, reference_answer: str = "") -> str:
    """构建批注审查提示词"""
    annotations_text = "\n\n".join([
        f"""批注{idx+1} (ID: {ann.get('annotation_id', idx)}):
- 批注者: {ann.get('author', 'Unknown')}
- 批注内容: {ann.get('content', '')}
- 相关文本: {ann.get('related_text', '')}"""
        for idx, ann in enumerate(annotations)
    ])
    
    reference_section = f"\n## 参考答案\n{reference_answer}\n" if reference_answer else ""
    
    return f"""请审查以下AI生成的作业批注，判断每个批注是否合理：

{reference_section}
## AI批注列表
{annotations_text}

## 审核要求
1. 检查批注内容是否与学生作答和参考答案一致
2. 识别明显错误的批注（如：将正确答案判为错误、打分不合理等）
3. 对于错误的批注，标记为invalid并说明理由
4. **如果批注部分正确但有错误信息**，标记为valid但填写`new_content`字段提供修正后的内容

## 输出格式
请只返回JSON数组，格式如下：
[
  {{"annotation_id": 0, "valid": true/false, "reason": "审核理由", "new_content": "修正后的批注内容（仅当valid=true但内容有误时填写，否则为空字符串）"}}
]
"""


def extract_annotations_from_docx_content(docx_bytes: bytes) -> list:
    """从docx字节中提取所有XML Comments批注"""
    from zipfile import ZipFile
    
    annotations = []
    
    try:
        # 解压docx查找comments.xml
        with ZipFile(BytesIO(docx_bytes)) as zip_file:
            if 'word/comments.xml' not in zip_file.namelist():
                return annotations
            
            comments_xml = zip_file.read('word/comments.xml')
            xml = etree.fromstring(comments_xml)
            
            nsmap = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
            comments = xml.findall('.//w:comment', nsmap)
            
            for comment in comments:
                comment_id = comment.get('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}id')
                author = comment.get('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}author', 'Unknown')
                
                # 提取批注文本
                text_elements = comment.findall('.//w:t', nsmap)
                text = ''.join([t.text or '' for t in text_elements])
                
                annotations.append({
                    'annotation_id': int(comment_id) if comment_id else len(annotations),
                    'author': author,
                    'content': text,
                    'related_text': '',
                })
    except Exception as e:
        print(f"提取批注失败: {e}")
    
    return annotations


async def review_annotations_with_qwen(
    annotations: list,
    qwen_client: QwenClient,
    reference_answer: str = "",
    excel_content: str = "",
) -> tuple:
    """使用Qwen审查批注

    Args:
        annotations: 批注列表
        qwen_client: Qwen客户端
        reference_answer: 参考答案
        excel_content: Excel素材内容（可选，用于对比批注准确性）

    Returns:
        (valid_annotations, review_results)
        - valid_annotations: 有效的批注列表（已修改内容）
        - review_results: 完整的审核结果
    """
    review_prompt = build_annotation_review_prompt(annotations, reference_answer)
    
    if excel_content:
        review_prompt += f"""

## ⚠️ 重要：原始素材对比
以下是Excel原始素材的内容，请特别检查批注中涉及列引用、数据引用的准确性：
{excel_content}

**特别注意批注12**：
- 批注12说"公式中D列可能是总分"
- 请根据Excel素材检查D列实际是什么
- 如果批注12的列引用有误，请填写new_content字段修正
"""

    result = await qwen_client.chat(
        messages=[
            {
                "role": "system",
                "content": QWEN_ANNOTATION_REVIEW_SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": review_prompt,
            },
        ],
        model="qwen-max",
        temperature=0.2,
        max_tokens=4096,
    )

    review_results = []

    if "choices" not in result or not result["choices"]:
        print("Qwen审查失败，返回所有批注")
        return annotations, review_results

    raw_content = result["choices"][0]["message"]["content"]

    # 调试输出
    print(f"[Qwen返回内容预览] {raw_content[:500]}...")

    try:
        # 先尝试清理Markdown格式
        cleaned = raw_content.strip()
        # 移除可能的Markdown代码块标记
        cleaned = re.sub(r'^```(?:json)?\s*', '', cleaned, flags=re.MULTILINE)
        cleaned = re.sub(r'\s*```$', '', cleaned, flags=re.MULTILINE)

        json_match = re.search(r'\[[\s\S]*\]', cleaned)
        if json_match:
            review_results = json.loads(json_match.group(0))

            valid_annotations = []
            for review in review_results:
                ann_id = review.get("annotation_id")
                is_valid = review.get("valid", True)
                reason = review.get("reason", "")
                new_content = review.get("new_content", "")  # 支持修改内容

                for ann in annotations:
                    if ann['annotation_id'] == ann_id:
                        if is_valid:
                            # 如果有新内容，修改批注并标记
                            if new_content:
                                print(f"✏️ 修改批注{ann_id}: {new_content[:80]}...")
                                ann['content'] = new_content
                                ann['new_content'] = new_content  # 保留标记供后续使用
                            valid_annotations.append(ann)
                        else:
                            print(f"❌ 删除批注{ann_id}: {reason}")
                        break

            return valid_annotations, review_results
        else:
            print("无法解析Qwen返回的JSON，保留所有批注")
            return annotations, review_results
    except json.JSONDecodeError as e:
        print(f"JSON解析失败: {e}，保留所有批注")
        return annotations, review_results


def remove_annotations_from_docx_bytes(
    docx_bytes: bytes,
    invalid_annotation_ids: list,
) -> bytes:
    """从docx字节中删除指定ID的XML comments，返回新字节"""
    from zipfile import ZipFile, ZIP_DEFLATED
    import zipfile

    if not invalid_annotation_ids:
        return docx_bytes

    try:
        with ZipFile(BytesIO(docx_bytes)) as zip_file:
            file_list = {name: zip_file.read(name) for name in zip_file.namelist()}

        # 1. 删除comments.xml中的批注
        if 'word/comments.xml' in file_list:
            xml = etree.fromstring(file_list['word/comments.xml'])
            nsmap = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
            comments = xml.findall('.//w:comment', nsmap)

            for comment in comments:
                comment_id = comment.get('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}id')
                if comment_id and int(comment_id) in invalid_annotation_ids:
                    parent = comment.getparent()
                    parent.remove(comment)

            file_list['word/comments.xml'] = etree.tostring(xml, xml_declaration=True, encoding='UTF-8', standalone='yes')

        # 2. 删除document.xml中的批注引用标记
        if 'word/document.xml' in file_list:
            doc_xml = etree.fromstring(file_list['word/document.xml'])
            nsmap = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
            
            # 删除commentRangeStart和commentRangeEnd
            for tag in ['w:commentRangeStart', 'w:commentRangeEnd']:
                elements = doc_xml.findall(f'.//{tag}', nsmap)
                for elem in elements:
                    elem_id = elem.get('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}id')
                    if elem_id and int(elem_id) in invalid_annotation_ids:
                        parent = elem.getparent()
                        parent.remove(elem)
            
            # 删除commentReference（批注引用点）
            ref_elements = doc_xml.findall('.//w:commentReference', nsmap)
            for ref in ref_elements:
                ref_id = ref.get('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}id')
                if ref_id and int(ref_id) in invalid_annotation_ids:
                    parent = ref.getparent()
                    parent.remove(ref)

            file_list['word/document.xml'] = etree.tostring(doc_xml, xml_declaration=True, encoding='UTF-8', standalone='yes')

        output = BytesIO()
        with ZipFile(output, 'w', ZIP_DEFLATED) as new_zip:
            for name, content in file_list.items():
                new_zip.writestr(name, content)

        return output.getvalue()
    except Exception as e:
        print(f"删除批注时出错: {e}")
        return docx_bytes


# ==================== 主过滤函数 ====================

async def filter_docx_annotations(
    docx_bytes: bytes,
    qwen_client: QwenClient,
    reference_answer: str = "",
) -> dict:
    """完整的批注过滤流程
    
    Args:
        docx_bytes: 原始docx字节
        qwen_client: Qwen客户端
        reference_answer: 参考答案（可选）
    
    Returns:
        {
            "filtered_docx_bytes": 过滤后的docx字节,
            "original_count": 原始批注数,
            "filtered_count": 过滤后批注数,
            "removed_count": 删除批注数,
            "review_results": Qwen审核结果列表,
        }
    """
    annotations = extract_annotations_from_docx_content(docx_bytes)
    original_count = len(annotations)
    
    if original_count == 0:
        return {
            "filtered_docx_bytes": docx_bytes,
            "original_count": 0,
            "filtered_count": 0,
            "removed_count": 0,
            "review_results": [],
        }
    
    print(f"[批注过滤] 提取到 {original_count} 个批注")
    
    valid_annotations, review_results = await review_annotations_with_qwen(
        annotations,
        qwen_client,
        reference_answer,
    )
    
    filtered_count = len(valid_annotations)
    removed_count = original_count - filtered_count
    
    valid_ids = {ann['annotation_id'] for ann in valid_annotations}
    invalid_ids = [ann['annotation_id'] for ann in annotations if ann['annotation_id'] not in valid_ids]
    
    print(f"[批注过滤] 完成: 原始={original_count}, 保留={filtered_count}, 删除={removed_count}")
    
    filtered_docx = remove_annotations_from_docx_bytes(docx_bytes, invalid_ids)
    
    return {
        "filtered_docx_bytes": filtered_docx,
        "original_count": original_count,
        "filtered_count": filtered_count,
        "removed_count": removed_count,
        "review_results": review_results,
    }
