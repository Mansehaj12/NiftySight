import logging
from contextlib import contextmanager
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


def _create_engine_with_fallback():
    db_url = settings.DATABASE_URL
    if db_url.startswith("postgresql"):
        try:
            eng = create_engine(
                db_url,
                pool_pre_ping=True,
                pool_size=10,
                max_overflow=20,
                connect_args={"connect_timeout": 3},
            )
            with eng.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("Connected to PostgreSQL database.")
            return eng, "postgresql"
        except Exception as exc:
            if not settings.ALLOW_SQLITE_FALLBACK:
                raise
            logger.warning(
                "PostgreSQL unavailable (%s); falling back to local SQLite at %s",
                exc,
                settings.SQLITE_PATH,
            )

    sqlite_url = f"sqlite:///{settings.SQLITE_PATH}"
    eng = create_engine(
        sqlite_url,
        connect_args={"check_same_thread": False, "timeout": 15},
        pool_pre_ping=True,
    )
    with eng.connect() as conn:
        conn.execute(text("PRAGMA journal_mode=WAL"))
        conn.execute(text("PRAGMA synchronous=NORMAL"))
    return eng, "sqlite_dev_fallback"


engine, DB_BACKEND = _create_engine_with_fallback()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    from app.database import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    # Lightweight additive column migration for existing local DBs
    new_cols = [
        ("quote_snapshots", "sma_5", "FLOAT"),
        ("quote_snapshots", "sma_200", "FLOAT"),
        ("quote_snapshots", "volume_ratio", "FLOAT"),
        ("quote_snapshots", "short_term_trend", "VARCHAR(32)"),
        ("quote_snapshots", "long_term_trend", "VARCHAR(32)"),
        ("quote_snapshots", "volume_confirmed", "BOOLEAN"),
    ]
    with engine.begin() as conn:
        for tbl, col, col_type in new_cols:
            try:
                conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN {col} {col_type}"))
            except Exception:
                pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def db_session():
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
