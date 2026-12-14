import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing from .env")
# Support Render PostgreSQL URLs with psycopg 3
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)

elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)


# Database engine
engine = create_engine(DATABASE_URL, pool_pre_ping=True)


# Database session factory
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


# Give each API request its own database session
def get_db():

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()


# Check database connection
def check_database_connection():

    with engine.connect() as connection:

        database_name = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

        vector_version = connection.execute(
            text("SELECT extversion FROM pg_extension " "WHERE extname = 'vector'")
        ).scalar_one_or_none()

        return {"database": database_name, "pgvector_version": vector_version}
