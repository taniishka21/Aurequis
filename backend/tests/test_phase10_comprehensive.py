import os
import tempfile
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.session import Base, get_db
from app.main import app
from app.ml.preprocessing.validator import validate_ohlcv_csv


@pytest.fixture()
def client():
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
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()
    if os.path.exists(db_path):
        os.remove(db_path)


def test_auth_security_protection(client: TestClient):
    endpoints = [
        ("GET", "/api/data/datasets"),
        ("GET", "/api/models"),
        ("POST", "/api/analysis/run"),
        ("POST", "/api/risk/analyze"),
        ("POST", "/api/backtest/run"),
        ("GET", "/api/paper/portfolio"),
        ("GET", "/api/audit/logs"),
    ]
    for method, path in endpoints:
        if method == "GET":
            res = client.get(path)
        else:
            res = client.post(path, json={})
        assert res.status_code == 401, f"Expected 401 for unauthenticated {method} {path}, got {res.status_code}"


def test_validator_edge_cases_and_anomalies():
    # 1. Negative price anomaly
    csv_negative = """Date,Symbol,Open,High,Low,Close,Volume
2024-01-02,TEST,100,105,95,102,1000
2024-01-03,TEST,102,108,-10,105,1500
"""
    rep_neg = validate_ohlcv_csv(csv_negative)
    assert rep_neg.status == "FAILED"
    assert rep_neg.negative_price_count > 0

    # 2. High < Low anomaly
    csv_high_low = """Date,Symbol,Open,High,Low,Close,Volume
2024-01-02,TEST,100,90,95,92,1000
"""
    rep_hl = validate_ohlcv_csv(csv_high_low)
    assert rep_hl.status == "FAILED"
    assert rep_hl.ohlc_mismatch_count > 0

    # 3. Missing required columns
    csv_missing_cols = """Date,Open,Close
2024-01-02,100,102
"""
    rep_missing = validate_ohlcv_csv(csv_missing_cols)
    assert rep_missing.status == "FAILED"
    assert rep_missing.schema_valid is False


def test_backtest_costs_and_slippage_impact(client: TestClient):
    # Register & load sample
    reg = client.post(
        "/api/auth/register",
        json={"email": "sim@vit.edu", "full_name": "Sim Trader", "password": "Password123!"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    ds = client.post("/api/data/load-sample", headers=headers).json()["dataset"]

    # Run backtest with 0 costs
    res_zero = client.post(
        "/api/backtest/run",
        headers=headers,
        json={
            "dataset_id": ds["id"],
            "symbol": "TECH_ALPHA",
            "strategy_name": "Zero Fee Test",
            "initial_capital": 100000,
            "transaction_cost_bps": 0,
            "slippage_bps": 0,
            "position_size_pct": 0.5,
        },
    )
    assert res_zero.status_code == 201
    final_zero = res_zero.json()["final_capital"]

    # Run backtest with high costs (50 bps fees + 50 bps slippage)
    res_costly = client.post(
        "/api/backtest/run",
        headers=headers,
        json={
            "dataset_id": ds["id"],
            "symbol": "TECH_ALPHA",
            "strategy_name": "Costly Test",
            "initial_capital": 100000,
            "transaction_cost_bps": 50,
            "slippage_bps": 50,
            "position_size_pct": 0.5,
        },
    )
    assert res_costly.status_code == 201
    final_costly = res_costly.json()["final_capital"]
    if res_zero.json()["metrics"]["num_trades"] > 0:
        assert final_costly < final_zero


def test_paper_trading_order_execution_and_reset(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={"email": "paper@vit.edu", "full_name": "Paper Tester", "password": "Password123!"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Initial portfolio state
    p0 = client.get("/api/paper/portfolio", headers=headers)
    assert p0.status_code == 200
    assert p0.json()["cash_balance"] == 100000.0

    # Place a BUY order
    buy_res = client.post(
        "/api/paper/orders",
        headers=headers,
        json={
            "symbol": "TECH_ALPHA",
            "side": "BUY",
            "quantity": 50,
            "price": 100.0,
            "transaction_cost_bps": 10,
            "note": "Unit test buy",
        },
    )
    assert buy_res.status_code == 201
    assert buy_res.json()["quantity"] == 50

    p1 = client.get("/api/paper/portfolio", headers=headers).json()
    assert p1["cash_balance"] < 100000.0
    assert len(p1["holdings"]) == 1
    assert p1["holdings"][0]["symbol"] == "TECH_ALPHA"

    # Reset portfolio
    reset_res = client.post("/api/paper/reset", headers=headers, json={"initial_capital": 100000})
    assert reset_res.status_code == 200
    p2 = client.get("/api/paper/portfolio", headers=headers).json()
    assert p2["cash_balance"] == 100000.0
    assert len(p2["holdings"]) == 0
