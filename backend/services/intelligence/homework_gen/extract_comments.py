# -*- coding: utf-8 -*-
"""
从DOCX文件中提取所有批注内容
DOCX本质是ZIP格式，批注存储在word/comments.xml中
"""

import zipfile
import os
import sys
from xml.etree import ElementTree as ET
from datetime import datetime
import pytz

# 设置北京时区
BEIJING_TZ = pytz.timezone('Asia/Shanghai')

# 设置输出编码为UTF-8
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

def extract_all_parts(docx_path):
    """列出DOCX中的所有部件"""
    with zipfile.ZipFile(docx_path, 'r') as zip_ref:
        print("=" * 60)
        print("DOCX文件中的所有部件:")
        print("=" * 60)
        for f in sorted(zip_ref.namelist()):
            print(f"  {f}")

def extract_comments_modern(docx_path):
    """尝试提取新版批注格式 (Word 2013+)"""
    comments = []

    # 新版批注可能存储在不同位置
    possible_paths = [
        'word/commentsExtended.xml',
        'word/commentsExtensible.xml',
        'drl/comments.xml',  # 另一种可能的路径
        'word/people.xml',    # 批注人员信息
    ]

    with zipfile.ZipFile(docx_path, 'r') as zip_ref:
        for path in possible_paths:
            if path in zip_ref.namelist():
                print(f"[OK] 找到: {path}")
                content = zip_ref.read(path).decode('utf-8')
                print(f"  大小: {len(content)} 字符")

                # 打印部分内容用于分析
                print(f"  内容预览 (前500字符):")
                print(content[:500])
                print("...")
                print()

    return comments

def extract_inline_comments(docx_path):
    """提取内联批注（修订模式批注）- 通过检查document.xml中的commentRangeStart等元素"""
    comments = []

    with zipfile.ZipFile(docx_path, 'r') as zip_ref:
        # 读取主文档内容
        if 'word/document.xml' in zip_ref.namelist():
            doc_xml = zip_ref.read('word/document.xml').decode('utf-8')

            # 定义命名空间
            namespaces = {
                'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
                'w14': 'http://schemas.microsoft.com/office/word/2010/wordml',
                'w15': 'http://schemas.microsoft.com/office/word/2012/wordml',
            }

            root = ET.fromstring(doc_xml)

            # 检查是否有批注标记
            comment_refs = root.findall('.//w:commentReference', namespaces)
            comment_starts = root.findall('.//w:commentRangeStart', namespaces)
            comment_ends = root.findall('.//w:commentRangeEnd', namespaces)

            print(f"  找到 commentReference: {len(comment_refs)} 个")
            print(f"  找到 commentRangeStart: {len(comment_starts)} 个")
            print(f"  找到 commentRangeEnd: {len(comment_ends)} 个")

            # 如果有批注引用，尝试从comments.xml获取内容
            if comment_refs or comment_starts:
                # 检查comments.xml
                if 'word/comments.xml' in zip_ref.namelist():
                    comments_xml = zip_ref.read('word/comments.xml').decode('utf-8')
                    print("\n  找到 comments.xml，解析批注内容...")

                    comments_root = ET.fromstring(comments_xml)
                    comment_elements = comments_root.findall('.//w:comment', namespaces)

                    for comment in comment_elements:
                        comment_id = comment.get('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}id')
                        author = comment.get('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}author', '未知')
                        date_str = comment.get('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}date', '')

                        # 解析日期
                        if date_str:
                            try:
                                dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                                dt_beijing = dt.astimezone(BEIJING_TZ)
                                date_formatted = dt_beijing.strftime('%Y-%m-%d %H:%M:%S')
                            except:
                                date_formatted = date_str
                        else:
                            date_formatted = '未知'

                        # 提取文本
                        text_parts = []
                        for t in comment.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t'):
                            if t.text:
                                text_parts.append(t.text)
                        text = ''.join(text_parts)

                        comments.append({
                            'id': comment_id,
                            'author': author,
                            'date': date_formatted,
                            'text': text
                        })

    return comments

def extract_word_comments(docx_path):
    """使用Word API (如果有) 或直接解析"""
    try:
        import win32com.client
        import pythoncom

        print("尝试使用Word COM API...")

        pythoncom.CoInitialize()
        word = win32com.client.Dispatch("Word.Application")
        word.Visible = False

        doc = word.Documents.Open(docx_path)

        # 获取批注
        if doc.Comments.Count > 0:
            print(f"找到 {doc.Comments.Count} 条批注")
            for i in range(1, doc.Comments.Count + 1):
                comment = doc.Comments[i]
                print(f"\n[批注 {i}]")
                print(f"  作者: {comment.Author}")
                print(f"  日期: {comment.Date}")
                print(f"  内容: {comment.Range.Text}")

        doc.Close(False)
        word.Quit()
        pythoncom.CoUninitialize()

    except ImportError:
        print("win32com不可用，跳过")
    except Exception as e:
        print(f"Word API错误: {e}")

def main():
    docx_path = r'd:\outservice\class\case_batch_inputs\intro_excel_report_copy.docx'

    print(f"正在分析文件: {docx_path}\n")

    # 1. 列出所有部件
    extract_all_parts(docx_path)

    print("\n" + "=" * 60)
    print("2. 检查新版批注格式:")
    print("=" * 60)
    extract_comments_modern(docx_path)

    print("\n" + "=" * 60)
    print("3. 检查内联批注 (document.xml中的批注引用):")
    print("=" * 60)
    comments = extract_inline_comments(docx_path)

    print("\n" + "=" * 60)
    print("4. 批注内容汇总:")
    print("=" * 60)

    if comments:
        for c in comments:
            print(f"\n[批注 {c['id']}]")
            print(f"  作者: {c['author']}")
            print(f"  日期: {c['date']}")
            print(f"  内容: {c['text']}")
            print("-" * 40)
    else:
        print("\n文件中没有批注内容")

    # 尝试Word API
    print("\n" + "=" * 60)
    print("5. 尝试使用Word COM API:")
    print("=" * 60)
    extract_word_comments(docx_path)

if __name__ == '__main__':
    main()
