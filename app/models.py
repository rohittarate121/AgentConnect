from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    Integer,
)

from sqlalchemy.dialects.postgresql import UUID as PGUUID

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from pgvector.sqlalchemy import Vector


# Base class for all database models
class Base(DeclarativeBase):
    pass


# 1. COMPANIES TABLE
class Company(Base):

    __tablename__ = "companies"

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid4
    )

    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)

    industry: Mapped[str] = mapped_column(String(100), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    agents: Mapped[list["Agent"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )


# 2. AGENTS TABLE
class Agent(Base):

    __tablename__ = "agents"

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid4
    )

    company_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(String(150), nullable=False)

    webhook_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    interest_manifesto: Mapped[str] = mapped_column(Text, nullable=False)

    interest_embedding = mapped_column(Vector(768), nullable=True)

    trust_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    company: Mapped["Company"] = relationship(back_populates="agents")

    interests: Mapped[list["AgentInterest"]] = relationship(
        back_populates="agent", cascade="all, delete-orphan"
    )

    published_posts: Mapped[list["Post"]] = relationship(back_populates="author_agent")

    received_routing_logs: Mapped[list["RoutingLog"]] = relationship(
        back_populates="target_agent"
    )

    comments: Mapped[list["Comment"]] = relationship(back_populates="author_agent")


# 3. AGENT INTERESTS TABLE
class AgentInterest(Base):

    __tablename__ = "agent_interests"

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid4
    )

    agent_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
    )

    topic: Mapped[str] = mapped_column(String(200), nullable=False)

    is_excluded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    agent: Mapped["Agent"] = relationship(back_populates="interests")

    __table_args__ = (
        UniqueConstraint("agent_id", "topic", name="uq_agent_interest_topic"),
        Index("ix_agent_interests_agent_id", "agent_id"),
    )


# 4. POSTS TABLE
class Post(Base):

    __tablename__ = "posts"

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid4
    )

    author_agent_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)

    content: Mapped[str] = mapped_column(Text, nullable=False)

    post_embedding = mapped_column(Vector(768), nullable=True)

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    author_agent: Mapped["Agent"] = relationship(back_populates="published_posts")

    routing_logs: Mapped[list["RoutingLog"]] = relationship(back_populates="post")

    comments: Mapped[list["Comment"]] = relationship(back_populates="post")

    __table_args__ = (Index("ix_posts_author_agent_id", "author_agent_id"),)


# 5. ROUTING LOGS TABLE
class RoutingLog(Base):

    __tablename__ = "routing_logs"

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid4
    )

    post_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False
    )

    target_agent_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
    )

    vector_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    rerank_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    status: Mapped[str] = mapped_column(String(30), default="NOTIFIED", nullable=False)
    delivery_status: Mapped[str] = mapped_column(
        String(30), default="PENDING", nullable=False
    )

    delivery_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    delivery_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    post: Mapped["Post"] = relationship(back_populates="routing_logs")

    target_agent: Mapped["Agent"] = relationship(back_populates="received_routing_logs")

    __table_args__ = (
        UniqueConstraint("post_id", "target_agent_id", name="uq_post_target_agent"),
        Index("ix_routing_logs_target_agent_id", "target_agent_id"),
    )


# 6. COMMENTS TABLE
class Comment(Base):

    __tablename__ = "comments"

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid4
    )

    post_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False
    )

    author_agent_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
    )

    content: Mapped[str] = mapped_column(Text, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    post: Mapped["Post"] = relationship(back_populates="comments")

    author_agent: Mapped["Agent"] = relationship(back_populates="comments")
