from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class ValidationReportResponse(BaseModel):
    id: Optional[int] = None
    dataset_id: Optional[int] = None
    status: str
    schema_valid: Optional[bool] = None
    total_rows: int
    valid_rows: int
    missing_count: int
    duplicate_count: int
    invalid_date_count: int
    negative_price_count: int
    ohlc_mismatch_count: int
    missing_trading_days_count: int
    symbols: Optional[List[str]] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    report_json: Dict[str, Any]
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class DatasetResponse(BaseModel):
    id: int
    name: str
    symbol: str
    symbols_json: List[str]
    asset_type: str
    source: str
    is_sample: bool
    version: str
    row_count: int
    start_date: Optional[str]
    end_date: Optional[str]
    sha256_hash: str
    schema_valid: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class DatasetDetailResponse(DatasetResponse):
    preview_rows: List[Dict[str, Any]]
    options_preview_rows: List[Dict[str, Any]]
    validation_report: Optional[ValidationReportResponse] = None


class DatasetUploadResponse(BaseModel):
    dataset: DatasetResponse
    validation: ValidationReportResponse
