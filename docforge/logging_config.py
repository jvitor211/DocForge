"""Configuração de logging estruturado para o DocForge."""

from __future__ import annotations

import logging
import sys

from rich.console import Console
from rich.logging import RichHandler

from docforge.config import settings

_configured = False


def setup_logging(level: str | None = None) -> None:
    """Inicializa o logging com Rich handler para output bonito no terminal."""
    global _configured
    if _configured:
        return

    log_level = getattr(logging, (level or settings.log_level).upper(), logging.INFO)

    console = Console(stderr=True)
    handler = RichHandler(
        console=console,
        show_time=True,
        show_path=False,
        markup=True,
        rich_tracebacks=True,
        tracebacks_show_locals=False,
    )
    handler.setLevel(log_level)

    # Formato
    fmt = "%(message)s"
    handler.setFormatter(logging.Formatter(fmt))

    # Root logger
    root = logging.getLogger()
    root.setLevel(log_level)
    root.handlers.clear()
    root.addHandler(handler)

    # Silenciar loggers verbosos de terceiros
    for noisy in ("httpcore", "httpx", "uvicorn.access", "sqlalchemy.engine"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    _configured = True


def get_logger(name: str) -> logging.Logger:
    """Retorna um logger configurado para o módulo."""
    setup_logging()
    return logging.getLogger(name)
