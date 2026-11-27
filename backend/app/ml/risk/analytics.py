"""Quantitative Risk Analytics Engine for AUREQIS."""
import io
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

RISK_METHODOLOGY = {
    "score_range": "0 to 100 (higher = higher historical statistical risk)",
    "weights": {
        "annualized_volatility": {"weight": 0.30, "scale": "5% -> 65% annualized"},
        "max_drawdown": {"weight": 0.30, "scale": "2% -> 50% historical drawdown"},
        "downside_deviation": {"weight": 0.20, "scale": "3% -> 45% annualized downside deviation"},
        "var_95_historical": {"weight": 0.20, "scale": "0.5% -> 6.0% 1-day 95% VaR"},
    },
    "var_methodology": "Non-parametric Historical Simulation (5th percentile of daily simple returns, no normality assumption).",
    "cvar_methodology": "Historical Expected Shortfall (mean loss across observations worse than the 95% VaR threshold).",
    "limitation_notice": (
        "Risk score is a backward-looking weighted composite of historical return dispersion and drawdown. "
        "It does NOT represent an objectively established probability of future financial loss."
    ),
}


def _scale_component(val: float, low: float, high: float) -> float:
    if high <= low:
        return 0.0
    return float(np.clip((val - low) / (high - low), 0.0, 1.0) * 100.0)


def compute_risk_analytics(
    ohlcv_csv_text: str,
    symbol: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    risk_free_rate_annual: float = 0.04,
) -> Dict[str, Any]:
    df = pd.read_csv(io.StringIO(ohlcv_csv_text))
    df["Symbol"] = df["Symbol"].astype(str).str.strip().str.upper()
    sym_df = df[df["Symbol"] == symbol.strip().upper()].copy()
    if sym_df.empty:
        raise ValueError(f"No observations found for symbol '{symbol}'.")

    sym_df["Date"] = pd.to_datetime(sym_df["Date"])
    sym_df = sym_df.sort_values("Date").drop_duplicates(subset=["Date"], keep="first")

    if start_date:
        sym_df = sym_df[sym_df["Date"] >= pd.to_datetime(start_date)]
    if end_date:
        sym_df = sym_df[sym_df["Date"] <= pd.to_datetime(end_date)]

    sym_df = sym_df.reset_index(drop=True)
    if len(sym_df) < 15:
        raise ValueError(f"Insufficient observations ({len(sym_df)}) for risk analytics; need at least 15 rows.")

    close = sym_df["Close"].astype(float)
    returns = close.pct_change().dropna().to_numpy(dtype=float)
    n_ret = len(returns)

    ann_vol = float(np.std(returns, ddof=1) * np.sqrt(252.0))
    mean_daily = float(np.mean(returns))
    ann_return = float((1.0 + mean_daily) ** 252.0 - 1.0) if mean_daily > -0.99 else -1.0

    neg_returns = np.minimum(0.0, returns)
    downside_dev = float(np.std(neg_returns, ddof=1) * np.sqrt(252.0))

    # Drawdown series
    expanding_peak = close.expanding(min_periods=1).max()
    dd_series = (close / expanding_peak) - 1.0
    max_drawdown = float(dd_series.min())

    # Ratios only reported when sample size & denominator are meaningful
    sharpe_ratio: Optional[float] = None
    sortino_ratio: Optional[float] = None
    if n_ret >= 30 and ann_vol > 1e-8:
        sharpe_ratio = round((ann_return - risk_free_rate_annual) / ann_vol, 4)
    if n_ret >= 30 and downside_dev > 1e-8:
        sortino_ratio = round((ann_return - risk_free_rate_annual) / downside_dev, 4)

    # Historical VaR 95% & CVaR 95% (reported as positive loss percentages, e.g. 0.025 = 2.5% 1-day loss)
    q5 = float(np.percentile(returns, 5))
    var_95 = max(0.0, -q5)
    tail_losses = returns[returns <= q5]
    cvar_95 = max(0.0, -float(np.mean(tail_losses))) if len(tail_losses) > 0 else var_95

    # Weighted 0-100 risk score
    c_vol = _scale_component(ann_vol, 0.05, 0.65)
    c_dd = _scale_component(abs(max_drawdown), 0.02, 0.50)
    c_down = _scale_component(downside_dev, 0.03, 0.45)
    c_var = _scale_component(var_95, 0.005, 0.06)

    risk_score = round(0.30 * c_vol + 0.30 * c_dd + 0.20 * c_down + 0.20 * c_var, 2)
    if risk_score < 25.0:
        risk_category = "LOW"
    elif risk_score < 50.0:
        risk_category = "MODERATE"
    elif risk_score < 75.0:
        risk_category = "ELEVATED"
    else:
        risk_category = "HIGH"

    contributors = [
        {
            "factor": "Annualized Volatility",
            "weight": 0.30,
            "raw_value": round(ann_vol, 4),
            "component_score": round(c_vol, 2),
            "weighted_contribution": round(0.30 * c_vol, 2),
        },
        {
            "factor": "Maximum Historical Drawdown",
            "weight": 0.30,
            "raw_value": round(abs(max_drawdown), 4),
            "component_score": round(c_dd, 2),
            "weighted_contribution": round(0.30 * c_dd, 2),
        },
        {
            "factor": "Annualized Downside Deviation",
            "weight": 0.20,
            "raw_value": round(downside_dev, 4),
            "component_score": round(c_down, 2),
            "weighted_contribution": round(0.20 * c_down, 2),
        },
        {
            "factor": "Historical 95% 1-Day VaR",
            "weight": 0.20,
            "raw_value": round(var_95, 4),
            "component_score": round(c_var, 2),
            "weighted_contribution": round(0.20 * c_var, 2),
        },
    ]
    contributors.sort(key=lambda x: x["weighted_contribution"], reverse=True)

    # Rolling 20-day volatility trend & drawdown series
    sym_df["ret"] = close.pct_change()
    sym_df["roll_vol_20d"] = sym_df["ret"].rolling(20).std(ddof=1) * np.sqrt(252.0)
    sym_df["drawdown"] = dd_series

    vol_trend = [
        {"date": row["Date"].strftime("%Y-%m-%d"), "annualized_vol": round(float(row["roll_vol_20d"]), 4)}
        for _, row in sym_df.dropna(subset=["roll_vol_20d"]).iterrows()
    ]
    drawdown_series = [
        {"date": row["Date"].strftime("%Y-%m-%d"), "drawdown": round(float(row["drawdown"]), 4)}
        for _, row in sym_df.iterrows()
    ]

    # Exposure & tail diagnostics
    expected_bdays = max(1, len(pd.bdate_range(sym_df["Date"].min(), sym_df["Date"].max())))
    data_coverage_pct = round(min(100.0, (len(sym_df) / expected_bdays) * 100.0), 2)
    tail_2pct_days = int(np.sum(returns <= -0.02))

    return {
        "symbol": symbol.strip().upper(),
        "as_of_date": sym_df["Date"].max().strftime("%Y-%m-%d"),
        "observation_count": int(len(sym_df)),
        "risk_score": risk_score,
        "risk_category": risk_category,
        "annualized_volatility": round(ann_vol, 4),
        "max_drawdown": round(max_drawdown, 4),
        "downside_deviation": round(downside_dev, 4),
        "sharpe_ratio": sharpe_ratio,
        "sortino_ratio": sortino_ratio,
        "var_95_historical": round(var_95, 4),
        "cvar_95": round(cvar_95, 4),
        "data_coverage_pct": data_coverage_pct,
        "exposure_analysis": {
            "positive_return_days_pct": round(float(np.mean(returns > 0)) * 100.0, 2),
            "negative_return_days_pct": round(float(np.mean(returns < 0)) * 100.0, 2),
            "tail_drop_gt_2pct_days": tail_2pct_days,
            "worst_single_day_return": round(float(np.min(returns)), 4),
            "best_single_day_return": round(float(np.max(returns)), 4),
        },
        "methodology_json": RISK_METHODOLOGY,
        "contributors_json": contributors,
        "volatility_trend_json": vol_trend[-250:],
        "drawdown_series_json": drawdown_series[-250:],
    }
