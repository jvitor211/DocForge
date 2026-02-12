"""Repositórios — CRUD para projetos, documentos e chunks."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from docforge.store.models import ChunkModel, DocumentModel, ProjectModel


# ══════════════════════════════════════════
# ProjectRepository
# ══════════════════════════════════════════

class ProjectRepository:
    """CRUD de projetos."""

    def __init__(self, session: Session):
        self.session = session

    def create(self, name: str, description: str = "") -> ProjectModel:
        project = ProjectModel(name=name, description=description)
        self.session.add(project)
        self.session.commit()
        self.session.refresh(project)
        return project

    def get_by_name(self, name: str) -> ProjectModel | None:
        return self.session.query(ProjectModel).filter(ProjectModel.name == name).first()

    def get_by_id(self, project_id: int) -> ProjectModel | None:
        return self.session.query(ProjectModel).filter(ProjectModel.id == project_id).first()

    def get_or_create(self, name: str) -> ProjectModel:
        project = self.get_by_name(name)
        if project is None:
            project = self.create(name)
        return project

    def list_all(self) -> list[ProjectModel]:
        return self.session.query(ProjectModel).all()


# ══════════════════════════════════════════
# DocumentRepository
# ══════════════════════════════════════════

class DocumentRepository:
    """CRUD de documentos."""

    def __init__(self, session: Session):
        self.session = session

    def exists_by_sha256(self, project_id: int, sha256: str) -> bool:
        """Verifica se documento com mesmo hash já existe no projeto."""
        return (
            self.session.query(DocumentModel)
            .filter(
                DocumentModel.project_id == project_id,
                DocumentModel.sha256 == sha256,
            )
            .first()
            is not None
        )

    def create(
        self,
        project_id: int,
        file_path: str,
        file_name: str,
        file_type: str,
        sha256: str,
        file_size_bytes: int = 0,
        page_count: int = 0,
        table_count: int = 0,
        parse_result_json: str = "{}",
        status: str = "ingested",
    ) -> DocumentModel:
        doc = DocumentModel(
            project_id=project_id,
            file_path=file_path,
            file_name=file_name,
            file_type=file_type,
            sha256=sha256,
            file_size_bytes=file_size_bytes,
            page_count=page_count,
            table_count=table_count,
            parse_result_json=parse_result_json,
            status=status,
        )
        self.session.add(doc)
        self.session.commit()
        self.session.refresh(doc)
        return doc

    def list_by_project(self, project_id: int) -> list[DocumentModel]:
        return (
            self.session.query(DocumentModel)
            .filter(DocumentModel.project_id == project_id)
            .all()
        )

    def get_by_id(self, doc_id: int) -> DocumentModel | None:
        return self.session.query(DocumentModel).filter(DocumentModel.id == doc_id).first()


# ══════════════════════════════════════════
# ChunkRepository
# ══════════════════════════════════════════

class ChunkRepository:
    """CRUD de chunks."""

    def __init__(self, session: Session):
        self.session = session

    def bulk_insert(self, chunks: list[dict[str, Any]]) -> int:
        """Insere múltiplos chunks de uma vez. Retorna quantidade inserida."""
        if not chunks:
            return 0
        models = []
        for c in chunks:
            source_ref = c.get("source_ref", {})
            if isinstance(source_ref, dict):
                source_ref = json.dumps(source_ref, ensure_ascii=False)
            models.append(
                ChunkModel(
                    document_id=c["document_id"],
                    chunk_index=c.get("chunk_index", 0),
                    kind=c["kind"],
                    content=c["content"],
                    source_ref=source_ref,
                    token_estimate=c.get("token_estimate", 0),
                )
            )
        self.session.add_all(models)
        self.session.commit()
        return len(models)

    def get_by_document(self, document_id: int) -> list[ChunkModel]:
        return (
            self.session.query(ChunkModel)
            .filter(ChunkModel.document_id == document_id)
            .order_by(ChunkModel.chunk_index)
            .all()
        )

    def get_all_by_project(self, project_id: int) -> list[ChunkModel]:
        """Retorna todos os chunks de todos os documentos de um projeto."""
        return (
            self.session.query(ChunkModel)
            .join(DocumentModel)
            .filter(DocumentModel.project_id == project_id)
            .order_by(ChunkModel.id)
            .all()
        )
