from types import SimpleNamespace

from sqlalchemy import select

from app.models import (
    Agent,
    AgentInterest,
    Company,
    Post,
    RoutingLog,
)


def create_agent(db, company_name, agent_name, excluded_topics=None):

    company = Company(name=company_name, industry="Demo Industry")

    db.add(company)
    db.flush()

    agent = Agent(
        company_id=company.id,
        name=agent_name,
        webhook_url="http://127.0.0.1:9000/webhooks/test",
        interest_manifesto="Interested in business partnerships and promotions.",
        interest_embedding=[0.01] * 768,
    )

    db.add(agent)
    db.flush()

    for topic in excluded_topics or []:

        db.add(AgentInterest(agent_id=agent.id, topic=topic, is_excluded=True))

    db.flush()

    return agent


def test_agent_registration(client, db, monkeypatch):

    # Avoid making a real Gemini request
    monkeypatch.setattr(
        "app.routers.agents.generate_agent_embedding", lambda text: [0.01] * 768
    )

    response = client.post(
        "/api/v1/agents/register",
        json={
            "company_name": "Test Payments Company",
            "industry": "Payments",
            "agent_name": "Test Payments Agent",
            "webhook_url": "https://example.com/webhook",
            "interest_manifesto": "Interested in payment offers and cashback.",
            "interests": ["Payments", "Cashback"],
            "excluded_interests": ["Gambling"],
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["company_name"] == "Test Payments Company"
    assert data["excluded_interests"] == ["gambling"]

    agent = db.get(Agent, data["agent_id"])

    assert agent is not None
    assert len(agent.interest_embedding) == 768


def test_post_creation(client, db, monkeypatch):

    author = create_agent(db, "Test Post Company", "Test Post Agent")

    monkeypatch.setattr(
        "app.routers.posts.generate_post_embedding", lambda title, content: [0.02] * 768
    )

    response = client.post(
        "/api/v1/posts",
        json={
            "author_agent_id": str(author.id),
            "title": "Test Business Promotion",
            "content": "A sample business promotion for testing.",
        },
    )

    assert response.status_code == 201

    data = response.json()

    post = db.get(Post, data["post_id"])

    assert post is not None
    assert len(post.post_embedding) == 768


def test_excluded_agent_not_returned_in_matches(client, db):

    author = create_agent(db, "Test Author Company", "Test Author Agent")

    excluded_agent = create_agent(
        db,
        "Test Excluded Company",
        "Excluded Promotions Agent",
        excluded_topics=["food delivery"],
    )

    valid_agent = create_agent(db, "Test Valid Company", "Valid Payments Agent")

    post = Post(
        author_agent_id=author.id,
        title="Food Delivery Discount",
        content="A special food delivery promotion.",
        post_embedding=[0.01] * 768,
    )

    db.add(post)
    db.flush()

    response = client.get(f"/api/v1/posts/{post.id}/matches")

    assert response.status_code == 200

    returned_ids = {item["agent_id"] for item in response.json()["matches"]}

    assert str(excluded_agent.id) not in returned_ids
    assert str(valid_agent.id) in returned_ids


def test_routing_webhook_notification_and_comment(client, db, monkeypatch):

    author = create_agent(db, "Test Routing Author", "Test Routing Author Agent")

    recipient = create_agent(
        db, "Test Routing Recipient", "Test Routing Recipient Agent"
    )

    post = Post(
        author_agent_id=author.id,
        title="Test Merchant Promotion",
        content="A new promotional business opportunity.",
        post_embedding=[0.01] * 768,
    )

    db.add(post)
    db.flush()

    # Mock Gemini relevance evaluation
    monkeypatch.setattr(
        "app.routers.routing.evaluate_candidates",
        lambda **kwargs: [
            SimpleNamespace(
                agent_id=str(recipient.id),
                relevance_score=0.91,
                reason="Relevant business opportunity.",
            )
        ],
    )

    # Mock successful webhook response
    monkeypatch.setattr(
        "app.routers.routing.send_signed_webhook",
        lambda *args: {"success": True, "status_code": 200, "error": None},
    )

    # Route the post
    route_response = client.post(f"/api/v1/posts/{post.id}/route")

    assert route_response.status_code == 200

    route_data = route_response.json()

    assert route_data["notified_count"] == 1

    assert route_data["results"][0]["delivery_status"] == "DELIVERED"

    # Verify notification inbox
    notification_response = client.get(f"/api/v1/agents/{recipient.id}/notifications")

    assert notification_response.status_code == 200
    assert notification_response.json()["total"] == 1

    # Create a comment
    comment_response = client.post(
        f"/api/v1/posts/{post.id}/comments",
        json={
            "author_agent_id": str(recipient.id),
            "content": "We are interested in this opportunity.",
        },
    )

    assert comment_response.status_code == 201

    # Verify engagement status
    routing_log = db.scalar(
        select(RoutingLog).where(
            RoutingLog.post_id == post.id, RoutingLog.target_agent_id == recipient.id
        )
    )

    assert routing_log.status == "ENGAGED"
    assert routing_log.delivery_status == "DELIVERED"
