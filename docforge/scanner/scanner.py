"""Scanner de diretórios — identifica arquivos suportados e calcula hashes."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from docforge.config import settings
from docforge.logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class ScannedFile:
    """Arquivo escaneado com metadados."""
    path: Path
    file_name: str
    extension: str  # sem ponto: "pdf", "xlsx", "csv"
    sha256: str
    size_bytes: int


def compute_sha256(file_path: Path, chunk_size: int = 8192) -> str:
    """Calcula SHA-256 de um arquivo de forma eficiente (streaming)."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            data = f.read(chunk_size)
            if not data:
                break
            h.update(data)
    return h.hexdigest()


def scan_directory(
    directory: str | Path,
    extensions: tuple[str, ...] | None = None,
) -> list[ScannedFile]:
    """
    Varre recursivamente um diretório e retorna arquivos suportados.

    Args:
        directory: Caminho do diretório a escanear.
        extensions: Extensões a filtrar (default: settings.supported_extensions).

    Returns:
        Lista de ScannedFile com path, hash e metadados.
    """
    directory = Path(directory).resolve()
    if not directory.is_dir():
        logger.error(f"Diretório não encontrado: {directory}")
        return []

    exts = extensions or settings.supported_extensions
    files: list[ScannedFile] = []

    logger.info(f"📂 Escaneando diretório: [bold]{directory}[/bold]")

    for file_path in sorted(directory.rglob("*")):
        if not file_path.is_file():
            continue
        if file_path.suffix.lower() not in exts:
            continue

        try:
            sha256 = compute_sha256(file_path)
            size = file_path.stat().st_size
            ext = file_path.suffix.lower().lstrip(".")

            files.append(
                ScannedFile(
                    path=file_path,
                    file_name=file_path.name,
                    extension=ext,
                    sha256=sha256,
                    size_bytes=size,
                )
            )
            logger.debug(f"  ✓ {file_path.name} ({ext}, {size:,} bytes)")
        except Exception as e:
            logger.warning(f"  ⚠ Erro ao escanear {file_path.name}: {e}")

    logger.info(f"  Encontrados: [bold]{len(files)}[/bold] arquivos suportados")
    return files
