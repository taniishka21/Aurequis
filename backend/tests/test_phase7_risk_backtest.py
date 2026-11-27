from app.ml.backtesting.engine import run_historical_backtest
from app.ml.preprocessing.sample_generator import generate_sample_datasets
from app.ml.risk.analytics import compute_risk_analytics


def test_risk_analytics_and_backtesting_engine():
    ohlcv_csv, options_csv, _ = generate_sample_datasets(seed=42)

    risk = compute_risk_analytics(ohlcv_csv, symbol="TECH_ALPHA")
    assert 0.0 <= risk["risk_score"] <= 100.0
    assert risk["risk_category"] in {"LOW", "MODERATE", "ELEVATED", "HIGH"}
    assert risk["max_drawdown"] <= 0.0
    assert risk["var_95_historical"] >= 0.0
    assert risk["cvar_95"] >= risk["var_95_historical"] - 1e-9
    assert len(risk["contributors_json"]) == 4

    bt = run_historical_backtest(
        ohlcv_csv_text=ohlcv_csv,
        symbol="TECH_ALPHA",
        options_csv_text=options_csv,
        initial_capital=100000.0,
        transaction_cost_bps=10.0,
        slippage_bps=5.0,
        position_size_pct=0.8,
    )
    assert bt["initial_capital"] == 100000.0
    assert bt["final_capital"] > 0
    assert len(bt["equity_curve"]) == len(bt["drawdown_curve"])
    assert bt["metrics"]["total_transaction_costs"] >= 0.0
    assert "HISTORICAL SIMULATION ONLY" in bt["disclaimer"]
