"""Extrator de XLSX — sheets, tabelas, merges, headers.

Usa openpyxl para acesso detalhado a células, incluindo detecção
de merged cells, inferência de header, tipos de colunas.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.utils import get_column_letter

from docforge.logging_config import get_logger
from docforge.schemas import SpreadsheetDocument, SpreadsheetSheet, TableData

logger = get_logger(__name__)


def _infer_column_types(rows: list[list[Any]], columns: list[str]) -> dict[str, str]:
    """Infere tipos de colunas com base nos valores."""
    types: dict[str, str] = {}
    if not rows or not columns:
        return types

    for col_idx, col_name in enumerate(columns):
        values = [row[col_idx] for row in rows if col_idx < len(row) and row[col_idx]]
        if not values:
            types[col_name] = "empty"
            continue

        # Heurística: verificar tipo dominante
        num_count = sum(1 for v in values if _is_numeric(v))
        if num_count > len(values) * 0.7:
            types[col_name] = "numeric"
        else:
            types[col_name] = "text"

    return types


def _is_numeric(value: Any) -> bool:
    """Verifica se um valor é numérico."""
    if isinstance(value, (int, float)):
        return True
    try:
        float(str(value).replace(",", ".").replace(" ", ""))
        return True
    except (ValueError, TypeError):
        return False


def _detect_header_row(ws, max_scan: int = 10) -> int:
    """
    Detecta a linha de header (primeira linha com maioria de textos não vazios).

    Retorna o índice da linha (1-based).
    """
    for row_idx in range(1, min(max_scan + 1, ws.max_row + 1)):
        cells = [ws.cell(row=row_idx, column=col).value for col in range(1, ws.max_column + 1)]
        non_empty = [c for c in cells if c is not None and str(c).strip()]
        if len(non_empty) >= max(1, len(cells) * 0.5):
            return row_idx
    return 1


def extract_xlsx(file_path: str | Path) -> SpreadsheetDocument:
    """
    Extrai dados de um arquivo XLSX com tratamento de merges e inferência de headers.

    Pipeline:
    1. Abre o arquivo com openpyxl
    2. Por sheet: detecta header, desmescla células, extrai dados
    3. Infere tipos de colunas
    4. Mantém referências de origem (sheet, cell range)

    Args:
        file_path: Caminho do arquivo XLSX.

    Returns:
        SpreadsheetDocument com sheets e tabelas.
    """
    file_path = Path(file_path).resolve()
    logger.info(f"📊 Parseando XLSX: [bold]{file_path.name}[/bold]")

    sheets: list[SpreadsheetSheet] = []
    metadata: dict[str, Any] = {}

    try:
        wb = openpyxl.load_workbook(str(file_path), read_only=False, data_only=True)
        metadata["sheet_names"] = wb.sheetnames

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            warnings_list: list[str] = []

            # Verificar se sheet tem dados
            if ws.max_row is None or ws.max_row < 1:
                warnings_list.append(f"Sheet '{sheet_name}' está vazia")
                sheets.append(
                    SpreadsheetSheet(name=sheet_name, warnings=warnings_list)
                )
                continue

            has_merged = bool(ws.merged_cells.ranges)
            if has_merged:
                warnings_list.append(f"Células mescladas detectadas: {len(ws.merged_cells.ranges)} merges")
                # Desmesclar e preencher com valor da célula superior-esquerda
                merged_ranges = list(ws.merged_cells.ranges)
                for merged_range in merged_ranges:
                    min_row, min_col = merged_range.min_row, merged_range.min_col
                    top_left_value = ws.cell(row=min_row, column=min_col).value
                    ws.unmerge_cells(str(merged_range))
                    for row in range(merged_range.min_row, merged_range.max_row + 1):
                        for col in range(merged_range.min_col, merged_range.max_col + 1):
                            ws.cell(row=row, column=col).value = top_left_value

            # Detectar header
            header_row_idx = _detect_header_row(ws)

            # Extrair colunas
            columns: list[str] = []
            for col in range(1, ws.max_column + 1):
                val = ws.cell(row=header_row_idx, column=col).value
                col_name = str(val).strip() if val else f"col_{get_column_letter(col)}"
                columns.append(col_name)

            # Extrair dados (após header)
            rows: list[list[Any]] = []
            for row_idx in range(header_row_idx + 1, ws.max_row + 1):
                row_data = []
                for col in range(1, ws.max_column + 1):
                    cell = ws.cell(row=row_idx, column=col)
                    value = cell.value
                    if value is None:
                        row_data.append("")
                    else:
                        row_data.append(str(value).strip())
                # Ignorar linhas completamente vazias
                if any(v for v in row_data):
                    rows.append(row_data)

            # Inferir tipos
            col_types = _infer_column_types(rows, columns)

            # Cell range de referência
            end_col = get_column_letter(ws.max_column) if ws.max_column else "A"
            cell_range = f"A{header_row_idx}:{end_col}{ws.max_row}"

            table = TableData(
                rows=rows,
                columns=columns,
                confidence=0.95,
                source_ref={
                    "sheet": sheet_name,
                    "header_row": header_row_idx,
                    "cell_range": cell_range,
                    "column_types": col_types,
                },
            )

            sheets.append(
                SpreadsheetSheet(
                    name=sheet_name,
                    tables=[table],
                    row_count=len(rows),
                    col_count=len(columns),
                    has_merged_cells=has_merged,
                    warnings=warnings_list,
                )
            )

            logger.info(f"  ✓ Sheet '{sheet_name}': {len(rows)} linhas × {len(columns)} colunas")

        wb.close()

        return SpreadsheetDocument(sheets=sheets, metadata=metadata)

    except Exception as e:
        logger.error(f"  ✗ Falha ao parsear XLSX: {e}")
        raise
