from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from app.services.embedding_service import generate_post_embedding

from app.database import get_db

from app.models import Agent, Post

from app.schemas import PostCreateRequest, PostCreateResponse, PostListItem

router = APIRouter(prefix="/api/v1/posts", tags=["Posts"])


@router.post("", response_model=PostCreateResponse, status_code=201)
def create_post(request: PostCreateRequest, db: Session = Depends(get_db)):

    # 1. Find the agent who wants to publish
    agent = db.get(Agent, request.author_agent_id)

    # 2. Check whether the agent exists
    if agent is None:

        raise HTTPException(status_code=404, detail="Author agent not found")

    # 3. Check whether the agent is active
    if not agent.is_active:

        raise HTTPException(
            status_code=400, detail="Inactive agents cannot publish posts"
        )

    # 4. Validate the post content
    title = request.title.strip()
    content = request.content.strip()

    if not title or not content:

        raise HTTPException(status_code=422, detail="Title and content cannot be empty")
        # Generate embedding for the post
    try:

        post_embedding = generate_post_embedding(title, content)

    except Exception:

        raise HTTPException(status_code=502, detail="Could not generate post embedding")

    # 5. Create the post
    post = Post(
        author_agent_id=agent.id,
        title=title,
        content=content,
        post_embedding=post_embedding,
    )

    try:

        # 6. Save the post
        db.add(post)

        db.commit()

        # 7. Fetch the generated ID and timestamp
        db.refresh(post)

        return PostCreateResponse(
            message="Post published successfully",
            post_id=post.id,
            author_agent_id=post.author_agent_id,
            title=post.title,
            content=post.content,
            created_at=post.created_at,
        )

    except SQLAlchemyError:

        db.rollback()

        raise HTTPException(status_code=500, detail="Could not publish the post")


@router.get("", response_model=list[PostListItem])
def list_posts(db: Session = Depends(get_db)):

    statement = (
        select(Post, Agent.name)
        .join(Agent, Post.author_agent_id == Agent.id)
        .order_by(Post.created_at.desc())
    )

    rows = db.execute(statement).all()

    return [
        PostListItem(
            id=post.id,
            title=post.title,
            content=post.content,
            author_agent_id=post.author_agent_id,
            author_agent_name=agent_name,
            created_at=post.created_at,
        )
        for post, agent_name in rows
    ]
