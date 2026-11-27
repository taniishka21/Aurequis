"""Chronological Historical Backtesting Engine for AUREQIS.

Signals are computed from point-in-time features available at Close of day t,
and simulated orders are executed strictly at day t+1 Open with explicit
transaction costs and slippage. Zero look-ahead bias.
"""
import io
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.ml.features.engineering import compute_point_in_time_features
from app.ml.models.baseline import evaluate_rule_row
from app.ml.models.lstm_model import predict_lstm_window
from app.ml.models.xgb_model import predict_xgboost_row

BACKTEST_DISCLAIMER = (
    "HISTORICAL SIMULATION ONLY: Results reflect simulated historical execution on past market data "
    "with modeled transaction costs and slippage. They do NOT guarantee or predict future performance."
)


def run_historical_backtest(
    ohlcv_csv_text: str,
    symbol: str,
    options_csv_text: Optional[str] = None,
    model_artifact: Optional[Dict[str, Any]] = None,
    strategy_name: str = "Signal Long / Cash",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    initial_capital: float = 100000.0,
    transaction_cost_bps: float = 10.0,
    slippage_bps: float = 5.0,
    position_size_pct: float = 1.0,
) -> Dict[str, Any]:
    if initial_capital <= 0:
        raise ValueError("Starting capital must be positive.")
    if not (0.05 <= position_size_pct <= 1.0):
        raise ValueError("Position size must be between 5% (0.05) and 100% (1.0).")

    feat_res = compute_point_in_time_features(
        ohlcv_csv_text=ohlcv_csv_text,
        symbol=symbol,
        options_csv_text=options_csv_text,
    )
    df = feat_res.df.copy()
    if start_date:
        df = df[df["Date"] >= pd.to_datetime(start_date)]
    if end_date:
        df = df[df["Date"] <= pd.to_datetime(end_date)]
    df = df.reset_index(drop=True)

    if len(df) < 30:
        raise ValueError(
            f"Insufficient post-warmup bars ({len(df)}) in selected window for chronological backtesting; need >= 30."
        )

    model_type = model_artifact["model_type"] if model_artifact else "rule_based"
    seq_len = int(model_artifact.get("seq_len", 15)) if model_artifact else 1

    # Generate point-in-time signal at close of bar t (available for execution at bar t+1 Open)
    signals: List[str] = []
    for idx in range(len(df)):
        if model_type == "rule_based":
            cls_idx, _, _ = evaluate_rule_row(df.iloc[idx])
            signals.append(["NEGATIVE", "NEUTRAL", "POSITIVE"][cls_idx])
        elif model_type == "xgboost":
            out = predict_xgboost_row(model_artifact, df.iloc[idx])
            signals.append(out["signal_label"])
        elif model_type == "lstm":
            if idx + 1 < seq_len:
                signals.append("NEUTRAL")
            else:
                out = predict_lstm_window(model_artifact, df.iloc[: idx + 1])
                signals.append(out["signal_label"])
        else:
            cls_idx, _, _ = evaluate_rule_row(df.iloc[idx])
            signals.append(["NEGATIVE", "NEUTRAL", "POSITIVE"][cls_idx])

    cash = float(initial_capital)
    shares = 0.0
    entry_price = 0.0
    entry_date = ""
    total_costs = 0.0
    total_slippage = 0.0
    trades: List[Dict[str, Any]] = []
    equity_curve: List[Dict[str, Any]] = []

    bench_shares = initial_capital / float(df["Close"].iloc[0])
    cost_rate = transaction_cost_bps / 10000.0
    slip_rate = slippage_bps / 10000.0

    # Chronological loop: on day t, execute signal generated at day t-1 close using day t Open!
    for idx in range(len(df)):
        bar = df.iloc[idx]
        date_str = str(bar["DateStr"])
        open_p = float(bar["Open"])
        close_p = float(bar["Close"])

        if idx > 0:
            prev_signal = signals[idx - 1]
            # Target: POSITIVE -> enter/hold long; NEGATIVE -> exit to cash; NEUTRAL -> keep or flat if not holding
            if prev_signal == "POSITIVE" and shares == 0.0:
                exec_price = open_p * (1.0 + slip_rate)
                target_budget = cash * position_size_pct
                buy_shares = target_budget / (exec_price * (1.0 + cost_rate))
                if buy_shares > 0:
                    notional = buy_shares * exec_price
                    fee = notional * cost_rate
                    slip_cost = buy_shares * open_p * slip_rate
                    cash -= notional + fee
                    shares = buy_shares
                    entry_price = exec_price
                    entry_date = date_str
                    total_costs += fee
                    total_slippage += slip_cost
                    trades.append(
                        {
                            "date": date_str,
                            "side": "BUY",
                            "signal": prev_signal,
                            "shares": round(buy_shares, 4),
                            "reference_open": round(open_p, 2),
                            "exec_price": round(exec_price, 4),
                            "fee": round(fee, 2),
                            "slippage_cost": round(slip_cost, 2),
                            "realized_pnl": None,
                        }
                    )
            elif prev_signal == "NEGATIVE" and shares > 0.0:
                exec_price = open_p * (1.0 - slip_rate)
                notional = shares * exec_price
                fee = notional * cost_rate
                slip_cost = shares * open_p * slip_rate
                realized_pnl = (exec_price - entry_price) * shares - fee
                cash += notional - fee
                total_costs += fee
                total_slippage += slip_cost
                trades.append(
                    {
                        "date": date_str,
                        "side": "SELL",
                        "signal": prev_signal,
                        "shares": round(shares, 4),
                        "reference_open": round(open_p, 2),
                        "exec_price": round(exec_price, 4),
                        "fee": round(fee, 2),
                        "slippage_cost": round(slip_cost, 2),
                        "realized_pnl": round(realized_pnl, 2),
                        "holding_from": entry_date,
                    }
                )
                shares = 0.0
                entry_price = 0.0

        strategy_equity = cash + shares * close_p
        benchmark_equity = bench_shares * close_p
        equity_curve.append(
            {
                "date": date_str,
                "strategy_equity": round(strategy_equity, 2),
                "benchmark_equity": round(benchmark_equity, 2),
                "signal": signals[idx],
            }
        )

    eq_vals = np.array([p["strategy_equity"] for p in equity_curve], dtype=float)
    bm_vals = np.array([p["benchmark_equity"] for p in equity_curve], dtype=float)

    peaks = np.maximum.accumulate(eq_vals)
    dd_vals = (eq_vals / peaks) - 1.0
    drawdown_curve = [
        {"date": equity_curve[i]["date"], "drawdown": round(float(dd_vals[i]), 4)}
        for i in range(len(equity_curve))
    ]

    final_capital = float(eq_vals[-1])
    total_return = (final_capital / initial_capital) - 1.0
    benchmark_return = (float(bm_vals[-1]) / initial_capital) - 1.0

    n_days = len(eq_vals)
    annualized_return: Optional[float] = None
    if n_days >= 30 and final_capital > 0:
        annualized_return = round(float((final_capital / initial_capital) ** (252.0 / n_days) - 1.0), 4)

    strat_rets = pd.Series(eq_vals).pct_change().dropna().to_numpy(dtype=float)
    sharpe = None
    if len(strat_rets) >= 20 and np.std(strat_rets, ddof=1) > 1e-8:
        sharpe = round(float((np.mean(strat_rets) * 252.0 - 0.04) / (np.std(strat_rets, ddof=1) * np.sqrt(252.0))), 4)

    closed_trades = [t for t in trades if t["side"] == "SELL" and t["realized_pnl"] is not None]
    wins = sum(1 for t in closed_trades if t["realized_pnl"] > 0)
    win_rate = round(wins / len(closed_trades), 4) if closed_trades else None

    return {
        "symbol": symbol.strip().upper(),
        "strategy_name": strategy_name,
        "start_date": equity_curve[0]["date"],
        "end_date": equity_curve[-1]["date"],
        "initial_capital": round(initial_capital, 2),
        "final_capital": round(final_capital, 2),
        "transaction_cost_bps": transaction_cost_bps,
        "slippage_bps": slippage_bps,
        "position_size_pct": position_size_pct,
        "metrics": {
            "total_return": round(total_return, 4),
            "annualized_return": annualized_return,
            "benchmark_total_return": round(benchmark_return, 4),
            "excess_return": round(total_return - benchmark_return, 4),
            "max_drawdown": round(float(dd_vals.min()), 4),
            "sharpe_ratio": sharpe,
            "num_trades": len(trades),
            "closed_trades": len(closed_trades),
            "win_rate": win_rate,
            "total_transaction_costs": round(total_costs, 2),
            "total_slippage_impact": round(total_slippage, 2),
            "bars_evaluated": n_days,
        },
        "equity_curve": equity_curve,
        "drawdown_curve": drawdown_curve,
        "trades": trades,
        "disclaimer": BACKTEST_DISCLAIMER,
    }
