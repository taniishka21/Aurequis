from datetime import datetime
import io
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
import joblib
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.session import get_db
from app.ml.evaluation.walk_forward import (
    compute_classification_metrics,
    run_walk_forward_validation,
)
from app.ml.features.engineering import FEATURE_VERSION, compute_point_in_time_features
from app.ml.models.baseline import predict_rule_based_batch
from app.ml.models.lstm_model import InsufficientDataForLSTMError, train_lstm_pipeline
from app.ml.models.xgb_model import train_xgboost_pipeline
from app.models.entities import (
    Dataset,
    FeatureSet,
    ModelRegistry,
    TrainingExperiment,
    User,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/models", tags=["Machine Learning Models"])


class TrainModelsRequest(BaseModel):
    dataset_id: int
    symbol: Optional[str] = None
    model_types: List[str] = Field(default_factory=lambda: ["rule_based", "xgboost", "lstm"])
    selected_features: Optional[List[str]] = None
    hyperparameters: Dict[str, Any] = Field(default_factory=dict)


class ModelRegistryResponse(BaseModel):
    id: int
    name: str
    model_type: str
    version: str
    symbol: str
    experiment_id: Optional[int]
    dataset_id: int
    feature_list_json: List[str]
    metrics_json: Dict[str, Any]
    calibration_status: str
    is_active: bool
    limitations_text: str
    created_at: datetime

    model_config = {"from_attributes": True}


@router.post("/train")
def train_models(
    payload: TrainModelsRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    symbol = (payload.symbol or dataset.symbol).strip().upper()
    csv_text = dataset.cleaned_csv_text or dataset.raw_csv_text

    try:
        feat_res = compute_point_in_time_features(
            ohlcv_csv_text=csv_text,
            symbol=symbol,
            options_csv_text=dataset.options_csv_text,
            selected_features=payload.selected_features,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    labeled_df = feat_res.df.dropna(subset=["target_class"]).copy().reset_index(drop=True)
    if len(labeled_df) < 40:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Insufficient post-warmup labeled rows ({len(labeled_df)}) for symbol {symbol}. "
                "Provide at least 110 raw trading days so features and chronological splits remain valid."
            ),
        )

    # Store FeatureSet version
    feature_set = FeatureSet(
        dataset_id=dataset.id,
        symbol=symbol,
        version=FEATURE_VERSION,
        feature_list_json=feat_res.feature_columns,
        row_count=len(feat_res.df),
        warmup_rows_dropped=feat_res.warmup_rows_dropped,
        leakage_check_passed=feat_res.leakage_check_passed,
        metadata_json={
            "options_included": feat_res.options_included,
            "total_raw_rows": feat_res.total_raw_rows,
        },
    )
    db.add(feature_set)
    db.commit()
    db.refresh(feature_set)

    n = len(labeled_df)
    train_end = int(n * 0.60)
    val_end = int(n * 0.80)
    train_period = f"{labeled_df['DateStr'].iloc[0]} -> {labeled_df['DateStr'].iloc[max(0, train_end - 1)]}"
    val_period = f"{labeled_df['DateStr'].iloc[train_end]} -> {labeled_df['DateStr'].iloc[max(train_end, val_end - 1)]}"
    test_period = f"{labeled_df['DateStr'].iloc[val_end]} -> {labeled_df['DateStr'].iloc[-1]}"

    results = []
    skipped = []

    for mtype in payload.model_types:
        mtype_clean = mtype.strip().lower()
        existing_count = db.query(ModelRegistry).filter(
            ModelRegistry.symbol == symbol,
            ModelRegistry.model_type == mtype_clean,
        ).count()
        version_tag = f"v1.{existing_count + 1}"

        if mtype_clean == "rule_based":
            test_slice = labeled_df.iloc[val_end:].copy()
            y_test = test_slice["target_class"].astype(int).to_numpy()
            _, test_probs = predict_rule_based_batch(test_slice)
            metrics = compute_classification_metrics(y_test, test_probs)
            wf = run_walk_forward_validation(labeled_df, feat_res.feature_columns, "rule_based")

            buf = io.BytesIO()
            joblib.dump(
                {
                    "model_type": "rule_based",
                    "selected_features": feat_res.feature_columns,
                    "calibration_status": "Rule-Derived Pseudo-Probability (Uncalibrated)",
                },
                buf,
            )
            artifact_bytes = buf.getvalue()
            cal_status = "Rule-Derived Pseudo-Probability (Uncalibrated)"
            selected_feats = feat_res.feature_columns
            limitations = (
                "Static threshold heuristics on technical indicators; does not adapt to regime shifts "
                "or produce statistically calibrated probabilities."
            )

        elif mtype_clean == "xgboost":
            try:
                xgb_out = train_xgboost_pipeline(
                    labeled_df=labeled_df,
                    feature_columns=feat_res.feature_columns,
                    hyperparams=payload.hyperparameters.get("xgboost", payload.hyperparameters),
                )
            except ValueError as exc:
                skipped.append({"model_type": "xgboost", "reason": str(exc)})
                continue

            metrics = compute_classification_metrics(xgb_out["y_test"], xgb_out["test_probs"])
            wf = run_walk_forward_validation(
                labeled_df,
                feat_res.feature_columns,
                "xgboost",
                hyperparams=payload.hyperparameters.get("xgboost", payload.hyperparameters),
            )
            artifact_bytes = xgb_out["artifact_bytes"]
            cal_status = xgb_out["calibration_status"]
            selected_feats = xgb_out["selected_features"]
            limitations = (
                "Tabular tree ensemble assuming stationarity of feature-return relationships across "
                "chronological regimes. Vulnerable to structural breaks and out-of-distribution shocks."
            )

        elif mtype_clean == "lstm":
            try:
                lstm_out = train_lstm_pipeline(
                    labeled_df=labeled_df,
                    feature_columns=feat_res.feature_columns,
                    hyperparams=payload.hyperparameters.get("lstm", payload.hyperparameters),
                )
            except InsufficientDataForLSTMError as exc:
                skipped.append({"model_type": "lstm", "reason": str(exc)})
                continue

            metrics = compute_classification_metrics(lstm_out["y_test"], lstm_out["test_probs"])
            wf = run_walk_forward_validation(labeled_df, feat_res.feature_columns, "lstm")
            artifact_bytes = lstm_out["artifact_bytes"]
            cal_status = lstm_out["calibration_status"]
            selected_feats = lstm_out["selected_features"]
            limitations = (
                "Requires sustained sequential sample depth (>=120 post-warmup rows). Neural softmax outputs "
                "are uncalibrated and explainability relies on input-gradient attribution fallback."
            )
        else:
            skipped.append({"model_type": mtype, "reason": f"Unsupported model type '{mtype}'."})
            continue

        metrics_full = {
            **metrics,
            "train_period": train_period,
            "val_period": val_period,
            "test_period": test_period,
            "walk_forward": wf,
        }

        exp = TrainingExperiment(
            dataset_id=dataset.id,
            feature_set_id=feature_set.id,
            symbol=symbol,
            model_type=mtype_clean,
            train_period=train_period,
            val_period=val_period,
            test_period=test_period,
            hyperparameters_json=payload.hyperparameters,
            metrics_json=metrics_full,
            walk_forward_json=wf,
            status="COMPLETED",
            notes=f"Chronological split (60/20/20) on {n} post-warmup labeled observations.",
            created_by=current_user.id,
        )
        db.add(exp)
        db.commit()
        db.refresh(exp)

        # Deactivate prior models for same symbol+type so latest becomes active default
        db.query(ModelRegistry).filter(
            ModelRegistry.dataset_id == dataset.id,
            ModelRegistry.symbol == symbol,
            ModelRegistry.model_type == mtype_clean,
        ).update({"is_active": False})

        reg = ModelRegistry(
            name=f"{symbol} {mtype_clean.upper()} ({version_tag})",
            model_type=mtype_clean,
            version=version_tag,
            symbol=symbol,
            experiment_id=exp.id,
            dataset_id=dataset.id,
            feature_list_json=selected_feats,
            metrics_json=metrics_full,
            calibration_status=cal_status,
            is_active=True,
            artifact_blob=artifact_bytes,
            limitations_text=limitations,
        )
        db.add(reg)
        db.commit()
        db.refresh(reg)

        results.append(ModelRegistryResponse.model_validate(reg).model_dump())

    record_audit_log(
        db,
        action="MODELS_TRAINED",
        resource_type="model_registry",
        resource_id=str(dataset.id),
        user_id=current_user.id,
        details={
            "symbol": symbol,
            "trained_models": [r["model_type"] for r in results],
            "skipped": skipped,
        },
        ip_address=request.client.host if request.client else None,
    )

    return {
        "dataset_id": dataset.id,
        "symbol": symbol,
        "feature_set_id": feature_set.id,
        "feature_version": FEATURE_VERSION,
        "options_included": feat_res.options_included,
        "trained_models": results,
        "skipped_models": skipped,
    }


@router.get("", response_model=List[ModelRegistryResponse])
def list_models(
    dataset_id: Optional[int] = Query(default=None),
    symbol: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(ModelRegistry)
    if dataset_id is not None:
        q = q.filter(ModelRegistry.dataset_id == dataset_id)
    if symbol:
        q = q.filter(ModelRegistry.symbol == symbol.strip().upper())
    rows = q.order_by(ModelRegistry.created_at.desc(), ModelRegistry.id.desc()).offset(skip).limit(limit).all()
    return [ModelRegistryResponse.model_validate(r) for r in rows]


@router.get("/compare")
def compare_models(
    dataset_id: Optional[int] = Query(default=None),
    symbol: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(ModelRegistry)
    if dataset_id is not None:
        q = q.filter(ModelRegistry.dataset_id == dataset_id)
    if symbol:
        q = q.filter(ModelRegistry.symbol == symbol.strip().upper())
    models = q.order_by(ModelRegistry.created_at.desc(), ModelRegistry.id.desc()).limit(25).all()

    return {
        "count": len(models),
        "comparison": [
            {
                "id": m.id,
                "name": m.name,
                "model_type": m.model_type,
                "version": m.version,
                "symbol": m.symbol,
                "dataset_id": m.dataset_id,
                "calibration_status": m.calibration_status,
                "is_active": m.is_active,
                "feature_count": len(m.feature_list_json),
                "metrics": m.metrics_json,
                "limitations": m.limitations_text,
                "created_at": m.created_at.isoformat(),
            }
            for m in models
        ],
    }


@router.get("/{model_id}", response_model=ModelRegistryResponse)
def get_model_detail(
    model_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    model = db.query(ModelRegistry).filter(ModelRegistry.id == model_id).first()
    if not model:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found.")
    return ModelRegistryResponse.model_validate(model)


@router.post("/{model_id}/activate", response_model=ModelRegistryResponse)
def activate_model(
    model_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    model = db.query(ModelRegistry).filter(ModelRegistry.id == model_id).first()
    if not model:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found.")

    db.query(ModelRegistry).filter(
        ModelRegistry.dataset_id == model.dataset_id,
        ModelRegistry.symbol == model.symbol,
    ).update({"is_active": False})
    model.is_active = True
    db.commit()
    db.refresh(model)
    return ModelRegistryResponse.model_validate(model)
