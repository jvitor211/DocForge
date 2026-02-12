"""Engine e session factory SQLAlchemy."""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from docforge.store.models import Base


_engines: dict[str, any] = {}
_session_factories: dict[str, sessionmaker] = {}


def get_engine(db_url: str):
    """Retorna (ou cria) engine para a URL dada."""
    if db_url not in _engines:
        _engines[db_url] = create_engine(
            db_url,
            echo=False,
            connect_args={"check_same_thread": False},  # SQLite
        )
    return _engines[db_url]


def get_session_factory(db_url: str) -> sessionmaker:
    """Retorna session factory para a URL dada."""
    if db_url not in _session_factories:
        engine = get_engine(db_url)
        _session_factories[db_url] = sessionmaker(bind=engine, expire_on_commit=False)
    return _session_factories[db_url]


def init_db(db_url: str) -> None:
    """Cria todas as tabelas no banco."""
    engine = get_engine(db_url)
    Base.metadata.create_all(engine)


def get_session(db_url: str) -> Session:
    """Retorna uma nova sessão do banco."""
    factory = get_session_factory(db_url)
    return factory()
