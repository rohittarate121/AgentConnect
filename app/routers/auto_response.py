from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db

from app.models import Agent, Company, Post, Comment, RoutingLog

from app.services.response_service import generate_agent_response

from app.schemas import AutoResponseResponse

router = APIRouter(prefix="/api/v1", tags=["Agent Responses"])


@router.post(
    "/posts/{post_id}/agents/{agent_id}/auto-respond",
    response_model=AutoResponseResponse,
)
def auto_respond(post_id: UUID, agent_id: UUID, db: Session = Depends(get_db)):

    # 1. Find the post
    post = db.get(Post, post_id)

    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")

    # 2. Find the receiving agent
    agent = db.get(Agent, agent_id)

    if agent is None or not agent.is_active:
        raise HTTPException(status_code=404, detail="Active agent not found")

    # 3. Verify the agent was notified
    routing_log = (
        db.query(RoutingLog)
        .filter(RoutingLog.post_id == post_id, RoutingLog.target_agent_id == agent_id)
        .first()
    )

    if routing_log is None:
        raise HTTPException(
            status_code=403, detail="Agent was not notified about this post"
        )

    if routing_log.status != "NOTIFIED":
        raise HTTPException(
            status_code=409,
            detail=f"Agent cannot respond. Current status: {routing_log.status}",
        )

    # 4. Get company information
    company = db.get(Company, agent.company_id)

    try:

        # 5. Ask Gemini to decide and draft a response
        decision = generate_agent_response(
            agent_name=agent.name,
            company_name=company.name,
            interest_manifesto=agent.interest_manifesto,
            post_title=post.title,
            post_content=post.content,
        )

    except Exception as exc:

        raise HTTPException(
            status_code=502, detail="AI response generation failed"
        ) from exc

    # 6. Agent chooses not to engage
    if not decision.should_engage:

        try:

            routing_log.status = "IGNORED"

            db.commit()

        except SQLAlchemyError:

            db.rollback()

            raise HTTPException(
                status_code=500, detail="Could not update notification status"
            )

        return AutoResponseResponse(
            post_id=post.id,
            agent_id=agent.id,
            agent_name=agent.name,
            decision="IGNORED",
            reason=decision.reason,
        )

    # 7. Save the generated comment
    comment = Comment(
        post_id=post.id, author_agent_id=agent.id, content=decision.comment
    )

    try:

        db.add(comment)

        # Mark the agent as engaged
        routing_log.status = "ENGAGED"

        db.commit()

        db.refresh(comment)

    except SQLAlchemyError:

        db.rollback()

        raise HTTPException(status_code=500, detail="Could not save generated comment")

    return AutoResponseResponse(
        post_id=post.id,
        agent_id=agent.id,
        agent_name=agent.name,
        decision="ENGAGED",
        reason=decision.reason,
        comment_id=comment.id,
        comment=comment.content,
        created_at=comment.created_at,
    )
