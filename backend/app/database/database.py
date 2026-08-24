from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker
from app.core.config import settings

# If SQLite, ensure directory path exists
if settings.DATABASE_URL.startswith("sqlite"):
    db_file_part = settings.DATABASE_URL.replace("sqlite:///", "").split("?")[0]
    if db_file_part and db_file_part != ":memory:":
        db_path = Path(db_file_part).resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)

# SQLite connection with thread safety flags
connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    echo=False
)

# Enable Foreign Key enforcement for SQLite
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    if settings.DATABASE_URL.startswith("sqlite"):
        try:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
        except Exception:
            pass

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db_session():
    """Context manager / dependency helper for DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
