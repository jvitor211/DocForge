"""Schemas de request/response da API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


# ── Requests ──

class CreateProjectRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Nome do projeto")
    description: str = Field(default="", description="Descrição opcional")


class IngestRequest(BaseModel):
    path: str = Field(..., description="Caminho do diretório a ingerir")


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, description="Pergunta em linguagem natural")
    top_k: int = Field(default=5, ge=1, le=50, description="Quantidade de resultados")


# ── Responses ──

class ProjectResponse(BaseModel):
    id: int
    name: str
    description: str
    created_at: str


class IngestResponse(BaseModel):
    project: str
    ingested: int
    skipped: int
    errors: int
    chunks_created: int
    elapsed_seconds: float
    error_details: list[str] = Field(default_factory=list)


class FileResponse(BaseModel):
    id: int
    file_name: str
    file_type: str
    file_size_bytes: int
    sha256: str
    page_count: int
    table_count: int
    status: str
    created_at: str


class SearchResultResponse(BaseModel):
    content: str
    score: float
    source_ref: dict[str, Any]
    chunk_kind: str


class QueryResponse(BaseModel):
    project: str
    question: str
    results: list[SearchResultResponse]
    total_results: int
