import os

import pytest

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from fastapi.testclient import TestClient

from app.main import app
from app.database import get_db
from app.models import Base

load_dotenv()


@pytest.fixture(scope="session")
def test_engine():

    database_url = os.getenv("TEST_DATABASE_URL")

    if not database_url:
        raise RuntimeError("TEST_DATABASE_URL is missing")

    engine = create_engine(database_url, pool_pre_ping=True)

    # Ensure pgvector is available
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

    # Reset only the dedicated test database schema
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    yield engine

    engine.dispose()


@pytest.fixture
def db(test_engine):

    connection = test_engine.connect()

    transaction = connection.begin()

    session = Session(bind=connection, join_transaction_mode="create_savepoint")

    yield session

    session.close()

    transaction.rollback()

    connection.close()


@pytest.fixture
def client(db):

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
