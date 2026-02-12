"""DocForge API — FastAPI REST endpoints.

Endpoints:
  POST /projects                    Criar projeto
  GET  /projects                    Listar projetos
  POST /projects/{id}/ingest        Ingerir diretório
  GET  /projects/{id}/files         Listar arquivos
  POST /projects/{id}/query         Buscar contextos
"""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from docforge.api.api_schemas import (
    CreateProjectRequest,
    FileResponse,
    IngestRequest,
    IngestResponse,
    ProjectResponse,
    QueryRequest,
    QueryResponse,
    SearchResultResponse,
)
from docforge.config import settings
from docforge.logging_config import setup_logging

setup_logging()

app = FastAPI(
    title="DocForge API",
    description="⚒️ PDFs & Planilhas → Dados IA-ready",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_db_session(project_name: str):
    """Helper para obter sessão do banco de um projeto."""
    from docforge.store.database import get_session, init_db
    db_url = settings.db_url(project_name)
    init_db(db_url)
    return get_session(db_url), db_url


# ══════════════════════════════════════════
# PROJECTS
# ══════════════════════════════════════════

@app.post("/projects", response_model=ProjectResponse, status_code=201)
def create_project(req: CreateProjectRequest):
    """Criar um novo projeto."""
    from docforge.store.repository import ProjectRepository
    session, _ = _get_db_session(req.name)
    try:
        repo = ProjectRepository(session)
        existing = repo.get_by_name(req.name)
        if existing:
            raise HTTPException(status_code=409, detail=f"Projeto '{req.name}' já existe")
        project = repo.create(req.name, req.description)
        return ProjectResponse(
            id=project.id,
            name=project.name,
            description=project.description or "",
            created_at=str(project.created_at),
        )
    finally:
        session.close()


@app.get("/projects", response_model=list[ProjectResponse])
def list_projects():
    """Listar todos os projetos existentes."""
    import os
    from docforge.store.database import get_session, init_db
    from docforge.store.repository import ProjectRepository

    projects = []
    data_dir = settings.data_dir
    if not data_dir.exists():
        return projects

    for entry in data_dir.iterdir():
        if entry.is_dir():
            db_path = entry / "docforge.db"
            if db_path.exists():
                db_url = f"sqlite:///{db_path}"
                init_db(db_url)
                session = get_session(db_url)
                try:
                    repo = ProjectRepository(session)
                    for p in repo.list_all():
                        projects.append(ProjectResponse(
                            id=p.id,
                            name=p.name,
                            description=p.description or "",
                            created_at=str(p.created_at),
                        ))
                finally:
                    session.close()

    return projects


# ══════════════════════════════════════════
# INGEST
# ══════════════════════════════════════════

@app.post("/projects/{project_name}/ingest", response_model=IngestResponse)
def ingest_project(project_name: str, req: IngestRequest):
    """Ingerir documentos de um diretório no projeto."""
    from docforge.chunker.chunker import chunk_document
    from docforge.normalizers.normalizer import parse_and_normalize
    from docforge.scanner.scanner import scan_directory
    from docforge.store.repository import ChunkRepository, DocumentRepository, ProjectRepository

    dir_path = Path(req.path).resolve()
    if not dir_path.is_dir():
        raise HTTPException(status_code=400, detail=f"Diretório não encontrado: {req.path}")

    session, _ = _get_db_session(project_name)
    start_time = time.time()

    try:
        project_repo = ProjectRepository(session)
        project = project_repo.get_or_create(project_name)
        doc_repo = DocumentRepository(session)
        chunk_repo = ChunkRepository(session)

        files = scan_directory(dir_path)
        stats = {"ingested": 0, "skipped": 0, "errors": 0, "chunks": 0}
        error_details: list[str] = []

        for scanned in files:
            if doc_repo.exists_by_sha256(project.id, scanned.sha256):
                stats["skipped"] += 1
                continue

            try:
                doc = parse_and_normalize(scanned.path)
                chunks = chunk_document(doc)
                page_count = doc.pdf.page_count if doc.pdf else 0

                db_doc = doc_repo.create(
                    project_id=project.id,
                    file_path=str(scanned.path),
                    file_name=scanned.file_name,
                    file_type=scanned.extension,
                    sha256=scanned.sha256,
                    file_size_bytes=scanned.size_bytes,
                    page_count=page_count,
                    table_count=doc.total_tables,
                    parse_result_json=doc.model_dump_json(indent=None),
                    status="ingested",
                )

                chunk_dicts = [
                    {
                        "document_id": db_doc.id,
                        "chunk_index": i,
                        "kind": c.kind.value,
                        "content": c.content,
                        "source_ref": c.source_ref,
                        "token_estimate": c.token_estimate,
                    }
                    for i, c in enumerate(chunks)
                ]
                chunk_repo.bulk_insert(chunk_dicts)
                stats["ingested"] += 1
                stats["chunks"] += len(chunks)

            except Exception as e:
                stats["errors"] += 1
                error_details.append(f"{scanned.file_name}: {str(e)}")

        elapsed = time.time() - start_time

        return IngestResponse(
            project=project_name,
            ingested=stats["ingested"],
            skipped=stats["skipped"],
            errors=stats["errors"],
            chunks_created=stats["chunks"],
            elapsed_seconds=round(elapsed, 2),
            error_details=error_details,
        )
    finally:
        session.close()


# ══════════════════════════════════════════
# FILES
# ══════════════════════════════════════════

@app.get("/projects/{project_name}/files", response_model=list[FileResponse])
def list_files(project_name: str):
    """Listar arquivos ingeridos em um projeto."""
    from docforge.store.repository import DocumentRepository, ProjectRepository

    session, _ = _get_db_session(project_name)
    try:
        project_repo = ProjectRepository(session)
        project = project_repo.get_by_name(project_name)
        if not project:
            raise HTTPException(status_code=404, detail=f"Projeto '{project_name}' não encontrado")

        doc_repo = DocumentRepository(session)
        docs = doc_repo.list_by_project(project.id)

        return [
            FileResponse(
                id=d.id,
                file_name=d.file_name,
                file_type=d.file_type,
                file_size_bytes=d.file_size_bytes,
                sha256=d.sha256,
                page_count=d.page_count,
                table_count=d.table_count,
                status=d.status,
                created_at=str(d.created_at),
            )
            for d in docs
        ]
    finally:
        session.close()


# ══════════════════════════════════════════
# QUERY
# ══════════════════════════════════════════

@app.post("/projects/{project_name}/query", response_model=QueryResponse)
def query_project(project_name: str, req: QueryRequest):
    """Buscar nos documentos ingeridos de um projeto."""
    from docforge.search.engine import search

    results = search(project_name, req.question, top_k=req.top_k)

    return QueryResponse(
        project=project_name,
        question=req.question,
        results=[
            SearchResultResponse(
                content=r.content,
                score=r.score,
                source_ref=r.source_ref,
                chunk_kind=r.chunk_kind,
            )
            for r in results
        ],
        total_results=len(results),
    )


# ══════════════════════════════════════════
# HEALTH
# ══════════════════════════════════════════

@app.get("/health")
def health():
    """Health check."""
    return {"status": "ok", "version": "0.1.0"}
