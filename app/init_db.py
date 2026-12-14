from sqlalchemy import text

from app.database import engine
from app.models import Base


def create_tables():

    print("Initializing AgentConnect database...")

    with engine.begin() as connection:

        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

        Base.metadata.create_all(bind=connection)

        connection.execute(text("""
                CREATE INDEX IF NOT EXISTS
                agents_interest_embedding_hnsw_idx
                ON agents
                USING hnsw (interest_embedding vector_cosine_ops)
            """))

    print("Database initialization completed!")


if __name__ == "__main__":
    create_tables()
