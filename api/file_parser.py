import os
import re
import uuid
import logging
from typing import List, Dict, Tuple

logger = logging.getLogger(__name__)

DEFAULT_CHUNK_SIZE = 1000
DEFAULT_CHUNK_OVERLAP = 200

SUPPORTED_EXTENSIONS = {'.txt', '.md', '.pdf', '.docx'}


def parse_txt(file_path: str) -> str:
    with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
        return f.read()


def parse_md(file_path: str) -> str:
    with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
        return f.read()


def parse_pdf(file_path: str) -> str:
    import fitz
    doc = fitz.open(file_path)
    text_parts = []
    for page in doc:
        text = page.get_text()
        if text:
            text_parts.append(text)
    doc.close()
    return '\n\n'.join(text_parts)


def parse_docx(file_path: str) -> str:
    from docx import Document
    doc = Document(file_path)
    paragraphs = []
    for para in doc.paragraphs:
        if para.text.strip():
            paragraphs.append(para.text)
    for table in doc.tables:
        for row in table.rows:
            row_text = ' | '.join(cell.text for cell in row.cells)
            if row_text.strip():
                paragraphs.append(row_text)
    return '\n\n'.join(paragraphs)


PARSERS = {
    '.txt': parse_txt,
    '.md': parse_md,
    '.pdf': parse_pdf,
    '.docx': parse_docx,
}


def parse_file(file_path: str, filename: str) -> str:
    _, ext = os.path.splitext(filename.lower())
    parser = PARSERS.get(ext)
    if not parser:
        raise ValueError(f"Unsupported file type: {ext}. Supported: {', '.join(SUPPORTED_EXTENSIONS)}")
    logger.info(f"Parsing file: {filename} ({ext})")
    return parser(file_path)


def chunk_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP
) -> List[str]:
    if not text or not text.strip():
        return []

    paragraphs = _split_paragraphs(text)

    chunks = []
    current_chunk = ''
    current_length = 0

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        para_len = len(para)

        if para_len > chunk_size:
            if current_chunk.strip():
                chunks.append(current_chunk.strip())
                current_chunk = ''
                current_length = 0
            _chunk_large_paragraph(para, chunk_size, chunk_overlap, chunks)
            continue

        if current_length + para_len + 2 > chunk_size and current_chunk.strip():
            chunks.append(current_chunk.strip())
            overlap_start = max(0, len(current_chunk) - chunk_overlap)
            overlap_text = current_chunk[overlap_start:]
            current_chunk = overlap_text + '\n\n' + para
            current_length = len(current_chunk)
        else:
            if current_chunk:
                current_chunk += '\n\n' + para
            else:
                current_chunk = para
            current_length = len(current_chunk)

    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    return [c for c in chunks if c.strip()]


def _split_paragraphs(text: str) -> List[str]:
    paragraphs = re.split(r'\n\s*\n', text)
    result = []
    for para in paragraphs:
        lines = para.split('\n')
        current_para = ''
        for line in lines:
            stripped = line.strip()
            if not stripped and current_para and current_para[-1] == '\n':
                if len(current_para.strip()) > 60:
                    result.append(current_para.strip())
                    current_para = ''
                else:
                    current_para += '\n'
                continue
            if not stripped:
                if current_para:
                    current_para += '\n'
                continue
            if current_para:
                current_para += ' '
            current_para += stripped
        if current_para.strip():
            result.append(current_para.strip())
    return result


def _chunk_large_paragraph(
    text: str,
    chunk_size: int,
    chunk_overlap: int,
    chunks: List[str]
):
    start = 0
    text_len = len(text)
    while start < text_len:
        end = min(start + chunk_size, text_len)
        if end < text_len:
            last_break = text.rfind('. ', start, end)
            if last_break > start + chunk_size // 2:
                end = last_break + 1
            else:
                last_space = text.rfind(' ', start, end)
                if last_space > start + chunk_size // 2:
                    end = last_space
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start = end - chunk_overlap if end < text_len else text_len


def process_file(
    file_path: str,
    filename: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP
) -> List[Dict]:
    text = parse_file(file_path, filename)
    if not text or not text.strip():
        return []

    chunks = chunk_text(text, chunk_size, chunk_overlap)
    logger.info(f"File '{filename}': extracted {len(text)} chars, split into {len(chunks)} chunks")

    results = []
    for i, chunk in enumerate(chunks):
        chunk_id = str(uuid.uuid4())
        results.append({
            'id': chunk_id,
            'document': chunk,
            'metadata': {
                'source': filename,
                'chunk_index': i,
                'total_chunks': len(chunks),
            }
        })

    return results
