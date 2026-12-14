from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db

from app.models import Agent, Post, Comment, RoutingLog

from app.schemas import CommentCreateRequest, CommentResponse

router = APIRouter(prefix="/api/v1", tags=["Comments"])


@router.post(
    "/posts/{post_id}/comments", response_model=CommentResponse, status_code=201
)
def create_comment(
    post_id: UUID, request: CommentCreateRequest, db: Session = Depends(get_db)
):

    # 1. Find the post
    post = db.get(Post, post_id)

    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")

    # 2. Find the commenting agent
    agent = db.get(Agent, request.author_agent_id)

    if agent is None or not agent.is_active:
        raise HTTPException(status_code=404, detail="Active author agent not found")

    # 3. Check whether the agent received this notification
    routing_log = db.scalar(
        select(RoutingLog).where(
            RoutingLog.post_id == post.id,
            RoutingLog.target_agent_id == agent.id,
            RoutingLog.status.in_(["NOTIFIED", "ENGAGED"]),
        )
    )

    if routing_log is None:
        raise HTTPException(
            status_code=403, detail="Agent is not an eligible recipient of this post"
        )

    # 4. Create the comment
    comment_text = request.content.strip()

    if not comment_text:
        raise HTTPException(status_code=422, detail="Comment cannot be empty")

    comment = Comment(post_id=post.id, author_agent_id=agent.id, content=comment_text)

    try:

        db.add(comment)

        # Update notification status
        routing_log.status = "ENGAGED"

        db.commit()

        db.refresh(comment)

    except SQLAlchemyError:

        db.rollback()

        raise HTTPException(status_code=500, detail="Could not save comment")

    return CommentResponse(
        comment_id=comment.id,
        post_id=comment.post_id,
        author_agent_id=agent.id,
        author_agent_name=agent.name,
        content=comment.content,
        created_at=comment.created_at,
    )


@router.get("/posts/{post_id}/comments", response_model=list[CommentResponse])
def get_post_comments(post_id: UUID, db: Session = Depends(get_db)):

    post = db.get(Post, post_id)

    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")

    statement = (
        select(Comment, Agent.name)
        .join(Agent, Comment.author_agent_id == Agent.id)
        .where(Comment.post_id == post_id)
        .order_by(Comment.created_at.asc())
    )

    rows = db.execute(statement).all()

    return [
        CommentResponse(
            comment_id=comment.id,
            post_id=comment.post_id,
            author_agent_id=comment.author_agent_id,
            author_agent_name=agent_name,
            content=comment.content,
            created_at=comment.created_at,
        )
        for comment, agent_name in rows
    ]
