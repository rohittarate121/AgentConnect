from sqlalchemy import select

from app.database import SessionLocal
from app.models import Agent, Post

from app.services.embedding_service import (
    generate_agent_embedding,
    generate_post_embedding
)


def backfill_embeddings():

    db = SessionLocal()

    try:

        # 1. Find agents without embeddings
        agents = db.scalars(
            select(Agent).where(
                Agent.interest_embedding.is_(None)
            )
        ).all()

        for agent in agents:

            print(f"Generating embedding for agent: {agent.name}")

            agent.interest_embedding = generate_agent_embedding(
                agent.interest_manifesto
            )

        # 2. Find posts without embeddings
        posts = db.scalars(
            select(Post).where(
                Post.post_embedding.is_(None)
            )
        ).all()

        for post in posts:

            print(f"Generating embedding for post: {post.title}")

            post.post_embedding = generate_post_embedding(
                post.title,
                post.content
            )

        # 3. Save everything
        db.commit()

        print("\nEmbedding backfill completed!")

        print(f"Agents updated: {len(agents)}")
        print(f"Posts updated: {len(posts)}")

    except Exception:

        db.rollback()

        print("Embedding backfill failed. Changes rolled back.")

        raise

    finally:

        db.close()


if __name__ == "__main__":
    backfill_embeddings()