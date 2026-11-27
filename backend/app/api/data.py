import io
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import Response
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import get_current_user
from app.database.session import get_db
from app.ml.features.engineering import (
    CORE_EQUITY_FEATURES,
    FEATURE_CATALOG,
    FEATURE_VERSION,
    OPTIONS_FEATURES,
    compute_point_in_time_features,
)
from app.ml.preprocessing.sample_generator import generate_sample_datasets
from app.ml.preprocessing.validator import validate_ohlcv_csv
from app.models.entities import DataValidationReport, Dataset, FeatureSet, User
from app.schemas.data import (
    DatasetDetailResponse,
    DatasetResponse,
    DatasetUploadResponse,
    ValidationReportResponse,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/data", tags=["Market Data"])


def _read_csv_upload(upload: UploadFile, max_bytes: int, label: str) -> str:
    filename = (upload.filename or "").lower()
    if not filename.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{label} must be a .csv file.",
        )
    raw_bytes = upload.file.read(max_bytes + 1)
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"{label} exceeds maximum upload size limit.",
        )
    try:
        return raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            return raw_bytes.decode("latin-1")
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{label} could not be decoded as UTF-8 or Latin-1 text.",
            ) from exc


@router.post("/validate", response_model=ValidationReportResponse)
def preview_validate_dataset(
    file: UploadFile = File(...),
    options_file: Optional[UploadFile] = File(default=None),
    source: str = Form(default="User CSV Upload"),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    raw_csv = _read_csv_upload(file, settings.max_upload_bytes, "OHLCV file")
    opt_csv = (
        _read_csv_upload(options_file, settings.max_upload_bytes, "Options file")
        if options_file is not None
        else None
    )
    outcome = validate_ohlcv_csv(raw_csv, options_csv_text=opt_csv, source_name=source)
    return ValidationReportResponse(
        status=outcome.status,
        schema_valid=outcome.schema_valid,
        total_rows=outcome.total_rows,
        valid_rows=outcome.valid_rows,
        missing_count=outcome.missing_count,
        duplicate_count=outcome.duplicate_count,
        invalid_date_count=outcome.invalid_date_count,
        negative_price_count=outcome.negative_price_count,
        ohlc_mismatch_count=outcome.ohlc_mismatch_count,
        missing_trading_days_count=outcome.missing_trading_days_count,
        symbols=outcome.symbols,
        start_date=outcome.start_date,
        end_date=outcome.end_date,
        report_json=outcome.report_json,
    )


@router.post("/upload", response_model=DatasetUploadResponse, status_code=status.HTTP_201_CREATED)
def upload_dataset(
    request: Request,
    file: UploadFile = File(...),
    options_file: Optional[UploadFile] = File(default=None),
    name: Optional[str] = Form(default=None),
    source: str = Form(default="User CSV Upload"),
    version: str = Form(default="v1.0"),
    allow_warnings: bool = Form(default=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    raw_csv = _read_csv_upload(file, settings.max_upload_bytes, "OHLCV file")
    opt_csv = (
        _read_csv_upload(options_file, settings.max_upload_bytes, "Options file")
        if options_file is not None
        else None
    )

    outcome = validate_ohlcv_csv(raw_csv, options_csv_text=opt_csv, source_name=source)
    if not outcome.schema_valid or outcome.valid_rows == 0:
        record_audit_log(
            db,
            action="DATASET_UPLOAD_REJECTED",
            resource_type="dataset",
            user_id=current_user.id,
            status="FAILURE",
            details={
                "filename": file.filename,
                "errors": outcome.report_json.get("errors", []),
            },
            ip_address=request.client.host if request.client else None,
        )
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="; ".join(outcome.report_json.get("errors", ["CSV validation failed."])),
        )

    if outcome.status == "PASSED_WITH_WARNINGS" and not allow_warnings:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Dataset contains validation warnings and strict mode is enabled.",
        )

    asset_type = "combined" if outcome.cleaned_options_csv_text else "equity"
    dataset = Dataset(
        name=(name or file.filename or "Uploaded Market Dataset").strip()[:200],
        symbol=outcome.symbols[0],
        symbols_json=outcome.symbols,
        asset_type=asset_type,
        source=source.strip()[:200],
        is_sample=False,
        version=version.strip()[:64],
        row_count=outcome.valid_rows,
        start_date=outcome.start_date,
        end_date=outcome.end_date,
        sha256_hash=outcome.sha256_hash,
        schema_valid=outcome.schema_valid,
        raw_csv_text=raw_csv,
        cleaned_csv_text=outcome.cleaned_csv_text,
        options_csv_text=outcome.cleaned_options_csv_text,
        uploaded_by=current_user.id,
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    report = DataValidationReport(
        dataset_id=dataset.id,
        status=outcome.status,
        total_rows=outcome.total_rows,
        valid_rows=outcome.valid_rows,
        missing_count=outcome.missing_count,
        duplicate_count=outcome.duplicate_count,
        invalid_date_count=outcome.invalid_date_count,
        negative_price_count=outcome.negative_price_count,
        ohlc_mismatch_count=outcome.ohlc_mismatch_count,
        missing_trading_days_count=outcome.missing_trading_days_count,
        report_json=outcome.report_json,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    record_audit_log(
        db,
        action="DATASET_UPLOADED",
        resource_type="dataset",
        resource_id=str(dataset.id),
        user_id=current_user.id,
        details={
            "name": dataset.name,
            "symbols": dataset.symbols_json,
            "valid_rows": dataset.row_count,
            "validation_status": report.status,
        },
        ip_address=request.client.host if request.client else None,
    )

    return DatasetUploadResponse(
        dataset=DatasetResponse.model_validate(dataset),
        validation=ValidationReportResponse.model_validate(report),
    )


@router.post("/load-sample", response_model=DatasetUploadResponse, status_code=status.HTTP_201_CREATED)
def load_sample_dataset(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    existing = (
        db.query(Dataset)
        .filter(Dataset.is_sample.is_(True), Dataset.name == "AUREQIS Sample Equity + Options (TECH_ALPHA & FIN_BETA)")
        .order_by(Dataset.id.desc())
        .first()
    )
    if existing:
        report = (
            db.query(DataValidationReport)
            .filter(DataValidationReport.dataset_id == existing.id)
            .order_by(DataValidationReport.id.desc())
            .first()
        )
        return DatasetUploadResponse(
            dataset=DatasetResponse.model_validate(existing),
            validation=ValidationReportResponse.model_validate(report),
        )

    ohlcv_csv, options_csv, _ = generate_sample_datasets(seed=42)
    source_label = "AUREQIS Synthetic Illustrative Dataset (Not Live Market Data)"
    outcome = validate_ohlcv_csv(ohlcv_csv, options_csv_text=options_csv, source_name=source_label)

    dataset = Dataset(
        name="AUREQIS Sample Equity + Options (TECH_ALPHA & FIN_BETA)",
        symbol=outcome.symbols[0],
        symbols_json=outcome.symbols,
        asset_type="combined",
        source=source_label,
        is_sample=True,
        version="v1.0-sample",
        row_count=outcome.valid_rows,
        start_date=outcome.start_date,
        end_date=outcome.end_date,
        sha256_hash=outcome.sha256_hash,
        schema_valid=outcome.schema_valid,
        raw_csv_text=ohlcv_csv,
        cleaned_csv_text=outcome.cleaned_csv_text,
        options_csv_text=outcome.cleaned_options_csv_text,
        uploaded_by=current_user.id,
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    report = DataValidationReport(
        dataset_id=dataset.id,
        status=outcome.status,
        total_rows=outcome.total_rows,
        valid_rows=outcome.valid_rows,
        missing_count=outcome.missing_count,
        duplicate_count=outcome.duplicate_count,
        invalid_date_count=outcome.invalid_date_count,
        negative_price_count=outcome.negative_price_count,
        ohlc_mismatch_count=outcome.ohlc_mismatch_count,
        missing_trading_days_count=outcome.missing_trading_days_count,
        report_json=outcome.report_json,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    record_audit_log(
        db,
        action="SAMPLE_DATASET_LOADED",
        resource_type="dataset",
        resource_id=str(dataset.id),
        user_id=current_user.id,
        details={"symbols": dataset.symbols_json, "rows": dataset.row_count},
        ip_address=request.client.host if request.client else None,
    )

    return DatasetUploadResponse(
        dataset=DatasetResponse.model_validate(dataset),
        validation=ValidationReportResponse.model_validate(report),
    )


@router.get("/datasets", response_model=list[DatasetResponse])
def list_datasets(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = (
        db.query(Dataset)
        .order_by(Dataset.created_at.desc(), Dataset.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [DatasetResponse.model_validate(item) for item in items]


@router.get("/datasets/{dataset_id}", response_model=DatasetDetailResponse)
def get_dataset(
    dataset_id: int,
    symbol: Optional[str] = Query(default=None),
    limit: int = Query(default=500, ge=10, le=5000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    csv_source = dataset.cleaned_csv_text or dataset.raw_csv_text
    df = pd.read_csv(io.StringIO(csv_source))
    target_symbol = (symbol or dataset.symbol).upper()
    if "Symbol" in df.columns:
        df = df[df["Symbol"].astype(str).str.upper() == target_symbol]
    preview_rows = df.tail(limit).to_dict(orient="records")

    options_preview_rows = []
    if dataset.options_csv_text:
        opt_df = pd.read_csv(io.StringIO(dataset.options_csv_text))
        if "Symbol" in opt_df.columns:
            opt_df = opt_df[opt_df["Symbol"].astype(str).str.upper() == target_symbol]
        options_preview_rows = opt_df.tail(200).to_dict(orient="records")

    report = (
        db.query(DataValidationReport)
        .filter(DataValidationReport.dataset_id == dataset.id)
        .order_by(DataValidationReport.id.desc())
        .first()
    )

    base = DatasetResponse.model_validate(dataset).model_dump()
    return DatasetDetailResponse(
        **base,
        preview_rows=preview_rows,
        options_preview_rows=options_preview_rows,
        validation_report=ValidationReportResponse.model_validate(report) if report else None,
    )


@router.get("/datasets/{dataset_id}/validation", response_model=ValidationReportResponse)
def get_dataset_validation(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = (
        db.query(DataValidationReport)
        .filter(DataValidationReport.dataset_id == dataset_id)
        .order_by(DataValidationReport.id.desc())
        .first()
    )
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Validation report not found.")
    return ValidationReportResponse.model_validate(report)


@router.get("/datasets/{dataset_id}/download")
def download_cleaned_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    csv_payload = dataset.cleaned_csv_text or dataset.raw_csv_text
    safe_name = dataset.symbol.lower().replace(" ", "_")
    return Response(
        content=csv_payload,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_cleaned.csv"'},
    )


@router.get("/features/catalog")
def get_feature_catalog(current_user: User = Depends(get_current_user)):
    return {
        "version": FEATURE_VERSION,
        "core_equity_features": CORE_EQUITY_FEATURES,
        "options_features": OPTIONS_FEATURES,
        "catalog": FEATURE_CATALOG,
    }


@router.post("/datasets/{dataset_id}/features")
def preview_and_store_features(
    dataset_id: int,
    symbol: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    target_symbol = (symbol or dataset.symbol).strip().upper()
    csv_text = dataset.cleaned_csv_text or dataset.raw_csv_text
    try:
        res = compute_point_in_time_features(
            ohlcv_csv_text=csv_text,
            symbol=target_symbol,
            options_csv_text=dataset.options_csv_text,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    fs = FeatureSet(
        dataset_id=dataset.id,
        symbol=target_symbol,
        version=FEATURE_VERSION,
        feature_list_json=res.feature_columns,
        row_count=len(res.df),
        warmup_rows_dropped=res.warmup_rows_dropped,
        leakage_check_passed=res.leakage_check_passed,
        metadata_json={"options_included": res.options_included, "total_raw_rows": res.total_raw_rows},
    )
    db.add(fs)
    db.commit()
    db.refresh(fs)

    tail_rows = res.df[["DateStr", "Close"] + res.feature_columns].tail(120).to_dict(orient="records")
    return {
        "feature_set_id": fs.id,
        "version": FEATURE_VERSION,
        "symbol": target_symbol,
        "feature_columns": res.feature_columns,
        "options_included": res.options_included,
        "warmup_rows_dropped": res.warmup_rows_dropped,
        "row_count": len(res.df),
        "leakage_check_passed": res.leakage_check_passed,
        "preview_rows": tail_rows,
    }
