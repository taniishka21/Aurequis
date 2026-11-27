"""Deterministic generator for AUREQIS illustrative sample datasets.

Generates realistic multi-regime equity OHLCV and options chain CSV payloads
explicitly labeled as synthetic/illustrative research data.
"""
from typing import Tuple

import numpy as np
import pandas as pd


def generate_sample_datasets(seed: int = 42) -> Tuple[str, str, str]:
    """Return (ohlcv_csv, options_csv, invalid_sample_csv)."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start="2024-01-02", periods=460)

    specs = [
        {"symbol": "TECH_ALPHA", "start_price": 185.0, "base_vol": 0.0155, "drift": 0.00045, "base_volm": 2_400_000},
        {"symbol": "FIN_BETA", "start_price": 92.0, "base_vol": 0.0130, "drift": 0.00028, "base_volm": 1_650_000},
    ]

    ohlcv_rows = []
    options_rows = []

    for spec in specs:
        price = spec["start_price"]
        vol_state = spec["base_vol"]
        prev_ret = 0.0
        sym = spec["symbol"]

        for idx, dt in enumerate(dates):
            # Regime shifts to exercise momentum, drawdown, and volatility expansion features
            regime_drift = spec["drift"]
            regime_vol_mult = 1.0
            if 110 <= idx <= 155:
                regime_drift = -0.0018
                regime_vol_mult = 1.65
            elif 260 <= idx <= 315:
                regime_drift = 0.0014
                regime_vol_mult = 0.90
            elif 350 <= idx <= 390:
                regime_drift = -0.0012
                regime_vol_mult = 1.45

            # GARCH-like volatility clustering + mild autocorrelation
            vol_state = 0.85 * vol_state + 0.15 * (spec["base_vol"] * regime_vol_mult) + 0.12 * abs(prev_ret)
            ret = regime_drift + 0.08 * prev_ret + rng.normal(0.0, vol_state)
            ret = float(np.clip(ret, -0.085, 0.085))
            prev_ret = ret

            open_p = price * (1.0 + rng.normal(0.0, 0.0025))
            close_p = price * (1.0 + ret)
            intraday_spread = abs(close_p - open_p) + price * abs(rng.normal(0.004, 0.002))
            high_p = max(open_p, close_p) + abs(rng.normal(0.3, 0.2)) * intraday_spread
            low_p = max(1.0, min(open_p, close_p) - abs(rng.normal(0.3, 0.2)) * intraday_spread)
            volume = int(spec["base_volm"] * (1.0 + 18.0 * abs(ret) + rng.uniform(-0.22, 0.35)))

            ohlcv_rows.append(
                {
                    "Date": dt.strftime("%Y-%m-%d"),
                    "Symbol": sym,
                    "Open": round(open_p, 2),
                    "High": round(high_p, 2),
                    "Low": round(low_p, 2),
                    "Close": round(close_p, 2),
                    "Adjusted Close": round(close_p, 2),
                    "Volume": max(1000, volume),
                }
            )
            price = close_p

            # Add representative ATM/OTM CALL & PUT options chain rows
            expiry = (dt + pd.Timedelta(days=30)).strftime("%Y-%m-%d")
            atm_strike = round(close_p / 5.0) * 5.0
            base_iv = float(np.clip(vol_state * np.sqrt(252) * 1.15, 0.12, 0.75))
            put_skew = 0.035 if ret < 0 else 0.015

            for opt_type, strike_offset, iv_adj in [
                ("CALL", 0.0, 0.0),
                ("CALL", 5.0, -0.01),
                ("PUT", 0.0, put_skew),
                ("PUT", -5.0, put_skew + 0.02),
            ]:
                strike = max(5.0, atm_strike + strike_offset)
                iv = round(float(np.clip(base_iv + iv_adj + rng.normal(0, 0.008), 0.10, 0.90)), 4)
                intrinsic = max(0.0, (close_p - strike) if opt_type == "CALL" else (strike - close_p))
                time_val = close_p * iv * np.sqrt(30 / 365) * 0.4
                last_p = round(max(0.15, intrinsic + time_val), 2)
                opt_vol = int(max(50, rng.integers(300, 2800) * (1.3 if (opt_type == "PUT" and ret < 0) else 1.0)))
                oi = int(max(200, rng.integers(2500, 14000) * (1.2 if opt_type == "PUT" and ret < -0.01 else 1.0)))

                options_rows.append(
                    {
                        "Date": dt.strftime("%Y-%m-%d"),
                        "Symbol": sym,
                        "Expiry": expiry,
                        "Strike": round(strike, 2),
                        "Option Type": opt_type,
                        "Last Price": last_p,
                        "Volume": opt_vol,
                        "Open Interest": oi,
                        "Implied Volatility": iv,
                    }
                )

    ohlcv_csv = pd.DataFrame(ohlcv_rows).to_csv(index=False)
    options_csv = pd.DataFrame(options_rows).to_csv(index=False)

    invalid_df = pd.DataFrame(
        [
            {"Date": "2024-01-02", "Symbol": "BAD_EQ", "Open": 100.0, "High": 102.0, "Low": 99.0, "Close": 101.0, "Volume": 10000},
            {"Date": "2024-01-02", "Symbol": "BAD_EQ", "Open": 100.0, "High": 102.0, "Low": 99.0, "Close": 101.0, "Volume": 10000},
            {"Date": "invalid-date", "Symbol": "BAD_EQ", "Open": -5.0, "High": 95.0, "Low": 98.0, "Close": 99.0, "Volume": -50},
            {"Date": "2024-01-04", "Symbol": "BAD_EQ", "Open": 101.0, "High": 99.0, "Low": 102.0, "Close": None, "Volume": 5000},
        ]
    )
    invalid_csv = invalid_df.to_csv(index=False)
    return ohlcv_csv, options_csv, invalid_csv
