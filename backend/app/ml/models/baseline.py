"""Transparent Rule-Based Baseline model for AUREQIS."""
from typing import Any, Dict, List, Tuple
import numpy as np
import pandas as pd

CLASS_LABELS = ["NEGATIVE", "NEUTRAL", "POSITIVE"]


def evaluate_rule_row(row: pd.Series) -> Tuple[int, np.ndarray, List[Dict[str, Any]]]:
    """Evaluate a single feature row using documented technical indicator thresholds.

    Returns (predicted_class_idx, pseudo_probabilities[3], rule_contributions).
    """
    score = 0.0
    contributions: List[Dict[str, Any]] = []

    def add_rule(feature: str, weight: float, reason: str, raw_val: float) -> None:
        nonlocal score
        score += weight
        contributions.append(
            {
                "feature": feature,
                "value": round(float(raw_val), 6),
                "impact": round(float(weight), 4),
                "direction": "positive" if weight > 0 else ("negative" if weight < 0 else "neutral"),
                "description": reason,
            }
        )

    mom60 = float(row.get("rolling_return_60d", 0.0))
    if mom60 > 0.025:
        add_rule("rolling_return_60d", 0.25, "Positive 60-day momentum (> +2.5%)", mom60)
    elif mom60 < -0.025:
        add_rule("rolling_return_60d", -0.25, "Negative 60-day momentum (< -2.5%)", mom60)
    else:
        add_rule("rolling_return_60d", 0.0, "Flat 60-day momentum", mom60)

    p_sma20 = float(row.get("price_to_sma20", 0.0))
    if p_sma20 > 0.01:
        add_rule("price_to_sma20", 0.20, "Price trading above 20-day SMA (> +1%)", p_sma20)
    elif p_sma20 < -0.01:
        add_rule("price_to_sma20", -0.20, "Price trading below 20-day SMA (< -1%)", p_sma20)
    else:
        add_rule("price_to_sma20", 0.0, "Price near 20-day SMA", p_sma20)

    macd_h = float(row.get("macd_hist", 0.0))
    if macd_h > 0.0005:
        add_rule("macd_hist", 0.20, "Positive MACD histogram trend", macd_h)
    elif macd_h < -0.0005:
        add_rule("macd_hist", -0.20, "Negative MACD histogram divergence", macd_h)
    else:
        add_rule("macd_hist", 0.0, "Neutral MACD histogram", macd_h)

    rsi = float(row.get("rsi_14", 50.0))
    if 48.0 <= rsi <= 68.0:
        add_rule("rsi_14", 0.15, "Constructive RSI range (48–68)", rsi)
    elif rsi > 72.0:
        add_rule("rsi_14", -0.15, "Overbought RSI warning (> 72)", rsi)
    elif rsi < 35.0:
        add_rule("rsi_14", -0.15, "Weak / oversold RSI pressure (< 35)", rsi)
    else:
        add_rule("rsi_14", 0.0, "Neutral RSI zone", rsi)

    rel_vol = float(row.get("relative_volume_20", 1.0))
    if rel_vol > 1.15 and score > 0:
        add_rule("relative_volume_20", 0.10, "Volume expansion confirming upward trend", rel_vol)
    elif rel_vol > 1.15 and score < 0:
        add_rule("relative_volume_20", -0.10, "Elevated volume during downward pressure", rel_vol)
    else:
        add_rule("relative_volume_20", 0.0, "Normal relative volume", rel_vol)

    vol_exp = float(row.get("vol_expansion_ratio", 1.0))
    if vol_exp > 1.30:
        add_rule("vol_expansion_ratio", -0.15, "Volatility expansion stress (> 1.30x)", vol_exp)
    elif vol_exp < 1.05:
        add_rule("vol_expansion_ratio", 0.10, "Stable / contained volatility regime", vol_exp)
    else:
        add_rule("vol_expansion_ratio", 0.0, "Moderate volatility ratio", vol_exp)

    dd60 = float(row.get("rolling_max_drawdown_60d", 0.0))
    if dd60 < -0.08:
        add_rule("rolling_max_drawdown_60d", -0.15, "Elevated 60-day drawdown (< -8%)", dd60)
    else:
        add_rule("rolling_max_drawdown_60d", 0.05, "Contained 60-day drawdown", dd60)

    # Map deterministic score in [-1.0, +1.0] to class probabilities
    # Positive score raises P(POSITIVE), negative raises P(NEGATIVE), near 0 favors NEUTRAL
    pos_logit = score * 2.4
    neg_logit = -score * 2.4
    neu_logit = 0.65 - abs(score) * 1.4
    logits = np.array([neg_logit, neu_logit, pos_logit], dtype=float)
    exp_l = np.exp(logits - np.max(logits))
    probs = exp_l / exp_l.sum()

    if score >= 0.25:
        pred_cls = 2
    elif score <= -0.25:
        pred_cls = 0
    else:
        pred_cls = 1

    return pred_cls, probs, contributions


def predict_rule_based_batch(df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
    preds = []
    probs = []
    for _, row in df.iterrows():
        c, p, _ = evaluate_rule_row(row)
        preds.append(c)
        probs.append(p)
    return np.array(preds, dtype=int), np.vstack(probs)
