"""Optional PyTorch LSTM sequential model with strict minimum-data guards."""
import io
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
import torch
import torch.nn as nn

CLASS_LABELS = ["NEGATIVE", "NEUTRAL", "POSITIVE"]
MIN_LSTM_ROWS = 120
DEFAULT_SEQ_LEN = 15


class InsufficientDataForLSTMError(ValueError):
    """Raised when dataset is too small or unsuitable for reliable LSTM sequence training."""


class LSTMSequenceClassifier(nn.Module):
    def __init__(self, input_size: int, hidden_size: int = 32, num_classes: int = 3) -> None:
        super().__init__()
        self.lstm = nn.LSTM(input_size=input_size, hidden_size=hidden_size, num_layers=1, batch_first=True)
        self.dropout = nn.Dropout(p=0.2)
        self.fc = nn.Linear(hidden_size, num_classes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out, _ = self.lstm(x)
        last_hidden = self.dropout(out[:, -1, :])
        return self.fc(last_hidden)


def _create_sequences(
    X_scaled: np.ndarray,
    y: np.ndarray,
    seq_len: int,
) -> Tuple[np.ndarray, np.ndarray]:
    xs, ys = [], []
    for idx in range(seq_len - 1, len(X_scaled)):
        xs.append(X_scaled[idx - seq_len + 1 : idx + 1])
        ys.append(y[idx])
    return np.array(xs, dtype=np.float32), np.array(ys, dtype=np.int64)


def train_lstm_pipeline(
    labeled_df: pd.DataFrame,
    feature_columns: List[str],
    hyperparams: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    n = len(labeled_df)
    if n < MIN_LSTM_ROWS:
        raise InsufficientDataForLSTMError(
            f"LSTM training refused: {n} labeled rows available, but at least {MIN_LSTM_ROWS} "
            "post-warmup observations are required to form chronological train/val/test sequences reliably."
        )

    torch.manual_seed(42)
    np.random.seed(42)

    hp = hyperparams or {}
    seq_len = int(hp.get("seq_len", DEFAULT_SEQ_LEN))
    hidden_size = int(hp.get("hidden_size", 32))
    epochs = int(hp.get("epochs", 25))
    lr = float(hp.get("learning_rate", 0.002))

    train_end = int(n * 0.60)
    val_end = int(n * 0.80)

    train_df = labeled_df.iloc[:train_end].copy()
    val_df = labeled_df.iloc[train_end:val_end].copy()
    test_df = labeled_df.iloc[val_end:].copy()

    if len(val_df) < seq_len + 5 or len(test_df) < seq_len + 5:
        raise InsufficientDataForLSTMError(
            f"Validation/Test splits are too short for seq_len={seq_len}. Provide at least {MIN_LSTM_ROWS} rows."
        )

    X_train_raw = train_df[feature_columns].to_numpy(dtype=np.float32)
    mean = X_train_raw.mean(axis=0)
    std = np.where(X_train_raw.std(axis=0) < 1e-6, 1.0, X_train_raw.std(axis=0))

    X_all_scaled = ((labeled_df[feature_columns].to_numpy(dtype=np.float32) - mean) / std).astype(np.float32)
    y_all = labeled_df["target_class"].astype(int).to_numpy()

    X_train_seq, y_train_seq = _create_sequences(X_all_scaled[:train_end], y_all[:train_end], seq_len)
    X_val_seq, y_val_seq = _create_sequences(X_all_scaled[train_end - seq_len + 1 : val_end], y_all[train_end - seq_len + 1 : val_end], seq_len)
    X_test_seq, y_test_seq = _create_sequences(X_all_scaled[val_end - seq_len + 1 :], y_all[val_end - seq_len + 1 :], seq_len)

    model = LSTMSequenceClassifier(input_size=len(feature_columns), hidden_size=hidden_size, num_classes=3)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-4)
    criterion = nn.CrossEntropyLoss()

    X_tr_t = torch.from_numpy(X_train_seq)
    y_tr_t = torch.from_numpy(y_train_seq)
    X_va_t = torch.from_numpy(X_val_seq)
    y_va_t = torch.from_numpy(y_val_seq)
    X_te_t = torch.from_numpy(X_test_seq)

    best_val_loss = float("inf")
    best_state = {k: v.clone() for k, v in model.state_dict().items()}

    for _ in range(epochs):
        model.train()
        optimizer.zero_grad()
        logits = model(X_tr_t)
        loss = criterion(logits, y_tr_t)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

        model.eval()
        with torch.no_grad():
            val_logits = model(X_va_t)
            val_loss = float(criterion(val_logits, y_va_t).item())
            if val_loss < best_val_loss:
                best_val_loss = val_loss
                best_state = {k: v.clone() for k, v in model.state_dict().items()}

    model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        val_probs = torch.softmax(model(X_va_t), dim=1).numpy()
        test_probs = torch.softmax(model(X_te_t), dim=1).numpy()

    artifact = {
        "model_type": "lstm",
        "state_dict": {k: v.cpu() for k, v in model.state_dict().items()},
        "input_size": len(feature_columns),
        "hidden_size": hidden_size,
        "seq_len": seq_len,
        "selected_features": list(feature_columns),
        "mean": mean.tolist(),
        "std": std.tolist(),
        "calibration_status": "Uncalibrated (Raw PyTorch Softmax)",
    }

    buf = io.BytesIO()
    joblib.dump(artifact, buf)

    return {
        "artifact": artifact,
        "artifact_bytes": buf.getvalue(),
        "selected_features": list(feature_columns),
        "calibration_status": artifact["calibration_status"],
        "train_df": train_df,
        "val_df": val_df,
        "test_df": test_df,
        "val_probs": val_probs,
        "test_probs": test_probs,
        "y_val": y_val_seq,
        "y_test": y_test_seq,
    }


def predict_lstm_window(artifact: Dict[str, Any], recent_df: pd.DataFrame) -> Dict[str, Any]:
    seq_len = int(artifact["seq_len"])
    features = artifact["selected_features"]
    if len(recent_df) < seq_len:
        raise InsufficientDataForLSTMError(
            f"Need at least {seq_len} consecutive feature rows for LSTM inference; got {len(recent_df)}."
        )

    window = recent_df[features].tail(seq_len).to_numpy(dtype=np.float32)
    mean = np.array(artifact["mean"], dtype=np.float32)
    std = np.array(artifact["std"], dtype=np.float32)
    x_scaled = ((window - mean) / std).astype(np.float32)

    model = LSTMSequenceClassifier(
        input_size=int(artifact["input_size"]),
        hidden_size=int(artifact["hidden_size"]),
        num_classes=3,
    )
    model.load_state_dict(artifact["state_dict"])
    model.eval()

    x_tensor = torch.from_numpy(x_scaled[None, :, :]).requires_grad_(True)
    logits = model(x_tensor)
    probs_tensor = torch.softmax(logits, dim=1)
    probs = probs_tensor.detach().numpy()[0]
    pred_cls = int(np.argmax(probs))

    # Gradient * input attribution for fallback explainability
    model.zero_grad()
    logits[0, pred_cls].backward()
    grads = x_tensor.grad.detach().numpy()[0]
    attr_per_feature = np.mean(grads * x_scaled, axis=0)

    eps = 1e-12
    entropy = float(-np.sum(probs * np.log(np.clip(probs, eps, 1.0))) / np.log(3.0))
    max_z = float(np.max(np.abs(x_scaled[-1])))
    ood_warning = bool(max_z > 3.2)

    return {
        "pred_class": pred_cls,
        "signal_label": CLASS_LABELS[pred_cls],
        "predicted_probability": round(float(probs[pred_cls]), 4),
        "calibrated_probability": None,
        "class_probabilities": {
            "NEGATIVE": round(float(probs[0]), 4),
            "NEUTRAL": round(float(probs[1]), 4),
            "POSITIVE": round(float(probs[2]), 4),
        },
        "uncertainty_score": round(float(np.clip(entropy + (0.15 if ood_warning else 0.0), 0.0, 1.0)), 4),
        "confidence_interval": None,
        "ood_warning": ood_warning,
        "ood_details": "Latest feature vector exceeds 3.2 sigma relative to training sequence." if ood_warning else None,
        "calibration_status": artifact["calibration_status"],
        "gradient_attribution": attr_per_feature.tolist(),
    }
