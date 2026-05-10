"""
Database engine and session factory for SQLAlchemy.
Supports SQLite (development) and PostgreSQL (production) via DATABASE_URL.
"""

import os
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./traffic_junction.db",
)

# SQLite needs check_same_thread=False for FastAPI async patterns with sync sessions.
connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db() -> Generator:
    """
    Yields a database session for dependency injection.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
