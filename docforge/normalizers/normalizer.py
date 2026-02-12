"""Normalizer — converte outputs dos parsers para o schema unificado ParsedDocument."""

from __future__ import annotations

from pathlib import Path

from docforge.logging_config import get_logger
from docforge.scanner.scanner import compute_sha256
from docforge.schemas import (
    FileType,
    ParsedDocument,
    PDFDocument,
    SpreadsheetDocument,
)

logger = get_logger(__name__)


def normalize_pdf(file_path: str | Path, pdf_doc: PDFDocument) -> ParsedDocument:
    """Normaliza um PDF parseado para o schema unificado."""
    fp = Path(file_path).resolve()
    return ParsedDocument(
        file_path=str(fp),
        file_type=FileType.PDF,
        sha256=compute_sha256(fp),
        file_size_bytes=fp.stat().st_size,
        pdf=pdf_doc,
        metadata={
            "page_count": pdf_doc.page_count,
            "total_tables": sum(len(p.tables) for p in pdf_doc.pages),
            **pdf_doc.metadata,
        },
    )


def normalize_spreadsheet(
    file_path: str | Path,
    spreadsheet_doc: SpreadsheetDocument,
    file_type: FileType,
) -> ParsedDocument:
    """Normaliza uma planilha parseada para o schema unificado."""
    fp = Path(file_path).resolve()
    return ParsedDocument(
        file_path=str(fp),
        file_type=file_type,
        sha256=compute_sha256(fp),
        file_size_bytes=fp.stat().st_size,
        spreadsheet=spreadsheet_doc,
        metadata={
            "sheet_count": len(spreadsheet_doc.sheets),
            "total_tables": sum(len(s.tables) for s in spreadsheet_doc.sheets),
            **spreadsheet_doc.metadata,
        },
    )


def parse_and_normalize(file_path: str | Path) -> ParsedDocument:
    """
    Detecta tipo de arquivo, parseia e normaliza em um único passo.

    Facade que combina parser + normalizer.
    """
    fp = Path(file_path).resolve()
    ext = fp.suffix.lower()

    if ext == ".pdf":
        from docforge.parsers.pdf.extractor import extract_pdf
        pdf_doc = extract_pdf(fp)
        return normalize_pdf(fp, pdf_doc)

    elif ext == ".xlsx":
        from docforge.parsers.sheets.xlsx_extractor import extract_xlsx
        spreadsheet_doc = extract_xlsx(fp)
        return normalize_spreadsheet(fp, spreadsheet_doc, FileType.XLSX)

    elif ext == ".csv":
        from docforge.parsers.sheets.csv_extractor import extract_csv
        spreadsheet_doc = extract_csv(fp)
        return normalize_spreadsheet(fp, spreadsheet_doc, FileType.CSV)

    else:
        raise ValueError(f"Tipo de arquivo não suportado: {ext}")
