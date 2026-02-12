"""Configuração centralizada do DocForge."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Settings:
    """Configurações globais da aplicação."""

    # Diretório raiz para dados persistidos
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("DOCFORGE_DATA_DIR", "./docforge_data")))

    # Extensões suportadas
    supported_extensions: tuple[str, ...] = (".pdf", ".xlsx", ".csv")

    # Chunking
    chunk_max_tokens: int = 512
    chunk_overlap_tokens: int = 64

    # Busca
    search_top_k: int = 5

    # Logging
    log_level: str = "INFO"

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    def project_dir(self, project_name: str) -> Path:
        """Retorna o diretório de um projeto específico."""
        path = self.data_dir / project_name
        path.mkdir(parents=True, exist_ok=True)
        return path

    def db_path(self, project_name: str) -> Path:
        """Retorna o caminho do banco SQLite de um projeto."""
        return self.project_dir(project_name) / "docforge.db"

    def db_url(self, project_name: str) -> str:
        """Retorna a URL de conexão SQLite."""
        return f"sqlite:///{self.db_path(project_name)}"


# Instância global (singleton)
settings = Settings()
