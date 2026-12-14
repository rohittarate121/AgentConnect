from time import perf_counter
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from datetime import datetime, timezone


from app.database import get_db
from app.models import Post, RoutingLog

from app.services.matching_service import find_candidate_agents
from app.services.reranking_service import evaluate_candidates
from app.services.webhook_service import send_signed_webhook

router = APIRouter(prefix="/api/v1", tags=["Routing"])

RELEVANCE_THRESHOLD = 0.75


class RoutingCandidateResult(BaseModel):
    agent_id: UUID
    agent_name: str
    company_name: str
    vector_similarity: float
    relevance_score: float
    reason: str
    notification_status: str
    delivery_status: str


class RoutingResponse(BaseModel):
    post_id: UUID
    post_title: str
    total_candidates: int
    notified_count: int
    results: list[RoutingCandidateResult]


@router.post("/posts/{post_id}/route", response_model=RoutingResponse)
def route_post(post_id: UUID, db: Session = Depends(get_db)):

    post = db.get(Post, post_id)

    if post is None:
        raise HTTPException(404, "Post not found")

    if post.post_embedding is None:
        raise HTTPException(409, "Post embedding is missing")

    # 1. Retrieve candidate agents
    start = perf_counter()

    candidates = find_candidate_agents(db=db, post=post, limit=50)

    print(f"[Routing] Vector search: " f"{perf_counter() - start:.2f} seconds")

    # 2. Find existing evaluations BEFORE calling Gemini
    existing_logs = db.scalars(
        select(RoutingLog).where(RoutingLog.post_id == post.id)
    ).all()

    existing_by_agent = {str(log.target_agent_id): log for log in existing_logs}

    results = []
    new_candidates = []
    candidate_lookup = {}
    pending_deliveries = []

    notified_count = 0

    for agent, company_name, distance in candidates:

        similarity = 1.0 - float(distance)

        agent_id = str(agent.id)

        existing = existing_by_agent.get(agent_id)

        # Previously evaluated agents do not need another Gemini call
        if existing:

            if existing.status in ("NOTIFIED", "ENGAGED", "IGNORED"):
                notified_count += 1

            results.append(
                RoutingCandidateResult(
                    agent_id=agent.id,
                    agent_name=agent.name,
                    company_name=company_name,
                    vector_similarity=round(similarity, 4),
                    relevance_score=existing.rerank_score or 0.0,
                    reason="Previously evaluated and stored.",
                    notification_status=existing.status,
                    delivery_status=existing.delivery_status or "UNKNOWN",
                )
            )

            continue

        # Only new candidates go to Gemini
        candidate_lookup[agent_id] = {
            "agent": agent,
            "company_name": company_name,
            "similarity": similarity,
        }

        new_candidates.append(
            {
                "agent_id": agent_id,
                "agent_name": agent.name,
                "company_name": company_name,
                "interest_manifesto": agent.interest_manifesto,
                "vector_similarity": round(similarity, 4),
            }
        )

    # 3. Evaluate only candidates not previously processed
    if new_candidates:

        start = perf_counter()

        try:
            assessments = evaluate_candidates(
                post_title=post.title,
                post_content=post.content,
                candidates=new_candidates,
            )

        except Exception as exc:
            raise HTTPException(
                status_code=502, detail="AI relevance evaluation failed"
            ) from exc

        print(f"[Routing] Gemini evaluation: " f"{perf_counter() - start:.2f} seconds")

        # 4. Save every evaluation
        try:

            for assessment in assessments:

                candidate = candidate_lookup[assessment.agent_id]

                agent = candidate["agent"]

                score = assessment.relevance_score

                if score >= RELEVANCE_THRESHOLD:
                    status = "NOTIFIED"
                    notified_count += 1
                    delivery_status = "PENDING"
                else:
                    status = "NOT_RELEVANT"
                    delivery_status = "SKIPPED"

                routing_log = RoutingLog(
                    post_id=post.id,
                    target_agent_id=agent.id,
                    vector_score=candidate["similarity"],
                    rerank_score=score,
                    status=status,
                    delivery_status=delivery_status,
                    delivery_attempts=0,
                )

                db.add(routing_log)
                db.flush()

                # Collect only relevant agents for webhook delivery
                if score >= RELEVANCE_THRESHOLD:
                    pending_deliveries.append((routing_log, agent))

                results.append(
                    RoutingCandidateResult(
                        agent_id=agent.id,
                        agent_name=agent.name,
                        company_name=candidate["company_name"],
                        vector_similarity=round(candidate["similarity"], 4),
                        relevance_score=score,
                        reason="Previously evaluated and stored.",
                        notification_status=status,
                        delivery_status=routing_log.delivery_status,
                    )
                )

            db.commit()

        except SQLAlchemyError:
            db.rollback()

            raise HTTPException(
                status_code=500, detail="Could not save routing decisions"
            )

    else:
        print("[Routing] All candidates already evaluated. " "Skipping Gemini.")

    # 8. Deliver notifications after database commit
    for routing_log, agent in pending_deliveries:

        if not agent.webhook_url:
            routing_log.delivery_status = "SKIPPED"
            routing_log.delivery_error = "No webhook URL configured"

        else:
            payload = {
                "event_id": str(routing_log.id),
                "event_type": "post.published",
                "recipient": {"agent_id": str(agent.id), "agent_name": agent.name},
                "post": {
                    "id": str(post.id),
                    "title": post.title,
                    "content": post.content,
                },
                "author_agent_id": str(post.author_agent_id),
            }

            result = send_signed_webhook(agent.webhook_url, payload)

            routing_log.delivery_attempts += 1

            if result["success"]:
                routing_log.delivery_status = "DELIVERED"
                routing_log.delivered_at = datetime.now(timezone.utc)
                routing_log.delivery_error = None
            else:
                routing_log.delivery_status = "FAILED"
                routing_log.delivery_error = result["error"]

        # Update the corresponding API response
        for item in results:
            if item.agent_id == agent.id:
                item.delivery_status = routing_log.delivery_status

    # Save final webhook delivery outcomes
    db.commit()

    return RoutingResponse(
        post_id=post.id,
        post_title=post.title,
        total_candidates=len(candidates),
        notified_count=notified_count,
        results=results,
    )
