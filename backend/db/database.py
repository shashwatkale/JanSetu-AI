import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
DATABASE_ADMIN_URL = os.getenv("DATABASE_ADMIN_URL")
DEFAULT_DB_NAME = "JanSetuAI"

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL must be set in .env")
if not DATABASE_ADMIN_URL:
    raise RuntimeError("DATABASE_ADMIN_URL must be set in .env")

engine = create_engine(DATABASE_URL, future=True, echo=True, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def _ensure_database_exists():
    admin_engine = create_engine(
        DATABASE_ADMIN_URL,
        isolation_level="AUTOCOMMIT",
        future=True,
    )
    try:
        with admin_engine.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :dbname"),
                {"dbname": DEFAULT_DB_NAME},
            ).scalar()
            if not exists:
                print(f"Creating database '{DEFAULT_DB_NAME}'...")
                conn.execute(text(f'CREATE DATABASE "{DEFAULT_DB_NAME}"'))
                print("Database created.")
            else:
                print(f"Database '{DEFAULT_DB_NAME}' already exists.")
    finally:
        admin_engine.dispose()


def init_db():
    global engine, SessionLocal

    _ensure_database_exists()

    engine = create_engine(DATABASE_URL, future=True, echo=True, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

    from .models import Base
    Base.metadata.create_all(bind=engine)
    print("Database initialized successfully.")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
