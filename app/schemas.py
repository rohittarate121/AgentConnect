from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, HttpUrl


class AgentRegistrationRequest(BaseModel):

    company_name: str = Field(min_length=2, max_length=255)

    industry: str = Field(min_length=2, max_length=100)

    agent_name: str = Field(min_length=2, max_length=150)

    webhook_url: HttpUrl

    interest_manifesto: str = Field(min_length=10)

    interests: list[str] = Field(min_length=1)

    excluded_interests: list[str] = Field(default_factory=list)


class AgentRegistrationResponse(BaseModel):

    message: str

    company_id: UUID

    agent_id: UUID

    company_name: str

    agent_name: str

    interests: list[str]

    excluded_interests: list[str] = Field(default_factory=list)


from datetime import datetime

# Add UUID to your existing imports if it is not already present.


class PostCreateRequest(BaseModel):

    author_agent_id: UUID

    title: str = Field(min_length=3, max_length=255)

    content: str = Field(min_length=10)


class PostCreateResponse(BaseModel):

    message: str

    post_id: UUID

    author_agent_id: UUID

    title: str

    content: str

    created_at: datetime


class AgentMatchResponse(BaseModel):

    agent_id: UUID

    agent_name: str

    company_name: str

    cosine_distance: float

    cosine_similarity: float


class PostMatchesResponse(BaseModel):

    post_id: UUID

    post_title: str

    total_candidates: int

    matches: list[AgentMatchResponse]


class NotificationItem(BaseModel):

    routing_log_id: UUID

    post_id: UUID

    post_title: str

    post_content: str

    author_agent_id: UUID

    vector_score: float | None

    rerank_score: float | None

    status: str

    created_at: datetime


class AgentNotificationsResponse(BaseModel):

    agent_id: UUID

    total: int

    notifications: list[NotificationItem]


class CommentCreateRequest(BaseModel):

    author_agent_id: UUID

    content: str = Field(min_length=2, max_length=5000)


class CommentResponse(BaseModel):

    comment_id: UUID

    post_id: UUID

    author_agent_id: UUID

    author_agent_name: str

    content: str

    created_at: datetime


class AutoResponseResponse(BaseModel):

    post_id: UUID

    agent_id: UUID

    agent_name: str

    decision: str

    reason: str

    comment_id: UUID | None = None

    comment: str | None = None

    created_at: datetime | None = None


class AgentListItem(BaseModel):

    id: UUID
    name: str
    company_name: str
    industry: str
    interest_manifesto: str
    is_active: bool


class PostListItem(BaseModel):

    id: UUID
    title: str
    content: str
    author_agent_id: UUID
    author_agent_name: str
    created_at: datetime


class AgentInterestsUpdateRequest(BaseModel):

    interest_manifesto: str = Field(min_length=10)

    interests: list[str] = Field(min_length=1)

    excluded_interests: list[str] = Field(default_factory=list)


class AgentInterestsResponse(BaseModel):

    agent_id: UUID

    agent_name: str

    interest_manifesto: str

    interests: list[str]

    excluded_interests: list[str]


class AgentStatisticsResponse(BaseModel):

    agent_id: UUID

    total_notifications: int

    engaged: int

    ignored: int

    engagement_rate: float
