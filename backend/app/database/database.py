import logging
from pathlib import Path
from typing import Dict, Any
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker
from app.core.config import settings

logger = logging.getLogger("app.database")

DEFAULT_SQLITE_URL = "sqlite:///./data/app.db"


def _build_sqlite_engine(url: str) -> Engine:
    db_file_part = url.replace("sqlite:///", "").split("?")[0]
    if db_file_part and db_file_part != ":memory:":
        db_path = Path(db_file_part).resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
    kwargs: Dict[str, Any] = {
        "echo": False,
        "pool_pre_ping": True,
        "connect_args": {"check_same_thread": False, "timeout": 15},
    }
    if ":memory:" not in url:
        kwargs["pool_size"] = max(5, settings.DB_POOL_SIZE)
        kwargs["max_overflow"] = max(5, settings.DB_MAX_OVERFLOW)
        kwargs["pool_timeout"] = max(5, settings.DB_POOL_TIMEOUT_SECONDS)
    return create_engine(url, **kwargs)


def _create_resilient_engine():
    """
    Create the SQLAlchemy engine.
    Defaults to SQLite. If an external DATABASE_URL is configured but unreachable/invalid,
    automatically fall back to local SQLite so deployments never crash on startup.
    """
    url = settings.DATABASE_URL or DEFAULT_SQLITE_URL
    if url.startswith("sqlite"):
        return _build_sqlite_engine(url), True

    try:
        pg_engine = create_engine(
            url,
            echo=False,
            pool_pre_ping=True,
            pool_size=max(5, settings.DB_POOL_SIZE),
            max_overflow=max(5, settings.DB_MAX_OVERFLOW),
            pool_timeout=max(5, settings.DB_POOL_TIMEOUT_SECONDS),
            pool_recycle=max(300, settings.DB_POOL_RECYCLE_SECONDS),
            connect_args={"connect_timeout": 5},
        )
        with pg_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return pg_engine, False
    except Exception as exc:
        logger.warning(
            f"External DATABASE_URL unreachable ({type(exc).__name__}). "
            f"Falling back to local SQLite ({DEFAULT_SQLITE_URL}) so the service starts cleanly."
        )
        return _build_sqlite_engine(DEFAULT_SQLITE_URL), True


engine, is_sqlite = _create_resilient_engine()


# Enable Foreign Key enforcement + WAL concurrency mode for SQLite
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    if dbapi_connection.__class__.__module__.startswith("sqlite"):
        try:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA busy_timeout=10000")
            cursor.close()
        except Exception:
            pass


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def _add_column_if_missing(conn, table_name: str, existing_cols: set, col_name: str, sql_type: str) -> None:
    if col_name not in existing_cols:
        logger.info(f"Migrating table '{table_name}': adding column '{col_name}'.")
        conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {sql_type};"))


def init_db_migrations():
    """
    Idempotent schema migration helper supporting both SQLite and PostgreSQL.
    Adds newly introduced columns to existing tables without losing data.
    """
    try:
        inspector = inspect(engine)
        table_names = set(inspector.get_table_names())
        dialect = engine.dialect.name
        bool_true = "1" if dialect == "sqlite" else "TRUE"
        bool_false = "0" if dialect == "sqlite" else "FALSE"
        timestamp_type = "DATETIME" if dialect == "sqlite" else "TIMESTAMPTZ"

        with engine.begin() as conn:
            if "user_settings" in table_names:
                cols = {c["name"] for c in inspector.get_columns("user_settings")}
                _add_column_if_missing(conn, "user_settings", cols, "llm_provider", "VARCHAR(50) DEFAULT 'ollama'")
                _add_column_if_missing(conn, "user_settings", cols, "gemini_model", "VARCHAR(100) DEFAULT 'gemini-1.5-flash'")

            if "users" in table_names:
                cols = {c["name"] for c in inspector.get_columns("users")}
                _add_column_if_missing(conn, "users", cols, "role", "VARCHAR(30) DEFAULT 'user'")
                _add_column_if_missing(conn, "users", cols, "is_active", f"BOOLEAN DEFAULT {bool_true}")
                _add_column_if_missing(conn, "users", cols, "is_verified", f"BOOLEAN DEFAULT {bool_false}")
                _add_column_if_missing(conn, "users", cols, "failed_login_attempts", "INTEGER DEFAULT 0")
                _add_column_if_missing(conn, "users", cols, "locked_until", timestamp_type)
                _add_column_if_missing(conn, "users", cols, "last_login_at", timestamp_type)
                _add_column_if_missing(conn, "users", cols, "updated_at", timestamp_type)
    except Exception as exc:
        logger.warning(f"Database migration check encountered an issue: {exc}")


def check_database_health() -> Dict[str, Any]:
    """Execute a lightweight SELECT 1 probe against the active database."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {
            "connected": True,
            "dialect": engine.dialect.name,
            "error": None,
        }
    except Exception as exc:
        logger.error(f"Database health check failed: {exc}")
        return {
            "connected": False,
            "dialect": engine.dialect.name,
            "error": "Database connection unavailable.",
        }


def get_pool_status() -> Dict[str, Any]:
    """Expose SQLAlchemy connection pool diagnostics for telemetry."""
    pool = engine.pool
    info: Dict[str, Any] = {"dialect": engine.dialect.name}
    for attr in ("size", "checkedin", "checkedout", "overflow"):
        fn = getattr(pool, attr, None)
        if callable(fn):
            try:
                info[attr] = fn()
            except Exception:
                pass
    return info


def get_db_session():
    """Context manager / dependency helper for DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
