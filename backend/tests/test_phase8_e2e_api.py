import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.session import Base, get_db
from app.main import app


@pytest.fixture()
def e2e_client():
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
        yield client
    app.dependency_overrides.clear()
    engine.dispose()
    if os.path.exists(db_path):
        os.remove(db_path)


def test_full_end_to_end_research_workflow(e2e_client: TestClient):
    # 1. Register & authenticate
    reg = e2e_client.post(
        "/api/auth/register",
        json={
            "email": "quant@vit.edu",
            "full_name": "Quant Researcher",
            "password": "SecurePassword123!",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # 2. Load sample dataset (OHLCV + Options)
    ds_res = e2e_client.post("/api/data/load-sample", headers=headers)
    assert ds_res.status_code == 201
    ds_id = ds_res.json()["dataset"]["id"]

    # 3. Inspect feature catalog & compute features
    cat = e2e_client.get("/api/data/features/catalog", headers=headers)
    assert cat.status_code == 200
    assert "rolling_return_60d" in cat.json()["catalog"]

    feat = e2e_client.post(f"/api/data/datasets/{ds_id}/features?symbol=TECH_ALPHA", headers=headers)
    assert feat.status_code == 200
    assert feat.json()["options_included"] is True
    assert feat.json()["leakage_check_passed"] is True

    # 4. Train Baseline & XGBoost models
    train = e2e_client.post(
        "/api/models/train",
        headers=headers,
        json={
            "dataset_id": ds_id,
            "symbol": "TECH_ALPHA",
            "model_types": ["rule_based", "xgboost"],
        },
    )
    assert train.status_code == 200
    trained = train.json()["trained_models"]
    assert len(trained) == 2
    xgb_model = next(m for m in trained if m["model_type"] == "xgboost")

    cmp_res = e2e_client.get(f"/api/models/compare?dataset_id={ds_id}&symbol=TECH_ALPHA", headers=headers)
    assert cmp_res.status_code == 200
    assert cmp_res.json()["count"] == 2

    # 5. Run analysis & inspect SHAP explanation
    ana = e2e_client.post(
        "/api/analysis/run",
        headers=headers,
        json={"dataset_id": ds_id, "symbol": "TECH_ALPHA", "model_id": xgb_model["id"]},
    )
    assert ana.status_code == 201
    pred_id = ana.json()["id"]
    assert ana.json()["explanation"]["method"] == "SHAP TreeExplainer"

    exp = e2e_client.get(f"/api/analysis/{pred_id}/explanation", headers=headers)
    assert exp.status_code == 200
    assert len(exp.json()["feature_contributions"]) > 0

    # 6. Run Risk Analytics
    risk = e2e_client.post(
        "/api/risk/analyze",
        headers=headers,
        json={"dataset_id": ds_id, "symbol": "TECH_ALPHA"},
    )
    assert risk.status_code == 200
    assert 0 <= risk.json()["risk_score"] <= 100

    # 7. Execute Historical Backtest
    bt = e2e_client.post(
        "/api/backtest/run",
        headers=headers,
        json={
            "dataset_id": ds_id,
            "symbol": "TECH_ALPHA",
            "model_id": xgb_model["id"],
            "initial_capital": 100000.0,
            "transaction_cost_bps": 10.0,
            "slippage_bps": 5.0,
            "position_size_pct": 0.9,
        },
    )
    assert bt.status_code == 201
    assert len(bt.json()["equity_curve"]) > 100

    # 8. Paper Trading BUY & SELL
    buy = e2e_client.post(
        "/api/paper/orders",
        headers=headers,
        json={"symbol": "TECH_ALPHA", "side": "BUY", "quantity": 10, "dataset_id": ds_id},
    )
    assert buy.status_code == 201

    sell = e2e_client.post(
        "/api/paper/orders",
        headers=headers,
        json={"symbol": "TECH_ALPHA", "side": "SELL", "quantity": 4, "dataset_id": ds_id},
    )
    assert sell.status_code == 201

    port = e2e_client.get(f"/api/paper/portfolio?dataset_id={ds_id}", headers=headers)
    assert port.status_code == 200
    assert len(port.json()["holdings"]) == 1
    assert port.json()["holdings"][0]["quantity"] == 6.0

    # 9. Dashboard Overview & Audit Logs
    ov = e2e_client.get(f"/api/analysis/overview?dataset_id={ds_id}&symbol=TECH_ALPHA", headers=headers)
    assert ov.status_code == 200
    assert ov.json()["latest_prediction"]["id"] == pred_id

    audit = e2e_client.get("/api/audit/logs", headers=headers)
    assert audit.status_code == 200
    assert audit.json()["total"] >= 5
