from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Agent, Post, RoutingLog

from app.schemas import NotificationItem, AgentNotificationsResponse

router = APIRouter(prefix="/api/v1", tags=["Notifications"])


@router.get(
    "/agents/{agent_id}/notifications", response_model=AgentNotificationsResponse
)
def get_agent_notifications(
    agent_id: UUID,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):

    # 1. Check whether the agent exists
    agent = db.get(Agent, agent_id)

    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")

    # 2. Count actual notifications
    notification_filter = (
        RoutingLog.target_agent_id == agent_id,
        RoutingLog.status.in_(["NOTIFIED", "ENGAGED", "IGNORED", "FAILED"]),
    )

    total = db.scalar(select(func.count(RoutingLog.id)).where(*notification_filter))

    # 3. Get notification details
    statement = (
        select(RoutingLog, Post)
        .join(Post, RoutingLog.post_id == Post.id)
        .where(*notification_filter)
        .order_by(RoutingLog.created_at.desc())
        .offset(offset)
        .limit(limit)
    )

    rows = db.execute(statement).all()

    notifications = []

    for log, post in rows:

        notifications.append(
            NotificationItem(
                routing_log_id=log.id,
                post_id=post.id,
                post_title=post.title,
                post_content=post.content,
                author_agent_id=post.author_agent_id,
                vector_score=log.vector_score,
                rerank_score=log.rerank_score,
                status=log.status,
                created_at=log.created_at,
            )
        )

    return AgentNotificationsResponse(
        agent_id=agent_id, total=total or 0, notifications=notifications
    )
