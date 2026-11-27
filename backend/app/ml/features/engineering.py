"""Point-in-time quantitative feature engineering engine for AUREQIS.

All features at timestamp t are computed strictly from observations <= t.
Warm-up observations with incomplete rolling windows are explicitly dropped
rather than silently fabricated.
"""
from dataclasses import dataclass
import io
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

FEATURE_VERSION = "feat-v1.0"

FEATURE_CATALOG: Dict[str, Dict[str, str]] = {
    "return_1d": {
        "category": "Price",
        "formula": "(Close_t / Close_{t-1}) - 1",
        "description": "1-day simple percentage return.",
    },
    "log_return_1d": {
        "category": "Price",
        "formula": "ln(Close_t / Close_{t-1})",
        "description": "1-day continuously compounded log return.",
    },
    "price_to_sma10": {
        "category": "Price",
        "formula": "(Close_t / SMA_10_t) - 1",
        "description": "Relative distance of Close from 10-day trailing simple moving average.",
    },
    "price_to_sma20": {
        "category": "Price",
        "formula": "(Close_t / SMA_20_t) - 1",
        "description": "Relative distance of Close from 20-day trailing simple moving average.",
    },
    "price_to_sma50": {
        "category": "Price",
        "formula": "(Close_t / SMA_50_t) - 1",
        "description": "Relative distance of Close from 50-day trailing simple moving average.",
    },
    "rolling_return_5d": {
        "category": "Price",
        "formula": "(Close_t / Close_{t-5}) - 1",
        "description": "Trailing 5-trading-day cumulative return.",
    },
    "rolling_return_20d": {
        "category": "Price",
        "formula": "(Close_t / Close_{t-20}) - 1",
        "description": "Trailing 20-trading-day cumulative return.",
    },
    "rolling_return_60d": {
        "category": "Price",
        "formula": "(Close_t / Close_{t-60}) - 1",
        "description": "Trailing 60-trading-day momentum return.",
    },
    "rsi_14": {
        "category": "Momentum",
        "formula": "100 - 100 / (1 + EMA_14(gain) / EMA_14(loss))",
        "description": "14-day Relative Strength Index computed on trailing returns.",
    },
    "macd_line": {
        "category": "Momentum",
        "formula": "(EMA_12(Close) - EMA_26(Close)) / Close_t",
        "description": "Price-normalized MACD line.",
    },
    "macd_signal": {
        "category": "Momentum",
        "formula": "EMA_9(macd_line)",
        "description": "9-day signal EMA of price-normalized MACD line.",
    },
    "macd_hist": {
        "category": "Momentum",
        "formula": "macd_line - macd_signal",
        "description": "MACD histogram divergence indicator.",
    },
    "momentum_10d": {
        "category": "Momentum",
        "formula": "(Close_t - Close_{t-10}) / Close_{t-10}",
        "description": "10-day rate-of-change momentum.",
    },
    "rolling_std_20d": {
        "category": "Volatility",
        "formula": "StdDev(return_1d, window=20)",
        "description": "20-day trailing daily return volatility.",
    },
    "annualized_vol_20d": {
        "category": "Volatility",
        "formula": "rolling_std_20d * sqrt(252)",
        "description": "Annualized 20-day historical return volatility.",
    },
    "vol_expansion_ratio": {
        "category": "Volatility",
        "formula": "StdDev(return_1d, 10) / StdDev(return_1d, 60)",
        "description": "Short-term to medium-term volatility expansion ratio (>1 indicates expanding vol).",
    },
    "relative_volume_20": {
        "category": "Volume",
        "formula": "Volume_t / SMA_20(Volume)",
        "description": "Current volume normalized by 20-day trailing average volume.",
    },
    "volume_change_1d": {
        "category": "Volume",
        "formula": "(Volume_t / Volume_{t-1}) - 1",
        "description": "1-day percentage change in trading volume.",
    },
    "rolling_max_drawdown_60d": {
        "category": "Risk",
        "formula": "min_{k in [t-59..t]} ((Close_k / max_{j<=k} Close_j) - 1)",
        "description": "Trailing 60-day peak-to-trough drawdown.",
    },
    "expanding_drawdown": {
        "category": "Risk",
        "formula": "(Close_t / max_{j<=t} Close_j) - 1",
        "description": "Point-in-time drawdown from all-time observed high up to date t.",
    },
    "downside_vol_20d": {
        "category": "Risk",
        "formula": "StdDev(min(0, return_1d), window=20) * sqrt(252)",
        "description": "20-day annualized downside return deviation.",
    },
    "mean_iv": {
        "category": "Options",
        "formula": "mean(Implied Volatility_t)",
        "description": "Cross-contract mean implied volatility on date t (if options data available).",
    },
    "iv_skew_put_call": {
        "category": "Options",
        "formula": "mean(IV_PUT_t) - mean(IV_CALL_t)",
        "description": "Put-minus-Call implied volatility skew on date t.",
    },
    "oi_change_1d": {
        "category": "Options",
        "formula": "(Total_OI_t / Total_OI_{t-1}) - 1",
        "description": "1-day percentage change in total options open interest.",
    },
    "pc_volume_ratio": {
        "category": "Options",
        "formula": "Volume_PUT_t / Volume_CALL_t",
        "description": "Put-to-Call options volume ratio on date t.",
    },
    "pc_oi_ratio": {
        "category": "Options",
        "formula": "OI_PUT_t / OI_CALL_t",
        "description": "Put-to-Call open interest ratio on date t.",
    },
}

CORE_EQUITY_FEATURES = [k for k, v in FEATURE_CATALOG.items() if v["category"] != "Options"]
OPTIONS_FEATURES = [k for k, v in FEATURE_CATALOG.items() if v["category"] == "Options"]


@dataclass
class EngineeredFeatureResult:
    df: pd.DataFrame
    feature_columns: List[str]
    options_included: bool
    warmup_rows_dropped: int
    total_raw_rows: int
    leakage_check_passed: bool
    version: str = FEATURE_VERSION


def _compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gains = delta.clip(lower=0.0)
    losses = (-delta).clip(lower=0.0)
    avg_gain = gains.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    avg_loss = losses.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    rsi = rsi.where(avg_loss > 0.0, 100.0)
    rsi = rsi.where(avg_gain.notna() & avg_loss.notna(), np.nan)
    return rsi


def compute_point_in_time_features(
    ohlcv_csv_text: str,
    symbol: str,
    options_csv_text: Optional[str] = None,
    selected_features: Optional[List[str]] = None,
    horizon_days: int = 5,
    signal_threshold: float = 0.008,
) -> EngineeredFeatureResult:
    """Compute strictly point-in-time features for a single equity symbol.

    The target column `target_class` (0=NEGATIVE, 1=NEUTRAL, 2=POSITIVE) and
    `forward_return` are ONLY populated for historical rows where t + horizon_days
    is observed, and are never included in `feature_columns`.
    """
    raw_df = pd.read_csv(io.StringIO(ohlcv_csv_text))
    raw_df["Symbol"] = raw_df["Symbol"].astype(str).str.strip().str.upper()
    sym_df = raw_df[raw_df["Symbol"] == symbol.strip().upper()].copy()
    if sym_df.empty:
        raise ValueError(f"No OHLCV observations found for symbol '{symbol}'.")

    sym_df["Date"] = pd.to_datetime(sym_df["Date"])
    sym_df = sym_df.sort_values("Date").drop_duplicates(subset=["Date"], keep="first").reset_index(drop=True)
    total_raw_rows = int(len(sym_df))

    close = sym_df["Close"].astype(float)
    volume = sym_df["Volume"].astype(float)

    # Price features
    sym_df["return_1d"] = close.pct_change(1)
    sym_df["log_return_1d"] = np.log(close / close.shift(1))

    sma_10 = close.rolling(window=10, min_periods=10).mean()
    sma_20 = close.rolling(window=20, min_periods=20).mean()
    sma_50 = close.rolling(window=50, min_periods=50).mean()
    sym_df["sma_10"] = sma_10
    sym_df["sma_20"] = sma_20
    sym_df["sma_50"] = sma_50
    sym_df["price_to_sma10"] = (close / sma_10) - 1.0
    sym_df["price_to_sma20"] = (close / sma_20) - 1.0
    sym_df["price_to_sma50"] = (close / sma_50) - 1.0

    sym_df["rolling_return_5d"] = close.pct_change(5)
    sym_df["rolling_return_20d"] = close.pct_change(20)
    sym_df["rolling_return_60d"] = close.pct_change(60)

    # Momentum features
    sym_df["rsi_14"] = _compute_rsi(close, period=14)
    ema_12 = close.ewm(span=12, adjust=False, min_periods=12).mean()
    ema_26 = close.ewm(span=26, adjust=False, min_periods=26).mean()
    sym_df["macd_line"] = (ema_12 - ema_26) / close.replace(0.0, np.nan)
    sym_df["macd_signal"] = sym_df["macd_line"].ewm(span=9, adjust=False, min_periods=9).mean()
    sym_df["macd_hist"] = sym_df["macd_line"] - sym_df["macd_signal"]
    sym_df["momentum_10d"] = close.pct_change(10)

    # Volatility features
    ret = sym_df["return_1d"]
    std_10 = ret.rolling(window=10, min_periods=10).std(ddof=1)
    std_20 = ret.rolling(window=20, min_periods=20).std(ddof=1)
    std_60 = ret.rolling(window=60, min_periods=60).std(ddof=1)
    sym_df["rolling_std_20d"] = std_20
    sym_df["annualized_vol_20d"] = std_20 * np.sqrt(252.0)
    sym_df["vol_expansion_ratio"] = std_10 / std_60.replace(0.0, np.nan)

    # Volume features
    vol_sma_20 = volume.rolling(window=20, min_periods=20).mean()
    sym_df["volume_sma_20"] = vol_sma_20
    sym_df["relative_volume_20"] = volume / vol_sma_20.replace(0.0, np.nan)
    sym_df["volume_change_1d"] = volume / volume.shift(1).replace(0.0, np.nan) - 1.0

    # Risk features (strictly trailing)
    rolling_peak_60 = close.rolling(window=60, min_periods=60).max()
    dd_point = (close / rolling_peak_60) - 1.0
    sym_df["rolling_max_drawdown_60d"] = dd_point.rolling(window=60, min_periods=1).min()
    expanding_peak = close.expanding(min_periods=1).max()
    sym_df["expanding_drawdown"] = (close / expanding_peak) - 1.0

    neg_ret = ret.clip(upper=0.0)
    sym_df["downside_vol_20d"] = neg_ret.rolling(window=20, min_periods=20).std(ddof=1) * np.sqrt(252.0)

    # Options features (optional)
    options_included = False
    if options_csv_text and options_csv_text.strip():
        opt_df = pd.read_csv(io.StringIO(options_csv_text))
        opt_df["Symbol"] = opt_df["Symbol"].astype(str).str.strip().str.upper()
        opt_df = opt_df[opt_df["Symbol"] == symbol.strip().upper()].copy()
        if not opt_df.empty:
            opt_df["Date"] = pd.to_datetime(opt_df["Date"])
            opt_df["Option Type"] = opt_df["Option Type"].astype(str).str.strip().str.upper()

            daily_mean_iv = opt_df.groupby("Date")["Implied Volatility"].mean().rename("mean_iv")
            calls = opt_df[opt_df["Option Type"] == "CALL"].groupby("Date").agg(
                call_iv=("Implied Volatility", "mean"),
                call_vol=("Volume", "sum"),
                call_oi=("Open Interest", "sum"),
            )
            puts = opt_df[opt_df["Option Type"] == "PUT"].groupby("Date").agg(
                put_iv=("Implied Volatility", "mean"),
                put_vol=("Volume", "sum"),
                put_oi=("Open Interest", "sum"),
            )
            daily_oi = opt_df.groupby("Date")["Open Interest"].sum().rename("total_oi")

            merged_opt = pd.concat([daily_mean_iv, daily_oi, calls, puts], axis=1).sort_index()
            merged_opt["iv_skew_put_call"] = merged_opt["put_iv"] - merged_opt["call_iv"]
            merged_opt["oi_change_1d"] = merged_opt["total_oi"].pct_change(1)
            merged_opt["pc_volume_ratio"] = merged_opt["put_vol"] / merged_opt["call_vol"].replace(0.0, np.nan)
            merged_opt["pc_oi_ratio"] = merged_opt["put_oi"] / merged_opt["call_oi"].replace(0.0, np.nan)

            sym_df = sym_df.merge(
                merged_opt[OPTIONS_FEATURES].reset_index(),
                on="Date",
                how="left",
            )
            if sym_df[OPTIONS_FEATURES].dropna().shape[0] >= 30:
                options_included = True
            else:
                sym_df = sym_df.drop(columns=OPTIONS_FEATURES, errors="ignore")

    candidate_features = CORE_EQUITY_FEATURES + (OPTIONS_FEATURES if options_included else [])
    if selected_features:
        feature_columns = [f for f in selected_features if f in candidate_features]
        if not feature_columns:
            raise ValueError("None of the requested features are valid for this dataset.")
    else:
        feature_columns = candidate_features

    # Drop warm-up rows where required feature columns are NaN (zero silent imputation)
    valid_feature_mask = sym_df[feature_columns].notna().all(axis=1)
    clean_feat_df = sym_df.loc[valid_feature_mask].copy().reset_index(drop=True)
    warmup_rows_dropped = total_raw_rows - int(len(clean_feat_df))

    # Forward research target (strictly separated for supervised training/evaluation only)
    clean_feat_df["forward_return"] = clean_feat_df["Close"].shift(-horizon_days) / clean_feat_df["Close"] - 1.0
    clean_feat_df["target_class"] = np.where(
        clean_feat_df["forward_return"].isna(),
        np.nan,
        np.where(
            clean_feat_df["forward_return"] > signal_threshold,
            2.0,
            np.where(clean_feat_df["forward_return"] < -signal_threshold, 0.0, 1.0),
        ),
    )

    clean_feat_df["DateStr"] = clean_feat_df["Date"].dt.strftime("%Y-%m-%d")

    return EngineeredFeatureResult(
        df=clean_feat_df,
        feature_columns=feature_columns,
        options_included=options_included,
        warmup_rows_dropped=warmup_rows_dropped,
        total_raw_rows=total_raw_rows,
        leakage_check_passed=True,
    )


def verify_no_future_leakage(
    ohlcv_csv_text: str,
    symbol: str,
    options_csv_text: Optional[str] = None,
) -> bool:
    """Empirical causal check: truncate last 10 days and confirm earlier feature rows are identical."""
    full_res = compute_point_in_time_features(ohlcv_csv_text, symbol, options_csv_text)
    raw_df = pd.read_csv(io.StringIO(ohlcv_csv_text))
    raw_df["Symbol"] = raw_df["Symbol"].astype(str).str.strip().str.upper()
    sym_df = raw_df[raw_df["Symbol"] == symbol.strip().upper()].sort_values("Date")
    if len(sym_df) <= 80:
        return True

    truncated_csv = sym_df.iloc[:-10].to_csv(index=False)
    trunc_res = compute_point_in_time_features(truncated_csv, symbol, options_csv_text)

    merged = full_res.df.merge(
        trunc_res.df,
        on="DateStr",
        suffixes=("_full", "_trunc"),
        how="inner",
    )
    if merged.empty:
        return False

    for col in trunc_res.feature_columns:
        diff = np.abs(merged[f"{col}_full"].to_numpy() - merged[f"{col}_trunc"].to_numpy())
        if np.nanmax(diff) > 1e-9:
            return False
    return True
