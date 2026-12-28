import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

_ROOT = Path(__file__).resolve().parents[3]
for _entry in (_ROOT, _ROOT / "packages" / "shared"):
    _path = str(_entry)
    if _path not in sys.path:
        sys.path.insert(0, _path)

from database.models import Base  # noqa: E402

_connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ping_database() -> None:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))


__all__ = ["Base", "engine", "get_db", "ping_database"]
