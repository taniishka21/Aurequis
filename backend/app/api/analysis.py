import io
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
import joblib
import numpy as np
import pandas as pd
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.session import get_db
from app.ml.explainability.shap_engine import (
    explain_lstm_prediction,
    explain_rule_based_prediction,
    explain_xgboost_prediction,
)
from app.ml.features.engineering import compute_point_in_time_features
from app.ml.models.baseline import CLASS_LABELS, evaluate_rule_row
from app.ml.models.lstm_model import InsufficientDataForLSTMError, predict_lstm_window
from app.ml.models.xgb_model import predict_xgboost_row
from app.models.entities import (
    Dataset,
    ModelRegistry,
    Prediction,
    RiskAssessment,
    ShapExplanation,
    User,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/analysis", tags=["Analysis & Explainability"])


class RunAnalysisRequest(BaseModel):
    dataset_id: int
    symbol: Optional[str] = None
    model_id: Optional[int] = None
    as_of_date: Optional[str] = None


def _serialize_prediction(pred: Prediction, exp: Optional[ShapExplanation] = None) -> Dict[str, Any]:
    return {
        "id": pred.id,
        "dataset_id": pred.dataset_id,
        "model_id": pred.model_id,
        "symbol": pred.symbol,
        "prediction_date": pred.prediction_date,
        "signal_label": pred.signal_label,
        "predicted_probability": pred.predicted_probability,
        "calibrated_probability": pred.calibrated_probability,
        "class_probabilities": pred.class_probabilities_json,
        "uncertainty_score": pred.uncertainty_score,
        "confidence_interval": pred.confidence_interval_json,
        "ood_warning": pred.ood_warning,
        "ood_details": pred.ood_details,
        "calibration_status": pred.calibration_status,
        "data_coverage_pct": pred.data_coverage_pct,
        "research_notes": pred.research_notes,
        "created_at": pred.created_at.isoformat(),
        "explanation": (
            {
                "id": exp.id,
                "method": exp.method,
                "base_value": exp.base_value,
                "feature_contributions": exp.feature_contributions_json,
                "global_importance": exp.global_importance_json,
                "plain_language_summary": exp.plain_language_summary,
                "supporting_factors": exp.supporting_factors_json,
                "opposing_factors": exp.opposing_factors_json,
            }
            if exp
            else None
        ),
    }


@router.get("/overview")
def get_dashboard_overview(
    dataset_id: Optional[int] = Query(default=None),
    symbol: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset_count = db.query(Dataset).count()
    model_count = db.query(ModelRegistry).count()

    model_q = db.query(ModelRegistry).filter(ModelRegistry.is_active.is_(True))
    pred_q = db.query(Prediction)
    risk_q = db.query(RiskAssessment)

    if dataset_id is not None:
        model_q = model_q.filter(ModelRegistry.dataset_id == dataset_id)
        pred_q = pred_q.filter(Prediction.dataset_id == dataset_id)
        risk_q = risk_q.filter(RiskAssessment.dataset_id == dataset_id)
    if symbol:
        sym_u = symbol.strip().upper()
        model_q = model_q.filter(ModelRegistry.symbol == sym_u)
        pred_q = pred_q.filter(Prediction.symbol == sym_u)
        risk_q = risk_q.filter(RiskAssessment.symbol == sym_u)

    active_model = model_q.order_by(ModelRegistry.created_at.desc(), ModelRegistry.id.desc()).first()
    latest_pred = pred_q.order_by(Prediction.created_at.desc(), Prediction.id.desc()).first()
    latest_risk = risk_q.order_by(RiskAssessment.created_at.desc(), RiskAssessment.id.desc()).first()
    recent_preds = pred_q.order_by(Prediction.created_at.desc(), Prediction.id.desc()).limit(8).all()

    return {
        "dataset_count": dataset_count,
        "model_count": model_count,
        "active_model": (
            {
                "id": active_model.id,
                "name": active_model.name,
                "model_type": active_model.model_type,
                "version": active_model.version,
                "calibration_status": active_model.calibration_status,
            }
            if active_model
            else None
        ),
        "latest_prediction": (
            {
                "id": latest_pred.id,
                "symbol": latest_pred.symbol,
                "prediction_date": latest_pred.prediction_date,
                "signal_label": latest_pred.signal_label,
                "predicted_probability": latest_pred.predicted_probability,
                "calibrated_probability": latest_pred.calibrated_probability,
                "uncertainty_score": latest_pred.uncertainty_score,
                "calibration_status": latest_pred.calibration_status,
                "data_coverage_pct": latest_pred.data_coverage_pct,
                "ood_warning": latest_pred.ood_warning,
            }
            if latest_pred
            else None
        ),
        "latest_risk": (
            {
                "risk_score": latest_risk.risk_score,
                "risk_category": latest_risk.risk_category,
                "annualized_volatility": latest_risk.annualized_volatility,
                "max_drawdown": latest_risk.max_drawdown,
                "data_coverage_pct": latest_risk.data_coverage_pct,
            }
            if latest_risk
            else None
        ),
        "recent_analyses": [
            {
                "id": p.id,
                "symbol": p.symbol,
                "prediction_date": p.prediction_date,
                "signal_label": p.signal_label,
                "predicted_probability": p.predicted_probability,
                "uncertainty_score": p.uncertainty_score,
                "created_at": p.created_at.isoformat(),
            }
            for p in recent_preds
        ],
    }


@router.post("/run", status_code=status.HTTP_201_CREATED)
def run_analysis(
    payload: RunAnalysisRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    symbol = (payload.symbol or dataset.symbol).strip().upper()
    csv_text = dataset.cleaned_csv_text or dataset.raw_csv_text

    # Select requested model or latest active model for symbol (prefer XGBoost if multiple active)
    model_rec: Optional[ModelRegistry] = None
    if payload.model_id is not None:
        model_rec = db.query(ModelRegistry).filter(ModelRegistry.id == payload.model_id).first()
        if not model_rec:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected model not found.")
    else:
        candidates = (
            db.query(ModelRegistry)
            .filter(ModelRegistry.dataset_id == dataset.id, ModelRegistry.symbol == symbol, ModelRegistry.is_active.is_(True))
            .order_by(ModelRegistry.id.desc())
            .all()
        )
        for pref in ("xgboost", "rule_based", "lstm"):
            match = next((c for c in candidates if c.model_type == pref), None)
            if match:
                model_rec = match
                break

    if model_rec is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No trained model registered for {symbol}. Train models first via Model Comparison.",
        )

    try:
        feat_res = compute_point_in_time_features(
            ohlcv_csv_text=csv_text,
            symbol=symbol,
            options_csv_text=dataset.options_csv_text,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    df = feat_res.df
    if payload.as_of_date:
        df = df[df["DateStr"] <= payload.as_of_date].copy()

    expected_bdays = max(1, len(pd.bdate_range(df["Date"].min(), df["Date"].max()))) if not df.empty else 1
    data_coverage_pct = round(min(100.0, (len(df) / expected_bdays) * 100.0), 2) if not df.empty else 0.0

    # Insufficient evidence check
    if len(df) < 10:
        pred = Prediction(
            dataset_id=dataset.id,
            model_id=model_rec.id,
            symbol=symbol,
            prediction_date=df["DateStr"].iloc[-1] if not df.empty else (dataset.end_date or "N/A"),
            signal_label="INSUFFICIENT_DATA",
            predicted_probability=None,
            calibrated_probability=None,
            class_probabilities_json={},
            uncertainty_score=1.0,
            confidence_interval_json=None,
            ood_warning=True,
            ood_details="Insufficient post-warmup feature rows (<10) to produce a reliable research signal.",
            calibration_status="Insufficient Data",
            data_coverage_pct=data_coverage_pct,
            research_notes="Signal withheld due to insufficient post-warmup observations.",
            created_by=current_user.id,
        )
        db.add(pred)
        db.commit()
        db.refresh(pred)
        return _serialize_prediction(pred, None)

    artifact = joblib.load(io.BytesIO(model_rec.artifact_blob)) if model_rec.artifact_blob else {"model_type": model_rec.model_type}
    mtype = artifact.get("model_type", model_rec.model_type)
    target_row = df.iloc[-1]
    pred_date = str(target_row["DateStr"])

    if mtype == "xgboost":
        pred_out = predict_xgboost_row(artifact, target_row)
        exp_out = explain_xgboost_prediction(
            artifact,
            pred_out["X_row"],
            pred_out["pred_class"],
            pred_out["signal_label"],
        )
    elif mtype == "lstm":
        try:
            pred_out = predict_lstm_window(artifact, df)
        except InsufficientDataForLSTMError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
        exp_out = explain_lstm_prediction(
            artifact["selected_features"],
            target_row,
            pred_out["gradient_attribution"],
            pred_out["signal_label"],
        )
    else:
        cls_idx, probs_vec, rule_contrib = evaluate_rule_row(target_row)
        eps = 1e-12
        entropy = float(-np.sum(probs_vec * np.log(np.clip(probs_vec, eps, 1.0))) / np.log(3.0))
        sig_label = CLASS_LABELS[cls_idx]
        pred_out = {
            "signal_label": sig_label,
            "predicted_probability": round(float(probs_vec[cls_idx]), 4),
            "calibrated_probability": None,
            "class_probabilities": {
                "NEGATIVE": round(float(probs_vec[0]), 4),
                "NEUTRAL": round(float(probs_vec[1]), 4),
                "POSITIVE": round(float(probs_vec[2]), 4),
            },
            "uncertainty_score": round(entropy, 4),
            "confidence_interval": None,
            "ood_warning": False,
            "ood_details": None,
            "calibration_status": "Rule-Derived Pseudo-Probability (Uncalibrated)",
        }
        exp_out = explain_rule_based_prediction(rule_contrib, sig_label)

    research_notes = (
        f"Research hypothesis generated by {model_rec.name} ({model_rec.version}) on {pred_date}. "
        f"Model limitations: {model_rec.limitations_text}"
    )

    pred = Prediction(
        dataset_id=dataset.id,
        model_id=model_rec.id,
        symbol=symbol,
        prediction_date=pred_date,
        signal_label=pred_out["signal_label"],
        predicted_probability=pred_out["predicted_probability"],
        calibrated_probability=pred_out["calibrated_probability"],
        class_probabilities_json=pred_out["class_probabilities"],
        uncertainty_score=pred_out["uncertainty_score"],
        confidence_interval_json=pred_out["confidence_interval"],
        ood_warning=pred_out["ood_warning"],
        ood_details=pred_out["ood_details"],
        calibration_status=pred_out["calibration_status"],
        data_coverage_pct=data_coverage_pct,
        research_notes=research_notes,
        created_by=current_user.id,
    )
    db.add(pred)
    db.commit()
    db.refresh(pred)

    exp = ShapExplanation(
        prediction_id=pred.id,
        method=exp_out["method"],
        base_value=exp_out["base_value"],
        feature_contributions_json=exp_out["feature_contributions"],
        global_importance_json=exp_out["global_importance"],
        plain_language_summary=exp_out["plain_language_summary"],
        supporting_factors_json=exp_out["supporting_factors"],
        opposing_factors_json=exp_out["opposing_factors"],
    )
    db.add(exp)
    db.commit()
    db.refresh(exp)

    record_audit_log(
        db,
        action="ANALYSIS_EXECUTED",
        resource_type="prediction",
        resource_id=str(pred.id),
        user_id=current_user.id,
        details={
            "symbol": symbol,
            "model_id": model_rec.id,
            "model_type": mtype,
            "signal": pred.signal_label,
            "as_of_date": pred_date,
        },
        ip_address=request.client.host if request.client else None,
    )

    return _serialize_prediction(pred, exp)


@router.get("/{prediction_id}")
def get_analysis(
    prediction_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pred = db.query(Prediction).filter(Prediction.id == prediction_id).first()
    if not pred:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis record not found.")
    exp = db.query(ShapExplanation).filter(ShapExplanation.prediction_id == pred.id).first()
    return _serialize_prediction(pred, exp)


@router.get("/{prediction_id}/explanation")
def get_analysis_explanation(
    prediction_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pred = db.query(Prediction).filter(Prediction.id == prediction_id).first()
    if not pred:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis record not found.")
    exp = db.query(ShapExplanation).filter(ShapExplanation.prediction_id == pred.id).first()
    if not exp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No explanation available (e.g. insufficient data prediction).",
        )
    return {
        "prediction_id": pred.id,
        "symbol": pred.symbol,
        "prediction_date": pred.prediction_date,
        "signal_label": pred.signal_label,
        "method": exp.method,
        "base_value": exp.base_value,
        "feature_contributions": exp.feature_contributions_json,
        "global_importance": exp.global_importance_json,
        "plain_language_summary": exp.plain_language_summary,
        "supporting_factors": exp.supporting_factors_json,
        "opposing_factors": exp.opposing_factors_json,
    }
