"""Chronological evaluation metrics and expanding-window walk-forward validator."""
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from app.ml.models.baseline import predict_rule_based_batch
from app.ml.models.xgb_model import train_xgboost_pipeline

CLASS_LABELS = ["NEGATIVE", "NEUTRAL", "POSITIVE"]


def compute_classification_metrics(
    y_true: np.ndarray,
    probs: np.ndarray,
) -> Dict[str, Any]:
    y_pred = np.argmax(probs, axis=1)
    acc = float(accuracy_score(y_true, y_pred))
    prec = float(precision_score(y_true, y_pred, average="weighted", zero_division=0))
    rec = float(recall_score(y_true, y_pred, average="weighted", zero_division=0))
    f1 = float(f1_score(y_true, y_pred, average="weighted", zero_division=0))

    cm = confusion_matrix(y_true, y_pred, labels=[0, 1, 2]).tolist()

    # Multi-class Brier score: mean squared error across one-hot class matrix
    one_hot = np.zeros((len(y_true), 3), dtype=float)
    for idx, cls_val in enumerate(y_true):
        if 0 <= int(cls_val) < 3:
            one_hot[idx, int(cls_val)] = 1.0
    brier = float(np.mean(np.sum((probs - one_hot) ** 2, axis=1)))

    roc_auc: Optional[float] = None
    roc_note = "Computed (OvR weighted)"
    present = np.unique(y_true)
    if len(present) == 3:
        try:
            roc_auc = float(roc_auc_score(y_true, probs, multi_class="ovr", average="weighted", labels=[0, 1, 2]))
        except Exception:
            roc_auc = None
            roc_note = "Unavailable due to degenerate probability distribution"
    elif len(present) == 2:
        try:
            pos_cls = int(present.max())
            roc_auc = float(roc_auc_score((y_true == pos_cls).astype(int), probs[:, pos_cls]))
            roc_note = f"Binary OvR ({CLASS_LABELS[pos_cls]} vs rest)"
        except Exception:
            roc_auc = None
            roc_note = "Unavailable"
    else:
        roc_note = "Only 1 target class present in test slice; ROC-AUC undefined"

    return {
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1_score": round(f1, 4),
        "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
        "roc_auc_note": roc_note,
        "brier_score": round(brier, 4),
        "confusion_matrix": cm,
        "class_labels": CLASS_LABELS,
        "sample_count": int(len(y_true)),
    }


def run_walk_forward_validation(
    labeled_df: pd.DataFrame,
    feature_columns: List[str],
    model_type: str,
    hyperparams: Optional[Dict[str, Any]] = None,
    n_folds: int = 3,
) -> Dict[str, Any]:
    """Run expanding-window chronological walk-forward folds."""
    n = len(labeled_df)
    folds: List[Dict[str, Any]] = []
    if n < 90:
        return {
            "n_folds": 0,
            "folds": [],
            "mean_accuracy": None,
            "mean_f1": None,
            "note": "Dataset too short (<90 rows) for multi-fold walk-forward validation.",
        }

    # Fold boundaries: e.g. train up to 50%, 65%, 80%; evaluate next 15% slice each fold
    splits = [(0.50, 0.65), (0.65, 0.80), (0.80, 0.95)][:n_folds]
    for fold_idx, (tr_frac, te_frac) in enumerate(splits, start=1):
        tr_end = int(n * tr_frac)
        te_end = min(n, int(n * te_frac))
        if te_end - tr_end < 15:
            continue

        fold_sub = labeled_df.iloc[:te_end].copy()
        test_slice = labeled_df.iloc[tr_end:te_end].copy()
        y_true = test_slice["target_class"].astype(int).to_numpy()

        if model_type == "rule_based":
            _, probs = predict_rule_based_batch(test_slice)
            m = compute_classification_metrics(y_true, probs)
        elif model_type == "xgboost":
            # Fit on [:tr_end] inside a sub-pipeline using [:tr_end] as train/val and [tr_end:te_end] as test
            res = train_xgboost_pipeline(fold_sub, feature_columns, hyperparams=hyperparams)
            m = compute_classification_metrics(res["y_test"], res["test_probs"])
        else:
            # For LSTM, keep lightweight fold check via rule/xgboost fallback note to avoid excessive CPU latency
            return {
                "n_folds": 0,
                "folds": [],
                "mean_accuracy": None,
                "mean_f1": None,
                "note": "LSTM uses single chronological train/val/test holdout to keep runtime deterministic.",
            }

        folds.append(
            {
                "fold": fold_idx,
                "train_range": f"{labeled_df['DateStr'].iloc[0]} -> {labeled_df['DateStr'].iloc[tr_end - 1]}",
                "eval_range": f"{test_slice['DateStr'].iloc[0]} -> {test_slice['DateStr'].iloc[-1]}",
                "accuracy": m["accuracy"],
                "f1_score": m["f1_score"],
                "brier_score": m["brier_score"],
            }
        )

    mean_acc = round(float(np.mean([f["accuracy"] for f in folds])), 4) if folds else None
    mean_f1 = round(float(np.mean([f["f1_score"] for f in folds])), 4) if folds else None

    return {
        "n_folds": len(folds),
        "folds": folds,
        "mean_accuracy": mean_acc,
        "mean_f1": mean_f1,
        "note": "Strict expanding-window chronological evaluation; zero random shuffling.",
    }
