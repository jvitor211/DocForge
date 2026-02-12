"""Chunker — divide documentos em chunks de texto e tabelas para indexação RAG.

Estratégia:
- PDF: um chunk de texto por página + um chunk por tabela
- Planilha: um chunk por sheet (texto resumido) + um chunk por tabela
- Token estimation via heurística word_count / 0.75
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from docforge.config import settings
from docforge.logging_config import get_logger
from docforge.schemas import (
    Chunk,
    ChunkKind,
    ParsedDocument,
    TableData,
)

logger = get_logger(__name__)


def _estimate_tokens(text: str) -> int:
    """Estima tokens (heurística: ~0.75 palavras por token)."""
    words = len(text.split())
    return max(1, int(words / 0.75))


def _table_to_markdown(table: TableData) -> str:
    """Converte uma tabela para representação Markdown."""
    lines = []

    if table.columns:
        lines.append("| " + " | ".join(table.columns) + " |")
        lines.append("| " + " | ".join(["---"] * len(table.columns)) + " |")

    for row in table.rows:
        cells = [str(c) for c in row]
        # Garantir mesmo número de colunas
        while len(cells) < len(table.columns):
            cells.append("")
        lines.append("| " + " | ".join(cells) + " |")

    return "\n".join(lines)


def _split_text_chunks(text: str, max_tokens: int, overlap_tokens: int) -> list[str]:
    """Divide texto em sub-chunks se exceder max_tokens."""
    if _estimate_tokens(text) <= max_tokens:
        return [text]

    words = text.split()
    max_words = int(max_tokens * 0.75)
    overlap_words = int(overlap_tokens * 0.75)
    chunks = []
    start = 0

    while start < len(words):
        end = min(start + max_words, len(words))
        chunk_text = " ".join(words[start:end])
        chunks.append(chunk_text)
        start = end - overlap_words if end < len(words) else end

    return chunks


def chunk_document(document: ParsedDocument) -> list[Chunk]:
    """
    Divide um documento parseado em chunks indexáveis.

    Returns:
        Lista de Chunk com conteúdo, referências e estimativa de tokens.
    """
    chunks: list[Chunk] = []
    file_name = Path(document.file_path).name
    max_tokens = settings.chunk_max_tokens
    overlap = settings.chunk_overlap_tokens

    if document.pdf:
        # ── Chunks de PDF ──
        for page in document.pdf.pages:
            # Chunks de texto
            page_text = "\n\n".join(tb.text for tb in page.text_blocks if tb.text)
            if page_text.strip():
                sub_chunks = _split_text_chunks(page_text, max_tokens, overlap)
                for i, text in enumerate(sub_chunks):
                    chunks.append(Chunk(
                        chunk_id=str(uuid.uuid4())[:12],
                        doc_path=document.file_path,
                        kind=ChunkKind.TEXT,
                        content=text,
                        source_ref={
                            "file": file_name,
                            "page": page.page_number,
                            "sub_chunk": i if len(sub_chunks) > 1 else None,
                        },
                        token_estimate=_estimate_tokens(text),
                    ))

            # Chunks de tabela
            for t_idx, table in enumerate(page.tables):
                md = _table_to_markdown(table)
                if md.strip():
                    chunks.append(Chunk(
                        chunk_id=str(uuid.uuid4())[:12],
                        doc_path=document.file_path,
                        kind=ChunkKind.TABLE,
                        content=md,
                        source_ref={
                            "file": file_name,
                            "page": page.page_number,
                            "table_index": t_idx,
                            "confidence": table.confidence,
                        },
                        token_estimate=_estimate_tokens(md),
                    ))

    elif document.spreadsheet:
        # ── Chunks de Planilha ──
        for sheet in document.spreadsheet.sheets:
            for t_idx, table in enumerate(sheet.tables):
                md = _table_to_markdown(table)
                if md.strip():
                    # Sub-chunks se tabela for muito grande
                    sub_chunks = _split_text_chunks(md, max_tokens, overlap)
                    for i, text in enumerate(sub_chunks):
                        chunks.append(Chunk(
                            chunk_id=str(uuid.uuid4())[:12],
                            doc_path=document.file_path,
                            kind=ChunkKind.TABLE,
                            content=text,
                            source_ref={
                                "file": file_name,
                                "sheet": sheet.name,
                                "table_index": t_idx,
                                "sub_chunk": i if len(sub_chunks) > 1 else None,
                                **table.source_ref,
                            },
                            token_estimate=_estimate_tokens(text),
                        ))

    logger.info(f"  🧩 {len(chunks)} chunks gerados ({sum(c.token_estimate for c in chunks)} tokens estimados)")
    return chunks
