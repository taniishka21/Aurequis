"""Explainable AI module integrating SHAP TreeExplainer with honest fallbacks."""
from typing import Any, Dict, List
import numpy as np
import pandas as pd
import shap

from app.ml.features.engineering import FEATURE_CATALOG

HUMAN_LABELS = {
    "return_1d": "1-day return",
    "log_return_1d": "1-day log return",
    "price_to_sma10": "Price vs 10-day SMA",
    "price_to_sma20": "Price vs 20-day SMA",
    "price_to_sma50": "Price vs 50-day SMA",
    "rolling_return_5d": "5-day rolling return",
    "rolling_return_20d": "20-day momentum",
    "rolling_return_60d": "60-day momentum",
    "rsi_14": "14-day RSI",
    "macd_line": "MACD trend line",
    "macd_signal": "MACD signal line",
    "macd_hist": "MACD histogram",
    "momentum_10d": "10-day momentum",
    "rolling_std_20d": "20-day return volatility",
    "annualized_vol_20d": "20-day annualized volatility",
    "vol_expansion_ratio": "Volatility expansion ratio",
    "relative_volume_20": "Relative volume vs 20-day avg",
    "volume_change_1d": "1-day volume change",
    "rolling_max_drawdown_60d": "60-day rolling drawdown",
    "expanding_drawdown": "Expanding peak drawdown",
    "downside_vol_20d": "20-day downside volatility",
    "mean_iv": "Options mean implied volatility",
    "iv_skew_put_call": "Put-Call IV skew",
    "oi_change_1d": "Options open interest change",
    "pc_volume_ratio": "Put-Call volume ratio",
    "pc_oi_ratio": "Put-Call open interest ratio",
}


def _format_factor_phrase(feature: str, value: float, impact: float) -> str:
    label = HUMAN_LABELS.get(feature, feature)
    if feature in {
        "return_1d",
        "log_return_1d",
        "price_to_sma10",
        "price_to_sma20",
        "price_to_sma50",
        "rolling_return_5d",
        "rolling_return_20d",
        "rolling_return_60d",
        "momentum_10d",
        "rolling_max_drawdown_60d",
        "expanding_drawdown",
        "annualized_vol_20d",
        "downside_vol_20d",
        "mean_iv",
        "volume_change_1d",
        "oi_change_1d",
    }:
        val_str = f"{value * 100:+.2f}%"
    else:
        val_str = f"{value:.3f}"
    sign_word = "supporting" if impact >= 0 else "opposing"
    return f"{label} ({val_str}) [{sign_word} impact {impact:+.4f}]"


def _build_plain_language_summary(
    signal_label: str,
    method: str,
    supporting: List[str],
    opposing: List[str],
) -> str:
    sup_text = "; ".join(supporting[:3]) if supporting else "no dominant supporting factors"
    opp_text = "; ".join(opposing[:2]) if opposing else "no major opposing factors"
    return (
        f"Research label: {signal_label} (generated via {method}). "
        f"Primary supporting drivers: {sup_text}. "
        f"Primary opposing drivers: {opp_text}."
    )


def explain_xgboost_prediction(
    artifact: Dict[str, Any],
    X_row: pd.DataFrame,
    pred_class: int,
    signal_label: str,
) -> Dict[str, Any]:
    features: List[str] = artifact["selected_features"]
    model = artifact["model"]
    unique_classes: List[int] = artifact["unique_train_classes"]

    explainer = shap.TreeExplainer(model)
    shap_vals = explainer.shap_values(X_row)
    expected_val = explainer.expected_value

    # Resolve target class index within local classes trained by XGBoost
    if pred_class in unique_classes:
        local_cls_idx = unique_classes.index(pred_class)
    else:
        local_cls_idx = int(np.argmax(model.predict_proba(X_row)[0]))

    # Handle shap>=0.45 array shapes: (n_samples, n_features, n_classes) or list of (n_samples, n_features)
    if isinstance(shap_vals, list):
        row_shap = np.asarray(shap_vals[local_cls_idx][0], dtype=float)
        base_val = float(np.asarray(expected_val).ravel()[local_cls_idx])
    elif getattr(shap_vals, "ndim", 0) == 3:
        row_shap = np.asarray(shap_vals[0, :, local_cls_idx], dtype=float)
        base_val = float(np.asarray(expected_val).ravel()[local_cls_idx])
    else:
        row_shap = np.asarray(shap_vals[0], dtype=float)
        base_val = float(np.asarray(expected_val).ravel()[0])

    # Global importance over stored training background matrix
    bg_X = artifact.get("background_X")
    global_importance: List[Dict[str, Any]] = []
    if bg_X is not None and len(bg_X) > 0:
        bg_df = pd.DataFrame(bg_X, columns=features)
        bg_shap = explainer.shap_values(bg_df)
        if isinstance(bg_shap, list):
            bg_arr = np.asarray(bg_shap[local_cls_idx], dtype=float)
        elif getattr(bg_shap, "ndim", 0) == 3:
            bg_arr = np.asarray(bg_shap[:, :, local_cls_idx], dtype=float)
        else:
            bg_arr = np.asarray(bg_shap, dtype=float)
        mean_abs = np.mean(np.abs(bg_arr), axis=0)
    else:
        mean_abs = np.abs(row_shap)

    for feat, imp in sorted(zip(features, mean_abs), key=lambda x: x[1], reverse=True):
        global_importance.append(
            {
                "feature": feat,
                "label": HUMAN_LABELS.get(feat, feat),
                "category": FEATURE_CATALOG.get(feat, {}).get("category", "Other"),
                "importance": round(float(imp), 5),
            }
        )

    contributions: List[Dict[str, Any]] = []
    for idx, feat in enumerate(features):
        val = float(X_row.iloc[0, idx])
        imp = float(row_shap[idx])
        contributions.append(
            {
                "feature": feat,
                "label": HUMAN_LABELS.get(feat, feat),
                "value": round(val, 6),
                "impact": round(imp, 5),
                "abs_impact": round(abs(imp), 5),
                "direction": "positive" if imp >= 0 else "negative",
            }
        )

    contributions.sort(key=lambda item: item["abs_impact"], reverse=True)

    supporting = [
        _format_factor_phrase(c["feature"], c["value"], c["impact"])
        for c in contributions
        if c["impact"] > 0
    ][:4]
    opposing = [
        _format_factor_phrase(c["feature"], c["value"], c["impact"])
        for c in contributions
        if c["impact"] < 0
    ][:4]

    method = "SHAP TreeExplainer"
    return {
        "method": method,
        "base_value": round(base_val, 5),
        "feature_contributions": contributions,
        "global_importance": global_importance,
        "supporting_factors": supporting,
        "opposing_factors": opposing,
        "plain_language_summary": _build_plain_language_summary(signal_label, method, supporting, opposing),
    }


def explain_rule_based_prediction(
    rule_contributions: List[Dict[str, Any]],
    signal_label: str,
) -> Dict[str, Any]:
    sorted_contrib = sorted(rule_contributions, key=lambda x: abs(x["impact"]), reverse=True)
    contributions = [
        {
            "feature": c["feature"],
            "label": HUMAN_LABELS.get(c["feature"], c["feature"]),
            "value": c["value"],
            "impact": c["impact"],
            "abs_impact": round(abs(c["impact"]), 4),
            "direction": c["direction"],
            "description": c["description"],
        }
        for c in sorted_contrib
    ]
    global_importance = [
        {
            "feature": c["feature"],
            "label": c["label"],
            "category": FEATURE_CATALOG.get(c["feature"], {}).get("category", "Other"),
            "importance": c["abs_impact"],
        }
        for c in contributions
    ]
    supporting = [c["description"] + f" (value={c['value']:.4f})" for c in sorted_contrib if c["impact"] > 0][:4]
    opposing = [c["description"] + f" (value={c['value']:.4f})" for c in sorted_contrib if c["impact"] < 0][:4]
    method = "Rule Decomposition Fallback (Exact Technical Rules; SHAP N/A)"
    return {
        "method": method,
        "base_value": 0.0,
        "feature_contributions": contributions,
        "global_importance": global_importance,
        "supporting_factors": supporting,
        "opposing_factors": opposing,
        "plain_language_summary": _build_plain_language_summary(signal_label, method, supporting, opposing),
    }


def explain_lstm_prediction(
    features: List[str],
    latest_row: pd.Series,
    gradient_attribution: List[float],
    signal_label: str,
) -> Dict[str, Any]:
    contributions = []
    for feat, attr in zip(features, gradient_attribution):
        val = float(latest_row[feat])
        imp = float(attr)
        contributions.append(
            {
                "feature": feat,
                "label": HUMAN_LABELS.get(feat, feat),
                "value": round(val, 6),
                "impact": round(imp, 5),
                "abs_impact": round(abs(imp), 5),
                "direction": "positive" if imp >= 0 else "negative",
            }
        )
    contributions.sort(key=lambda x: x["abs_impact"], reverse=True)
    global_importance = [
        {
            "feature": c["feature"],
            "label": c["label"],
            "category": FEATURE_CATALOG.get(c["feature"], {}).get("category", "Other"),
            "importance": c["abs_impact"],
        }
        for c in contributions
    ]
    supporting = [
        _format_factor_phrase(c["feature"], c["value"], c["impact"])
        for c in contributions
        if c["impact"] > 0
    ][:4]
    opposing = [
        _format_factor_phrase(c["feature"], c["value"], c["impact"])
        for c in contributions
        if c["impact"] < 0
    ][:4]
    method = "PyTorch Input-Gradient Attribution Fallback (TreeSHAP N/A for LSTM)"
    return {
        "method": method,
        "base_value": 0.0,
        "feature_contributions": contributions,
        "global_importance": global_importance,
        "supporting_factors": supporting,
        "opposing_factors": opposing,
        "plain_language_summary": _build_plain_language_summary(signal_label, method, supporting, opposing),
    }
