"""XGBoost multi-class research model with chronological splits, OOD detection, and calibration checks."""
import io
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_selection import mutual_info_classif
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import brier_score_loss
import xgboost as xgb

CLASS_LABELS = ["NEGATIVE", "NEUTRAL", "POSITIVE"]


def _build_xgb_classifier(hyperparams: Dict[str, Any], num_classes: int = 3) -> xgb.XGBClassifier:
    return xgb.XGBClassifier(
        n_estimators=int(hyperparams.get("n_estimators", 120)),
        max_depth=int(hyperparams.get("max_depth", 3)),
        learning_rate=float(hyperparams.get("learning_rate", 0.05)),
        subsample=float(hyperparams.get("subsample", 0.85)),
        colsample_bytree=float(hyperparams.get("colsample_bytree", 0.85)),
        reg_lambda=float(hyperparams.get("reg_lambda", 2.0)),
        objective="multi:softprob",
        num_class=num_classes,
        eval_metric="mlogloss",
        random_state=42,
        n_jobs=1,
    )


def select_features_on_train(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    top_k: Optional[int] = None,
) -> List[str]:
    cols = list(X_train.columns)
    if top_k is None or top_k >= len(cols):
        return cols
    mi = mutual_info_classif(X_train.to_numpy(), y_train, random_state=42)
    ranked = sorted(zip(cols, mi), key=lambda pair: pair[1], reverse=True)
    return [name for name, _ in ranked[: max(3, top_k)]]


def _align_proba(raw_probs: np.ndarray, present_classes: np.ndarray, total_classes: int = 3) -> np.ndarray:
    if raw_probs.shape[1] == total_classes and np.array_equal(present_classes, np.arange(total_classes)):
        return raw_probs
    aligned = np.zeros((raw_probs.shape[0], total_classes), dtype=float)
    for col_idx, cls_val in enumerate(present_classes):
        aligned[:, int(cls_val)] = raw_probs[:, col_idx]
    row_sums = aligned.sum(axis=1, keepdims=True)
    row_sums[row_sums == 0] = 1.0
    return aligned / row_sums


def train_xgboost_pipeline(
    labeled_df: pd.DataFrame,
    feature_columns: List[str],
    hyperparams: Optional[Dict[str, Any]] = None,
    top_k_features: Optional[int] = None,
) -> Dict[str, Any]:
    """Train XGBoost strictly chronologically (60% train / 20% val / 20% test)."""
    n = len(labeled_df)
    if n < 75:
        raise ValueError(
            f"Insufficient labeled rows ({n}) for chronological XGBoost training; at least 75 post-warmup rows required."
        )

    hp = hyperparams or {}
    train_end = int(n * 0.60)
    val_end = int(n * 0.80)

    train_df = labeled_df.iloc[:train_end].copy()
    val_df = labeled_df.iloc[train_end:val_end].copy()
    test_df = labeled_df.iloc[val_end:].copy()

    y_train_raw = train_df["target_class"].astype(int).to_numpy()
    y_val_raw = val_df["target_class"].astype(int).to_numpy()
    y_test_raw = test_df["target_class"].astype(int).to_numpy()

    selected_cols = select_features_on_train(train_df[feature_columns], y_train_raw, top_k=top_k_features)

    # Encode contiguous classes present in y_train to satisfy XGBoost when a regime lacks a class
    unique_train_classes = np.unique(y_train_raw)
    if len(unique_train_classes) < 2:
        raise ValueError("Training split contains fewer than 2 target classes; cannot fit classifier.")

    class_to_local = {int(c): idx for idx, c in enumerate(unique_train_classes)}
    local_to_class = {idx: int(c) for c, idx in class_to_local.items()}
    y_train_local = np.array([class_to_local[int(c)] for c in y_train_raw], dtype=int)

    model = _build_xgb_classifier(hp, num_classes=len(unique_train_classes))
    model.fit(train_df[selected_cols], y_train_local)

    val_probs_local = model.predict_proba(val_df[selected_cols])
    test_probs_local = model.predict_proba(test_df[selected_cols])

    val_probs = _align_proba(val_probs_local, unique_train_classes, total_classes=3)
    test_probs = _align_proba(test_probs_local, unique_train_classes, total_classes=3)

    # Calibration assessment on validation split ONLY (for Positive class vs rest)
    calibrator: Optional[IsotonicRegression] = None
    calibration_status = "Uncalibrated"
    val_pos_true = (y_val_raw == 2).astype(int)
    if len(val_df) >= 35 and val_pos_true.sum() >= 5 and (len(val_pos_true) - val_pos_true.sum()) >= 5:
        raw_brier = brier_score_loss(val_pos_true, val_probs[:, 2])
        iso = IsotonicRegression(out_of_bounds="clip")
        iso.fit(val_probs[:, 2], val_pos_true)
        cal_val_p = iso.predict(val_probs[:, 2])
        cal_brier = brier_score_loss(val_pos_true, cal_val_p)
        if cal_brier <= raw_brier + 1e-4:
            calibrator = iso
            calibration_status = "Validated (Isotonic on Val Split)"
        else:
            calibration_status = "Uncalibrated (Isotonic did not improve val Brier)"
    else:
        calibration_status = "Uncalibrated (Insufficient validation class balance)"

    # Training distribution stats for OOD detection
    train_means = train_df[selected_cols].mean().to_dict()
    train_stds = train_df[selected_cols].std(ddof=1).replace(0.0, 1e-6).to_dict()

    # Validation residual std for statistically justified probability interval when n_val >= 30
    val_pred_probs_max = val_probs.max(axis=1)
    val_correct = (val_probs.argmax(axis=1) == y_val_raw).astype(float)
    val_residual_std = float(np.std(val_correct - val_pred_probs_max, ddof=1)) if len(val_df) >= 30 else None

    artifact = {
        "model_type": "xgboost",
        "model": model,
        "selected_features": selected_cols,
        "unique_train_classes": unique_train_classes.tolist(),
        "local_to_class": local_to_class,
        "calibrator": calibrator,
        "calibration_status": calibration_status,
        "train_means": {k: float(v) for k, v in train_means.items()},
        "train_stds": {k: float(v) for k, v in train_stds.items()},
        "val_residual_std": val_residual_std,
        "val_sample_count": int(len(val_df)),
        "background_X": train_df[selected_cols].tail(min(80, len(train_df))).to_numpy(dtype=float),
    }

    buf = io.BytesIO()
    joblib.dump(artifact, buf)

    return {
        "artifact": artifact,
        "artifact_bytes": buf.getvalue(),
        "selected_features": selected_cols,
        "calibration_status": calibration_status,
        "train_df": train_df,
        "val_df": val_df,
        "test_df": test_df,
        "val_probs": val_probs,
        "test_probs": test_probs,
        "y_val": y_val_raw,
        "y_test": y_test_raw,
    }


def predict_xgboost_row(artifact: Dict[str, Any], row: pd.Series) -> Dict[str, Any]:
    features = artifact["selected_features"]
    X_row = pd.DataFrame([[float(row[c]) for c in features]], columns=features)
    raw_local = artifact["model"].predict_proba(X_row)
    present = np.array(artifact["unique_train_classes"], dtype=int)
    probs = _align_proba(raw_local, present, total_classes=3)[0]

    pred_cls = int(np.argmax(probs))
    raw_prob = float(probs[pred_cls])

    # Calibrated probability applies specifically to positive class if calibrator validated
    cal_prob: Optional[float] = None
    if artifact.get("calibrator") is not None:
        cal_pos = float(artifact["calibrator"].predict([probs[2]])[0])
        cal_prob = cal_pos if pred_cls == 2 else float(np.clip(raw_prob, 0.0, 1.0))

    # Normalized Shannon entropy in [0, 1] as uncertainty measure
    eps = 1e-12
    entropy = -np.sum(probs * np.log(np.clip(probs, eps, 1.0))) / np.log(3.0)

    # Out-of-distribution z-score check
    z_scores = {}
    for col in features:
        mu = artifact["train_means"][col]
        sd = max(artifact["train_stds"][col], 1e-6)
        z_scores[col] = abs((float(row[col]) - mu) / sd)
    max_z = max(z_scores.values()) if z_scores else 0.0
    mean_z = float(np.mean(list(z_scores.values()))) if z_scores else 0.0
    ood_warning = bool(max_z > 3.2 or mean_z > 1.8)
    ood_features = [k for k, v in sorted(z_scores.items(), key=lambda x: x[1], reverse=True) if v > 2.5][:3]
    ood_details = (
        f"Features outside historical training range (z > 2.5): {', '.join(ood_features)}."
        if ood_warning and ood_features
        else ("Elevated distributional shift relative to training window." if ood_warning else None)
    )

    uncertainty_score = float(np.clip(entropy + (0.15 if ood_warning else 0.0), 0.0, 1.0))

    ci_json = None
    if artifact.get("val_residual_std") is not None and artifact.get("val_sample_count", 0) >= 30:
        margin = 1.96 * float(artifact["val_residual_std"]) / np.sqrt(max(1, artifact["val_sample_count"]))
        # Also include prediction dispersion width based on validation residual
        spread = min(0.25, max(margin, 0.5 * float(artifact["val_residual_std"])))
        ci_json = {
            "lower": round(float(np.clip(raw_prob - spread, 0.0, 1.0)), 4),
            "upper": round(float(np.clip(raw_prob + spread, 0.0, 1.0)), 4),
            "basis": f"Validation empirical residual spread (n_val={artifact['val_sample_count']})",
        }

    return {
        "pred_class": pred_cls,
        "signal_label": CLASS_LABELS[pred_cls],
        "predicted_probability": round(raw_prob, 4),
        "calibrated_probability": round(cal_prob, 4) if cal_prob is not None else None,
        "class_probabilities": {
            "NEGATIVE": round(float(probs[0]), 4),
            "NEUTRAL": round(float(probs[1]), 4),
            "POSITIVE": round(float(probs[2]), 4),
        },
        "uncertainty_score": round(uncertainty_score, 4),
        "confidence_interval": ci_json,
        "ood_warning": ood_warning,
        "ood_details": ood_details,
        "calibration_status": artifact["calibration_status"],
        "X_row": X_row,
    }
