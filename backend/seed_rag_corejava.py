"""
Core Java Volume I Fundamentals 11th Edition PDF → rag_documents 导入脚本

策略：
- 用 pypdf 按页提取文本
- 按章节（Chapter N）切分，再按 ~800 字符二次分块
- 过滤掉纯页码/空白页
- 写入 rag_documents 表，course_id = 'java-oop'
"""
import hashlib
import json
import re
import uuid
from datetime import datetime

import psycopg2
from pypdf import PdfReader

PDF_PATH = r"D:\ai_powered_classHelpingSystem\Core Java Volume I Fundamentals 11th Edition.pdf"
COURSE_ID = "java-oop"
CHUNK_SIZE = 800          # 每块目标字符数
CHUNK_OVERLAP = 100       # 重叠字符数
MIN_CHUNK_LEN = 80        # 过短文本丢弃
MAX_PAGES = 9999          # 全量导入（调小可做抽样测试）

conn = psycopg2.connect(
    host="localhost", port=5432,
    user="postgres", password="postgres",
    dbname="edu_platform", client_encoding="UTF8"
)
cur = conn.cursor()


# ── 1. 提取全文 ──────────────────────────────────────────────
print(f"Reading PDF: {PDF_PATH}")
reader = PdfReader(PDF_PATH)
total_pages = min(len(reader.pages), MAX_PAGES)
print(f"Total pages to process: {total_pages}")

pages_text = []
for i in range(total_pages):
    try:
        text = reader.pages[i].extract_text() or ""
        pages_text.append((i + 1, text))
    except Exception as e:
        print(f"  [WARN] page {i+1} extract failed: {e}")
        pages_text.append((i + 1, ""))

print(f"Extracted {len(pages_text)} pages")


# ── 2. 章节切分 ──────────────────────────────────────────────
CHAPTER_RE = re.compile(r"^(Chapter\s+\d+|CHAPTER\s+\d+)\b", re.MULTILINE)

full_text_with_pages = []
for page_num, text in pages_text:
    for line in text.split("\n"):
        full_text_with_pages.append((page_num, line))

# 把所有行拼成带页号的结构：[(chapter_title, start_page, content), ...]
sections = []
current_chapter = "Introduction"
current_start_page = 1
current_lines = []
current_pages = set()

for page_num, line in full_text_with_pages:
    m = CHAPTER_RE.match(line.strip())
    if m:
        # 保存上一节
        if current_lines:
            sections.append({
                "chapter": current_chapter,
                "start_page": current_start_page,
                "content": "\n".join(current_lines),
                "pages": sorted(current_pages),
            })
        current_chapter = line.strip()
        current_start_page = page_num
        current_lines = []
        current_pages = set()
    else:
        current_lines.append(line)
        current_pages.add(page_num)

# 最后一节
if current_lines:
    sections.append({
        "chapter": current_chapter,
        "start_page": current_start_page,
        "content": "\n".join(current_lines),
        "pages": sorted(current_pages),
    })

print(f"Found {len(sections)} sections/chapters")


# ── 3. 二次分块 ──────────────────────────────────────────────
def split_into_chunks(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP):
    """按字符数切块，保留重叠"""
    chunks = []
    start = 0
    while start < len(text):
        end = start + size
        chunk = text[start:end]
        # 尝试在句号/换行处截断
        if end < len(text):
            split_at = max(
                chunk.rfind(". "),
                chunk.rfind(".\n"),
                chunk.rfind("\n\n"),
            )
            if split_at > size // 2:
                chunk = chunk[: split_at + 1]
                end = start + split_at + 1
        if len(chunk.strip()) >= MIN_CHUNK_LEN:
            chunks.append(chunk)
        start = end - overlap
    return chunks


all_chunks = []  # [(chapter, page, chunk_index_in_chapter, text)]
for sec in sections:
    content = sec["content"]
    # 清理：去掉纯页码行、连续空白
    lines = [l for l in content.split("\n") if not re.fullmatch(r"\s*\d+\s*", l)]
    content = "\n".join(lines)
    content = re.sub(r"\n{3,}", "\n\n", content)
    content = content.strip()

    if len(content) < MIN_CHUNK_LEN:
        continue

    chunks = split_into_chunks(content)
    for ci, chunk in enumerate(chunks):
        all_chunks.append({
            "chapter": sec["chapter"],
            "start_page": sec["start_page"],
            "chunk_index": ci,
            "total_chunks_in_chapter": len(chunks),
            "text": chunk.strip(),
        })

print(f"Total chunks: {len(all_chunks)}")


# ── 4. 写入数据库 ─────────────────────────────────────────────
# 先清除旧的 java-oop RAG 数据（如有）
cur.execute("DELETE FROM rag_documents WHERE course_id = %s", (COURSE_ID,))
deleted = cur.rowcount
print(f"Cleared {deleted} old records for course_id={COURSE_ID}")

inserted = 0
skipped = 0
now = datetime.utcnow()

for chunk in all_chunks:
    text = chunk["text"]
    if len(text) < MIN_CHUNK_LEN:
        skipped += 1
        continue

    # doc_id 用内容哈希，避免重复
    doc_id = hashlib.md5((COURSE_ID + text[:200]).encode("utf-8")).hexdigest()

    metadata = {
        "doc_id": doc_id,
        "filename": "Core_Java_Volume_I_11th.pdf",
        "course_id": COURSE_ID,
        "chapter": chunk["chapter"],
        "start_page": chunk["start_page"],
        "chunk_index": chunk["chunk_index"],
        "total_chunks": chunk["total_chunks_in_chapter"],
        "raw_filename": "Core Java Volume I Fundamentals 11th Edition.pdf",
        "chunk_metadata": {
            "section_title": chunk["chapter"],
            "char_count": len(text),
        },
    }

    try:
        cur.execute(
            """
            INSERT INTO rag_documents (id, doc_id, content, doc_metadata, course_id, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (doc_id) DO UPDATE SET
              content    = EXCLUDED.content,
              doc_metadata = EXCLUDED.doc_metadata,
              updated_at = NOW()
            """,
            (
                str(uuid.uuid4()),
                doc_id,
                text,
                json.dumps(metadata, ensure_ascii=False),
                COURSE_ID,
                now, now,
            ),
        )
        inserted += 1
    except Exception as e:
        print(f"  [ERR] chunk {doc_id[:8]}: {e}")
        skipped += 1

    if inserted % 100 == 0 and inserted > 0:
        conn.commit()
        print(f"  ... committed {inserted} chunks so far")

conn.commit()
print(f"\n✅ Done: {inserted} chunks inserted, {skipped} skipped")
print(f"   course_id={COURSE_ID}, first_chunk preview:")

# 验证
cur.execute(
    "SELECT doc_id, left(content, 120), doc_metadata->>'chapter' FROM rag_documents "
    "WHERE course_id=%s ORDER BY created_at LIMIT 3",
    (COURSE_ID,),
)
for row in cur.fetchall():
    print(f"  doc_id={row[0][:8]}... chapter={row[2]!r} content={row[1]!r}")

conn.close()
