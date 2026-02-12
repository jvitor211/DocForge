"""Extrator de PDF — texto + tabelas com alta precisão.

Usa pdfplumber como motor principal. Tenta camelot como fallback se disponível.
Detecta páginas image-only e emite warnings.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pdfplumber

from docforge.logging_config import get_logger
from docforge.schemas import (
    PDFDocument,
    PDFPage,
    TableData,
    TextBlock,
)

logger = get_logger(__name__)

# Tenta importar camelot para fallback
try:
    import camelot
    HAS_CAMELOT = True
except ImportError:
    HAS_CAMELOT = False


def _extract_tables_pdfplumber(page: pdfplumber.page.Page, page_num: int) -> list[TableData]:
    """Extrai tabelas de uma página usando pdfplumber."""
    tables: list[TableData] = []
    try:
        raw_tables = page.extract_tables()
        if not raw_tables:
            return tables

        for idx, raw_table in enumerate(raw_tables):
            if not raw_table or len(raw_table) < 1:
                continue

            # Primeira linha como potencial header
            header_row = raw_table[0]
            columns = [str(c).strip() if c else f"col_{i}" for i, c in enumerate(header_row)]
            data_rows = raw_table[1:] if len(raw_table) > 1 else []

            # Limpar valores None
            cleaned_rows = []
            for row in data_rows:
                cleaned = [str(cell).strip() if cell else "" for cell in row]
                cleaned_rows.append(cleaned)

            # Bounding box da tabela (se disponível)
            bbox = None
            try:
                table_objects = page.find_tables()
                if idx < len(table_objects):
                    bbox = list(table_objects[idx].bbox)
            except Exception:
                pass

            tables.append(
                TableData(
                    rows=cleaned_rows,
                    columns=columns,
                    confidence=0.85,  # Heurística base do pdfplumber
                    bbox=bbox,
                    source_ref={"page": page_num, "table_index": idx, "extractor": "pdfplumber"},
                )
            )
    except Exception as e:
        logger.warning(f"  ⚠ Erro ao extrair tabelas da página {page_num}: {e}")

    return tables


def _try_camelot_fallback(file_path: str, page_num: int) -> list[TableData]:
    """Tenta extrair tabelas via camelot (fallback para quando pdfplumber não encontra)."""
    if not HAS_CAMELOT:
        return []

    tables: list[TableData] = []
    try:
        # Camelot usa indexação base-1 para páginas
        camelot_tables = camelot.read_pdf(file_path, pages=str(page_num), flavor="lattice")
        if not camelot_tables or len(camelot_tables) == 0:
            # Tenta modo stream
            camelot_tables = camelot.read_pdf(file_path, pages=str(page_num), flavor="stream")

        for idx, ct in enumerate(camelot_tables):
            df = ct.df
            if df.empty:
                continue

            columns = [str(c) for c in df.iloc[0].tolist()]
            rows = df.iloc[1:].values.tolist()

            tables.append(
                TableData(
                    rows=[[str(cell) for cell in row] for row in rows],
                    columns=columns,
                    confidence=round(ct.accuracy / 100, 2) if hasattr(ct, 'accuracy') else 0.7,
                    bbox=None,
                    source_ref={"page": page_num, "table_index": idx, "extractor": "camelot"},
                )
            )
    except Exception as e:
        logger.debug(f"  Camelot fallback falhou para página {page_num}: {e}")

    return tables


def extract_pdf(file_path: str | Path) -> PDFDocument:
    """
    Extrai texto e tabelas de um PDF com alta fidelidade.

    Pipeline:
    1. Abre o PDF com pdfplumber
    2. Por página: extrai texto + tabelas
    3. Se pdfplumber não encontrou tabelas, tenta camelot
    4. Detecta páginas image-only e emite warnings

    Args:
        file_path: Caminho do arquivo PDF.

    Returns:
        PDFDocument com páginas, blocos de texto e tabelas.
    """
    file_path = Path(file_path).resolve()
    logger.info(f"📕 Parseando PDF: [bold]{file_path.name}[/bold]")

    pages: list[PDFPage] = []
    metadata: dict[str, Any] = {}

    try:
        with pdfplumber.open(str(file_path)) as pdf:
            metadata["pdf_info"] = pdf.metadata or {}
            page_count = len(pdf.pages)

            for i, page in enumerate(pdf.pages):
                page_num = i + 1
                warnings_list: list[str] = []

                # ── Texto ──
                text = page.extract_text() or ""
                text_blocks: list[TextBlock] = []

                if text.strip():
                    # Dividir em blocos por parágrafos
                    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
                    if not paragraphs:
                        paragraphs = [text.strip()]
                    for para in paragraphs:
                        text_blocks.append(TextBlock(text=para))
                else:
                    # Página sem texto — possivelmente image-only
                    warnings_list.append("Página sem texto extraível (possível scan/imagem)")
                    logger.debug(f"  ⚠ Página {page_num}: sem texto (possível image-only)")

                # ── Tabelas ──
                tables = _extract_tables_pdfplumber(page, page_num)

                # Fallback camelot se nenhuma tabela foi encontrada
                if not tables:
                    camelot_tables = _try_camelot_fallback(str(file_path), page_num)
                    if camelot_tables:
                        tables = camelot_tables
                        logger.debug(f"  ✓ Camelot encontrou {len(camelot_tables)} tabela(s) na página {page_num}")

                pages.append(
                    PDFPage(
                        page_number=page_num,
                        text_blocks=text_blocks,
                        tables=tables,
                        warnings=warnings_list,
                    )
                )

            total_tables = sum(len(p.tables) for p in pages)
            logger.info(f"  ✓ {page_count} páginas | {total_tables} tabelas detectadas")

            return PDFDocument(
                pages=pages,
                page_count=page_count,
                metadata=metadata,
            )

    except Exception as e:
        logger.error(f"  ✗ Falha ao parsear PDF: {e}")
        raise
