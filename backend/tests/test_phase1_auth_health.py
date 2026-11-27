import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.session import Base, get_db
from app.main import app


@pytest.fixture()
def client():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    test_url = f"sqlite:///{db_path}"
    engine = create_engine(test_url, connect_args={"check_same_thread": False}, future=True)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    engine.dispose()
    if os.path.exists(db_path):
        os.remove(db_path)


def test_health_endpoints(client: TestClient):
    res1 = client.get("/health")
    assert res1.status_code == 200
    data1 = res1.json()
    assert data1["service"] == "AUREQIS"
    assert data1["database"]["connected"] is True

    res2 = client.get("/api/health")
    assert res2.status_code == 200
    assert res2.json()["status"] == "healthy"


def test_register_login_and_me(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "researcher@vit.edu",
            "full_name": "Aarav Kulkarni",
            "password": "StrongPassword123!",
            "organization": "VIT Pune",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    assert reg.json()["user"]["email"] == "researcher@vit.edu"

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["full_name"] == "Aarav Kulkarni"

    login = client.post(
        "/api/auth/login",
        json={"email": "researcher@vit.edu", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    assert "access_token" in login.json()

    bad_login = client.post(
        "/api/auth/login",
        json={"email": "researcher@vit.edu", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401
