"""Engine de busca BM25 — similaridade léxica sobre chunks indexados.

Ranking por relevância com referências de origem.
Extensível para embeddings vetoriais no futuro.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from rank_bm25 import BM25Okapi

from docforge.config import settings
from docforge.logging_config import get_logger
from docforge.store.database import get_session, init_db
from docforge.store.repository import ChunkRepository

logger = get_logger(__name__)


@dataclass
class SearchResult:
    """Resultado de busca com score e referência."""
    content: str
    score: float
    source_ref: dict[str, Any]
    chunk_kind: str
    document_id: int


def _tokenize(text: str) -> list[str]:
    """Tokenização simples para BM25 (lowercase + split)."""
    return text.lower().split()


def search(
    project_name: str,
    query: str,
    top_k: int | None = None,
) -> list[SearchResult]:
    """
    Busca BM25 sobre todos os chunks de um projeto.

    Args:
        project_name: Nome do projeto.
        query: Pergunta em linguagem natural.
        top_k: Quantidade de resultados (default: settings.search_top_k).

    Returns:
        Lista de SearchResult ordenada por relevância.
    """
    top_k = top_k or settings.search_top_k
    db_url = settings.db_url(project_name)
    init_db(db_url)

    session = get_session(db_url)
    try:
        from docforge.store.repository import ProjectRepository
        project_repo = ProjectRepository(session)
        project = project_repo.get_by_name(project_name)

        if not project:
            logger.warning(f"Projeto '{project_name}' não encontrado")
            return []

        chunk_repo = ChunkRepository(session)
        all_chunks = chunk_repo.get_all_by_project(project.id)

        if not all_chunks:
            logger.warning(f"Nenhum chunk encontrado no projeto '{project_name}'")
            return []

        # Construir corpus tokenizado
        corpus = [_tokenize(chunk.content) for chunk in all_chunks]
        bm25 = BM25Okapi(corpus)

        # Buscar
        query_tokens = _tokenize(query)
        scores = bm25.get_scores(query_tokens)

        # Rankear e filtrar top_k
        scored_chunks = list(zip(all_chunks, scores))
        scored_chunks.sort(key=lambda x: x[1], reverse=True)
        top_results = scored_chunks[:top_k]

        results = []
        for chunk, score in top_results:
            if score <= 0:
                continue
            try:
                source_ref = json.loads(chunk.source_ref) if isinstance(chunk.source_ref, str) else chunk.source_ref
            except (json.JSONDecodeError, TypeError):
                source_ref = {"raw": str(chunk.source_ref)}

            results.append(
                SearchResult(
                    content=chunk.content,
                    score=round(float(score), 4),
                    source_ref=source_ref,
                    chunk_kind=chunk.kind,
                    document_id=chunk.document_id,
                )
            )

        logger.info(f"🔍 Busca '{query}': {len(results)} resultados relevantes")
        return results

    finally:
        session.close()
