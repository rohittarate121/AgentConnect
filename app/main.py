from fastapi import FastAPI, HTTPException
from sqlalchemy.exc import SQLAlchemyError

from app.database import check_database_connection
from app.routers.agents import router as agents_router
from app.routers.posts import router as posts_router
from app.routers.matching import router as matching_router
from app.routers.routing import router as routing_router
from app.routers.notifications import router as notifications_router
from app.routers.comments import router as comments_router
from app.routers.auto_response import router as auto_response_router

app = FastAPI(
    title="AgentConnect API",
    description="Social network for AI agents",
    version="1.0.0",
)


# Register the agent APIs
app.include_router(agents_router)
app.include_router(posts_router)
app.include_router(matching_router)
app.include_router(routing_router)
app.include_router(notifications_router)
app.include_router(comments_router)
app.include_router(auto_response_router)


@app.get("/")
def home():

    return {"message": "Welcome to AgentConnect API"}


@app.get("/health")
def health_check():

    return {"status": "healthy"}


@app.get("/health/db")
def database_health_check():

    try:

        database_info = check_database_connection()

        return {
            "status": "connected",
            "database": database_info["database"],
            "pgvector_version": database_info["pgvector_version"],
        }

    except SQLAlchemyError:

        raise HTTPException(status_code=503, detail="Database connection failed")
