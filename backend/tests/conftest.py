"""Pytest fixtures configuring isolated PostgreSQL test database and FastAPI client."""

import os
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Set test environment before importing app modules if needed
from app.core.config import get_settings
from app.core.database import Base, get_db
from app.main import app
from app.services.seed_service import DEMO_PASSWORD, seed_rbac_and_demo_data


settings = get_settings()
TEST_ENGINE = create_engine(settings.TEST_DATABASE_URL, pool_pre_ping=True, future=True)
TestSessionLocal = sessionmaker(bind=TEST_ENGINE, autoflush=False, autocommit=False, expire_on_commit=False)


@pytest.fixture(scope="function")
def db_session() -> Generator[Session, None, None]:
    Base.metadata.drop_all(bind=TEST_ENGINE)
    Base.metadata.create_all(bind=TEST_ENGINE)
    with TestSessionLocal() as db:
        seed_rbac_and_demo_data(db, include_demo_sheet=True)
        yield db
        db.rollback()


@pytest.fixture(scope="function")
def client(db_session: Session, tmp_path, monkeypatch) -> Generator[TestClient, None, None]:
    excel_dir = tmp_path / "excel_storage"
    excel_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("EXCEL_STORAGE_DIR", str(excel_dir))
    get_settings.cache_clear()

    def override_get_db() -> Generator[Session, None, None]:
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def login_as(client: TestClient, username: str, password: str = DEMO_PASSWORD) -> str:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    csrf_token = resp.json()["csrf_token"]
    return csrf_token
