"""Schemas Pydantic — modelo unificado de output do DocForge."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ── Enums ──

class FileType(str, Enum):
    PDF = "pdf"
    XLSX = "xlsx"
    CSV = "csv"


class ChunkKind(str, Enum):
    TEXT = "text"
    TABLE = "table"


# ── Tabelas ──

class TableData(BaseModel):
    """Representação estruturada de uma tabela extraída."""
    rows: list[list[Any]] = Field(default_factory=list, description="Linhas da tabela (lista de listas)")
    columns: list[str] = Field(default_factory=list, description="Nomes das colunas")
    confidence: float = Field(default=0.0, description="Confiança da extração (0-1)")
    bbox: list[float] | None = Field(default=None, description="Bounding box [x0, y0, x1, y1]")
    source_ref: dict[str, Any] = Field(default_factory=dict, description="Referência de origem (page, table_index, etc)")


# ── PDF ──

class TextBlock(BaseModel):
    """Bloco de texto extraído de uma página."""
    text: str
    bbox: list[float] | None = None


class PDFPage(BaseModel):
    """Página de um PDF com texto e tabelas."""
    page_number: int
    text_blocks: list[TextBlock] = Field(default_factory=list)
    tables: list[TableData] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class PDFDocument(BaseModel):
    """Documento PDF parseado."""
    pages: list[PDFPage] = Field(default_factory=list)
    page_count: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)


# ── Planilhas ──

class SpreadsheetSheet(BaseModel):
    """Uma sheet de planilha parseada."""
    name: str
    tables: list[TableData] = Field(default_factory=list)
    row_count: int = 0
    col_count: int = 0
    has_merged_cells: bool = False
    warnings: list[str] = Field(default_factory=list)


class SpreadsheetDocument(BaseModel):
    """Documento de planilha parseado."""
    sheets: list[SpreadsheetSheet] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


# ── Documento unificado ──

class ParsedDocument(BaseModel):
    """Documento parseado — schema unificado para PDF e planilhas."""
    file_path: str
    file_type: FileType
    sha256: str
    file_size_bytes: int = 0
    created_at: datetime = Field(default_factory=datetime.utcnow)
    pdf: PDFDocument | None = None
    spreadsheet: SpreadsheetDocument | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def total_tables(self) -> int:
        if self.pdf:
            return sum(len(p.tables) for p in self.pdf.pages)
        if self.spreadsheet:
            return sum(len(s.tables) for s in self.spreadsheet.sheets)
        return 0


# ── Chunks ──

class Chunk(BaseModel):
    """Chunk de conteúdo para indexação e busca RAG."""
    chunk_id: str = ""
    doc_path: str = ""
    kind: ChunkKind
    content: str
    source_ref: dict[str, Any] = Field(default_factory=dict, description="Referência exata: arquivo, página, sheet, range")
    token_estimate: int = 0
