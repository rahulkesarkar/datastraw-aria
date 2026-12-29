from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, ORIGINAL_ORDERS, Order


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)
    session = TestingSession()
    session.add_all(Order(**row) for row in ORIGINAL_ORDERS)
    session.commit()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()

@pytest.fixture
def api_client(monkeypatch):
    """FastAPI client backed by an isolated in-memory database."""
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app import main

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)
    with TestingSession() as db:
        db.add_all(Order(**row) for row in ORIGINAL_ORDERS)
        from app.db import ManagerSettings
        db.add(ManagerSettings(id=1))
        db.commit()

    monkeypatch.setattr(main, "SessionLocal", TestingSession)
    monkeypatch.setattr(main, "init_db", lambda: None)
    try:
        with TestClient(main.app) as client:
            yield client
    finally:
        engine.dispose()
