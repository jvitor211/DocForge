"""Modelos ORM SQLAlchemy para persistência no SQLite."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    """Classe base para todos os modelos."""
    pass


class ProjectModel(Base):
    """Projeto — agrupa documentos e chunks."""

    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), unique=True, nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    description = Column(Text, default="")

    documents = relationship("DocumentModel", back_populates="project", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Project(id={self.id}, name='{self.name}')>"


class DocumentModel(Base):
    """Documento ingerido — PDF, XLSX ou CSV."""

    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("project_id", "sha256", name="uq_project_sha256"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    file_path = Column(Text, nullable=False)
    file_name = Column(String(512), nullable=False)
    file_type = Column(String(10), nullable=False)  # pdf, xlsx, csv
    sha256 = Column(String(64), nullable=False, index=True)
    file_size_bytes = Column(Integer, default=0)
    page_count = Column(Integer, default=0)
    table_count = Column(Integer, default=0)
    parse_result_json = Column(Text, default="{}")  # JSON do resultado completo
    created_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String(20), default="ingested")  # ingested, error, skipped

    project = relationship("ProjectModel", back_populates="documents")
    chunks = relationship("ChunkModel", back_populates="document", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Document(id={self.id}, name='{self.file_name}', type='{self.file_type}')>"


class ChunkModel(Base):
    """Chunk de conteúdo indexado para busca RAG."""

    __tablename__ = "chunks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    chunk_index = Column(Integer, default=0)
    kind = Column(String(10), nullable=False)  # text, table
    content = Column(Text, nullable=False)
    source_ref = Column(Text, default="{}")  # JSON com referências
    token_estimate = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    document = relationship("DocumentModel", back_populates="chunks")

    def __repr__(self) -> str:
        return f"<Chunk(id={self.id}, doc_id={self.document_id}, kind='{self.kind}', tokens={self.token_estimate})>"
