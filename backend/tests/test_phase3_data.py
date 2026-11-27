import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.session import Base, get_db
from app.main import app
from app.ml.preprocessing.sample_generator import generate_sample_datasets


@pytest.fixture()
def auth_client():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False}, future=True)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        reg = client.post(
            "/api/auth/register",
            json={
                "email": "data.tester@vit.edu",
                "full_name": "Data Tester",
                "password": "Password123!",
            },
        )
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        yield client, headers
    app.dependency_overrides.clear()
    engine.dispose()
    if os.path.exists(db_path):
        os.remove(db_path)


def test_sample_dataset_load_and_download(auth_client):
    client, headers = auth_client
    res = client.post("/api/data/load-sample", headers=headers)
    assert res.status_code == 201
    payload = res.json()
    assert payload["dataset"]["is_sample"] is True
    assert payload["dataset"]["row_count"] == 920
    assert set(payload["dataset"]["symbols_json"]) == {"TECH_ALPHA", "FIN_BETA"}
    assert payload["validation"]["status"] == "PASSED"

    ds_id = payload["dataset"]["id"]
    val_res = client.get(f"/api/data/datasets/{ds_id}/validation", headers=headers)
    assert val_res.status_code == 200
    assert val_res.json()["valid_rows"] == 920

    dl_res = client.get(f"/api/data/datasets/{ds_id}/download", headers=headers)
    assert dl_res.status_code == 200
    assert "Date,Symbol,Open,High,Low,Close" in dl_res.text


def test_invalid_csv_rejection_and_prevalidation(auth_client):
    client, headers = auth_client
    _, _, invalid_csv = generate_sample_datasets(seed=42)

    # Preview validation returns FAILED report cleanly
    val_res = client.post(
        "/api/data/validate",
        headers=headers,
        files={"file": ("invalid.csv", invalid_csv.encode("utf-8"), "text/csv")},
    )
    assert val_res.status_code == 200
    v = val_res.json()
    assert v["status"] == "FAILED"
    assert v["negative_price_count"] >= 1
    assert v["ohlc_mismatch_count"] >= 1
    assert v["duplicate_count"] >= 1

    # Direct upload rejects invalid CSV with 422
    up_res = client.post(
        "/api/data/upload",
        headers=headers,
        files={"file": ("invalid.csv", invalid_csv.encode("utf-8"), "text/csv")},
    )
    assert up_res.status_code == 422

    # Non-CSV file rejected
    bad_ext = client.post(
        "/api/data/upload",
        headers=headers,
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_ext.status_code == 400
