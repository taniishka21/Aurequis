import pytest

from app.ml.evaluation.walk_forward import (
    compute_classification_metrics,
    run_walk_forward_validation,
)
from app.ml.explainability.shap_engine import (
    explain_lstm_prediction,
    explain_rule_based_prediction,
    explain_xgboost_prediction,
)
from app.ml.features.engineering import compute_point_in_time_features
from app.ml.models.baseline import evaluate_rule_row, predict_rule_based_batch
from app.ml.models.lstm_model import (
    InsufficientDataForLSTMError,
    predict_lstm_window,
    train_lstm_pipeline,
)
from app.ml.models.xgb_model import predict_xgboost_row, train_xgboost_pipeline
from app.ml.preprocessing.sample_generator import generate_sample_datasets


def test_ml_models_walk_forward_and_shap():
    ohlcv_csv, options_csv, _ = generate_sample_datasets(seed=42)
    feat_res = compute_point_in_time_features(ohlcv_csv, symbol="TECH_ALPHA", options_csv_text=options_csv)
    labeled_df = feat_res.df.dropna(subset=["target_class"]).copy().reset_index(drop=True)

    # 1. Rule-Based Baseline
    preds, probs = predict_rule_based_batch(labeled_df.tail(60))
    assert len(preds) == 60
    cls_idx, p_vec, contrib = evaluate_rule_row(feat_res.df.iloc[-1])
    rule_exp = explain_rule_based_prediction(contrib, ["NEGATIVE", "NEUTRAL", "POSITIVE"][cls_idx])
    assert "Rule Decomposition Fallback" in rule_exp["method"]
    assert len(rule_exp["feature_contributions"]) > 0

    # 2. XGBoost + Walk-Forward + SHAP TreeExplainer
    xgb_res = train_xgboost_pipeline(labeled_df, feat_res.feature_columns)
    metrics = compute_classification_metrics(xgb_res["y_test"], xgb_res["test_probs"])
    assert 0.0 <= metrics["accuracy"] <= 1.0
    assert 0.0 <= metrics["brier_score"] <= 2.0
    assert len(metrics["confusion_matrix"]) == 3

    wf = run_walk_forward_validation(labeled_df, feat_res.feature_columns, model_type="xgboost")
    assert wf["n_folds"] == 3

    pred_out = predict_xgboost_row(xgb_res["artifact"], feat_res.df.iloc[-1])
    assert pred_out["signal_label"] in {"NEGATIVE", "NEUTRAL", "POSITIVE"}
    shap_out = explain_xgboost_prediction(
        xgb_res["artifact"],
        pred_out["X_row"],
        pred_out["pred_class"],
        pred_out["signal_label"],
    )
    assert shap_out["method"] == "SHAP TreeExplainer"
    assert len(shap_out["global_importance"]) == len(xgb_res["selected_features"])
    assert len(shap_out["feature_contributions"]) == len(xgb_res["selected_features"])

    # 3. LSTM small dataset rejection & full dataset training
    with pytest.raises(InsufficientDataForLSTMError):
        train_lstm_pipeline(labeled_df.iloc[:60], feat_res.feature_columns)

    lstm_res = train_lstm_pipeline(labeled_df, feat_res.feature_columns, hyperparams={"epochs": 4})
    lstm_pred = predict_lstm_window(lstm_res["artifact"], feat_res.df)
    assert lstm_pred["signal_label"] in {"NEGATIVE", "NEUTRAL", "POSITIVE"}
    lstm_exp = explain_lstm_prediction(
        feat_res.feature_columns,
        feat_res.df.iloc[-1],
        lstm_pred["gradient_attribution"],
        lstm_pred["signal_label"],
    )
    assert "Fallback" in lstm_exp["method"]
