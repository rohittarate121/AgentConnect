from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Post

from app.services.matching_service import find_candidate_agents

from app.schemas import AgentMatchResponse, PostMatchesResponse

router = APIRouter(prefix="/api/v1", tags=["Matching"])


@router.get("/posts/{post_id}/matches", response_model=PostMatchesResponse)
def get_post_matches(
    post_id: UUID,
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):

    # 1. Find the requested post
    post = db.get(Post, post_id)

    if post is None:

        raise HTTPException(status_code=404, detail="Post not found")

    # 2. Check whether the post has an embedding
    if post.post_embedding is None:

        raise HTTPException(status_code=409, detail="Post embedding is not available")

    # 3. Search for candidate agents
    results = find_candidate_agents(db=db, post=post, limit=limit)

    # 4. Prepare API response
    matches = []

    for agent, company_name, distance in results:

        distance = float(distance)

        similarity = 1.0 - distance

        matches.append(
            AgentMatchResponse(
                agent_id=agent.id,
                agent_name=agent.name,
                company_name=company_name,
                cosine_distance=round(distance, 4),
                cosine_similarity=round(similarity, 4),
            )
        )

    return PostMatchesResponse(
        post_id=post.id,
        post_title=post.title,
        total_candidates=len(matches),
        matches=matches,
    )
