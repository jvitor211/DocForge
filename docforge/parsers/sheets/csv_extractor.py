"""Extrator de CSV — auto-detecção de delimitador, encoding e tipos.

Usa pandas para parsing robusto com fallbacks de encoding.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from docforge.logging_config import get_logger
from docforge.schemas import SpreadsheetDocument, SpreadsheetSheet, TableData

logger = get_logger(__name__)

# Encodings para tentar em ordem
_ENCODINGS = ["utf-8", "utf-8-sig", "latin-1", "cp1252", "iso-8859-1"]

# Delimitadores para tentar
_DELIMITERS = [",", ";", "\t", "|"]


def _try_read_csv(file_path: str) -> tuple[pd.DataFrame, str, str]:
    """
    Tenta ler CSV com diferentes combinações de encoding e delimitador.

    Returns:
        (DataFrame, delimiter_usado, encoding_usado)
    """
    for encoding in _ENCODINGS:
        for delimiter in _DELIMITERS:
            try:
                df = pd.read_csv(
                    file_path,
                    sep=delimiter,
                    encoding=encoding,
                    on_bad_lines="warn",
                    engine="python",
                )
                # Se leu pelo menos 2 colunas, provavelmente acertou o delimitador
                if len(df.columns) >= 2 or len(_DELIMITERS) == 1:
                    return df, delimiter, encoding
            except Exception:
                continue

    # Último recurso: pandas auto-detect
    df = pd.read_csv(file_path, encoding="utf-8", on_bad_lines="skip")
    return df, ",", "utf-8"


def _infer_types(df: pd.DataFrame) -> dict[str, str]:
    """Infere tipos das colunas."""
    types = {}
    for col in df.columns:
        dtype = str(df[col].dtype)
        if "int" in dtype:
            types[str(col)] = "integer"
        elif "float" in dtype:
            types[str(col)] = "numeric"
        elif "datetime" in dtype:
            types[str(col)] = "datetime"
        else:
            types[str(col)] = "text"
    return types


def extract_csv(file_path: str | Path) -> SpreadsheetDocument:
    """
    Extrai dados de um CSV com auto-detecção de delimitador e encoding.

    Args:
        file_path: Caminho do arquivo CSV.

    Returns:
        SpreadsheetDocument com uma "sheet" contendo a tabela.
    """
    file_path = Path(file_path).resolve()
    logger.info(f"📋 Parseando CSV: [bold]{file_path.name}[/bold]")

    try:
        df, delimiter, encoding = _try_read_csv(str(file_path))
        warnings_list: list[str] = []

        # Limpar colunas
        columns = [str(c).strip() for c in df.columns.tolist()]

        # Converter DataFrame para lista de listas (strings)
        rows: list[list[str]] = []
        for _, row in df.iterrows():
            row_data = [str(v).strip() if pd.notna(v) else "" for v in row.tolist()]
            if any(v for v in row_data):
                rows.append(row_data)

        # Inferir tipos
        col_types = _infer_types(df)

        table = TableData(
            rows=rows,
            columns=columns,
            confidence=0.90,
            source_ref={
                "sheet": file_path.stem,
                "delimiter": delimiter,
                "encoding": encoding,
                "cell_range": f"A1:{chr(64 + len(columns))}{len(rows) + 1}",
                "column_types": col_types,
            },
        )

        sheet = SpreadsheetSheet(
            name=file_path.stem,
            tables=[table],
            row_count=len(rows),
            col_count=len(columns),
            warnings=warnings_list,
        )

        logger.info(f"  ✓ {len(rows)} linhas × {len(columns)} colunas (delim='{delimiter}', enc={encoding})")

        return SpreadsheetDocument(
            sheets=[sheet],
            metadata={"delimiter": delimiter, "encoding": encoding},
        )

    except Exception as e:
        logger.error(f"  ✗ Falha ao parsear CSV: {e}")
        raise
