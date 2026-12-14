from sqlalchemy import select, exists, func, not_
from sqlalchemy.orm import Session

from app.models import Agent, AgentInterest, Company, Post


def find_candidate_agents(db: Session, post: Post, limit: int = 10):

    if post.post_embedding is None:
        raise ValueError("Post embedding is missing")

    # Calculate vector distance
    distance = Agent.interest_embedding.cosine_distance(post.post_embedding)

    # Combine post title and content
    post_text = func.lower(func.concat(post.title, " ", post.content))

    # Check whether the agent has an excluded topic
    excluded_topic_exists = exists(
        select(1)
        .select_from(AgentInterest)
        .where(
            AgentInterest.agent_id == Agent.id,
            AgentInterest.is_excluded.is_(True),
            func.strpos(post_text, func.lower(AgentInterest.topic)) > 0,
        )
    )

    statement = (
        select(
            Agent, Company.name.label("company_name"), distance.label("cosine_distance")
        )
        .join(Company, Agent.company_id == Company.id)
        .where(
            # Exclude the publishing agent
            Agent.id != post.author_agent_id,
            # Exclude inactive agents
            Agent.is_active.is_(True),
            # Exclude missing embeddings
            Agent.interest_embedding.is_not(None),
            # Exclude agents whose negative preferences match
            not_(excluded_topic_exists),
        )
        .order_by(distance.asc())
        .limit(limit)
    )

    return db.execute(statement).all()
