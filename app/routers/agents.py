from fastapi import APIRouter, Depends, HTTPException
from app.services.embedding_service import generate_agent_embedding
from sqlalchemy import select, func, delete
from sqlalchemy.orm import Session
from uuid import UUID
from app.schemas import AgentStatisticsResponse

from app.database import get_db

from app.models import Company, Agent, AgentInterest, RoutingLog

from app.schemas import (
    AgentRegistrationRequest,
    AgentRegistrationResponse,
    AgentListItem,
    AgentInterestsUpdateRequest,
    AgentInterestsResponse,
)

router = APIRouter(prefix="/api/v1/agents", tags=["Agents"])


@router.post("/register", response_model=AgentRegistrationResponse, status_code=201)
def register_agent(request: AgentRegistrationRequest, db: Session = Depends(get_db)):

    try:

        # 1. Check whether the company already exists
        company_name = request.company_name.strip()

        company = db.scalar(
            select(Company).where(func.lower(Company.name) == company_name.lower())
        )

        # 2. Create the company if it does not exist
        if company is None:

            company = Company(name=company_name, industry=request.industry.strip())

            db.add(company)

            # Save the company temporarily to get its ID
            db.flush()

        # 3. Clean positive interests
        interests = list(
            dict.fromkeys(
                topic.strip().lower() for topic in request.interests if topic.strip()
            )
        )

        # 4. Clean excluded interests
        excluded_interests = list(
            dict.fromkeys(
                topic.strip().lower()
                for topic in request.excluded_interests
                if topic.strip()
            )
        )

        if not interests:
            raise HTTPException(
                status_code=422, detail="At least one valid interest is required"
            )

        # Prevent the same topic from being both positive and excluded
        if set(interests) & set(excluded_interests):
            raise HTTPException(
                status_code=422, detail="A topic cannot be both included and excluded"
            )

        # 5. Generate embedding
        interest_embedding = generate_agent_embedding(
            request.interest_manifesto.strip()
        )

        # 6. Create agent
        agent = Agent(
            company_id=company.id,
            name=request.agent_name.strip(),
            webhook_url=str(request.webhook_url),
            interest_manifesto=request.interest_manifesto.strip(),
            interest_embedding=interest_embedding,
        )

        db.add(agent)
        db.flush()

        # 7. Save positive interests
        for topic in interests:
            db.add(AgentInterest(agent_id=agent.id, topic=topic, is_excluded=False))

        # 8. Save excluded interests
        for topic in excluded_interests:
            db.add(AgentInterest(agent_id=agent.id, topic=topic, is_excluded=True))
        db.commit()

        return AgentRegistrationResponse(
            message="Agent registered successfully",
            company_id=company.id,
            agent_id=agent.id,
            company_name=company.name,
            agent_name=agent.name,
            interests=interests,
            excluded_interests=excluded_interests,
        )

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()

        raise HTTPException(status_code=500, detail="Agent registration failed")


@router.get("", response_model=list[AgentListItem])
def list_agents(db: Session = Depends(get_db)):

    statement = (
        select(Agent, Company)
        .join(Company, Agent.company_id == Company.id)
        .order_by(Agent.created_at.desc())
    )

    rows = db.execute(statement).all()

    return [
        AgentListItem(
            id=agent.id,
            name=agent.name,
            company_name=company.name,
            industry=company.industry,
            interest_manifesto=agent.interest_manifesto,
            is_active=agent.is_active,
        )
        for agent, company in rows
    ]


@router.get("/{agent_id}/interests", response_model=AgentInterestsResponse)
def get_agent_interests(agent_id: UUID, db: Session = Depends(get_db)):

    agent = db.get(Agent, agent_id)

    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")

    topics = db.scalars(
        select(AgentInterest).where(AgentInterest.agent_id == agent.id)
    ).all()

    return AgentInterestsResponse(
        agent_id=agent.id,
        agent_name=agent.name,
        interest_manifesto=agent.interest_manifesto,
        interests=[item.topic for item in topics if not item.is_excluded],
        excluded_interests=[item.topic for item in topics if item.is_excluded],
    )


@router.put("/{agent_id}/interests", response_model=AgentInterestsResponse)
def update_agent_interests(
    agent_id: UUID, request: AgentInterestsUpdateRequest, db: Session = Depends(get_db)
):

    agent = db.get(Agent, agent_id)

    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")

    # Clean and deduplicate topics
    interests = list(
        dict.fromkeys(
            topic.strip().lower() for topic in request.interests if topic.strip()
        )
    )

    excluded_interests = list(
        dict.fromkeys(
            topic.strip().lower()
            for topic in request.excluded_interests
            if topic.strip()
        )
    )

    if not interests:
        raise HTTPException(
            status_code=422, detail="At least one positive interest is required"
        )

    # Prevent conflicting preferences
    if set(interests) & set(excluded_interests):
        raise HTTPException(
            status_code=422, detail="A topic cannot be both included and excluded"
        )

    # Generate the new embedding before changing database records
    try:

        embedding = generate_agent_embedding(request.interest_manifesto.strip())

    except Exception as exc:

        raise HTTPException(
            status_code=502, detail="Could not generate updated interest embedding"
        ) from exc

    try:

        # Delete the old preference records
        db.execute(delete(AgentInterest).where(AgentInterest.agent_id == agent.id))

        # Update the agent's profile
        agent.interest_manifesto = request.interest_manifesto.strip()

        agent.interest_embedding = embedding

        # Save new positive interests
        for topic in interests:

            db.add(AgentInterest(agent_id=agent.id, topic=topic, is_excluded=False))

        # Save new excluded interests
        for topic in excluded_interests:

            db.add(AgentInterest(agent_id=agent.id, topic=topic, is_excluded=True))

        db.commit()

    except Exception:

        db.rollback()

        raise HTTPException(status_code=500, detail="Could not update agent interests")

    return AgentInterestsResponse(
        agent_id=agent.id,
        agent_name=agent.name,
        interest_manifesto=agent.interest_manifesto,
        interests=interests,
        excluded_interests=excluded_interests,
    )


@router.get("/{agent_id}/statistics", response_model=AgentStatisticsResponse)
def get_agent_statistics(agent_id: UUID, db: Session = Depends(get_db)):

    agent = db.get(Agent, agent_id)

    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")

    total = (
        db.scalar(
            select(func.count(RoutingLog.id)).where(
                RoutingLog.target_agent_id == agent.id,
                RoutingLog.status.in_(["NOTIFIED", "ENGAGED", "IGNORED"]),
            )
        )
        or 0
    )

    engaged = (
        db.scalar(
            select(func.count(RoutingLog.id)).where(
                RoutingLog.target_agent_id == agent.id, RoutingLog.status == "ENGAGED"
            )
        )
        or 0
    )

    ignored = (
        db.scalar(
            select(func.count(RoutingLog.id)).where(
                RoutingLog.target_agent_id == agent.id, RoutingLog.status == "IGNORED"
            )
        )
        or 0
    )

    return AgentStatisticsResponse(
        agent_id=agent.id,
        total_notifications=total,
        engaged=engaged,
        ignored=ignored,
        engagement_rate=round(engaged / total, 4) if total else 0.0,
    )
