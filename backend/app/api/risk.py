from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.session import get_db
from app.ml.risk.analytics import compute_risk_analytics
from app.models.entities import Dataset, RiskAssessment, User
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/risk", tags=["Risk Analytics"])


class RiskAnalyzeRequest(BaseModel):
    dataset_id: int
    symbol: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    risk_free_rate_annual: float = Field(default=0.04, ge=0.0, le=0.25)


@router.post("/analyze")
def analyze_risk(
    payload: RiskAnalyzeRequest,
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
        res = compute_risk_analytics(
            ohlcv_csv_text=csv_text,
            symbol=symbol,
            start_date=payload.start_date,
            end_date=payload.end_date,
            risk_free_rate_annual=payload.risk_free_rate_annual,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    record = RiskAssessment(
        dataset_id=dataset.id,
        symbol=res["symbol"],
        as_of_date=res["as_of_date"],
        risk_score=res["risk_score"],
        risk_category=res["risk_category"],
        annualized_volatility=res["annualized_volatility"],
        max_drawdown=res["max_drawdown"],
        downside_deviation=res["downside_deviation"],
        sharpe_ratio=res["sharpe_ratio"],
        sortino_ratio=res["sortino_ratio"],
        var_95_historical=res["var_95_historical"],
        cvar_95=res["cvar_95"],
        methodology_json=res["methodology_json"],
        contributors_json=res["contributors_json"],
        volatility_trend_json=res["volatility_trend_json"],
        drawdown_series_json=res["drawdown_series_json"],
        data_coverage_pct=res["data_coverage_pct"],
        created_by=current_user.id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    record_audit_log(
        db,
        action="RISK_ANALYZED",
        resource_type="risk_assessment",
        resource_id=str(record.id),
        user_id=current_user.id,
        details={"symbol": symbol, "risk_score": record.risk_score, "category": record.risk_category},
        ip_address=request.client.host if request.client else None,
    )

    return {"id": record.id, "dataset_id": dataset.id, **res}


@router.get("/latest")
def get_latest_risk(
    dataset_id: Optional[int] = Query(default=None),
    symbol: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(RiskAssessment)
    if dataset_id is not None:
        q = q.filter(RiskAssessment.dataset_id == dataset_id)
    if symbol:
        q = q.filter(RiskAssessment.symbol == symbol.strip().upper())
    rec = q.order_by(RiskAssessment.created_at.desc(), RiskAssessment.id.desc()).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No risk assessment found.")
    return {
        "id": rec.id,
        "dataset_id": rec.dataset_id,
        "symbol": rec.symbol,
        "as_of_date": rec.as_of_date,
        "risk_score": rec.risk_score,
        "risk_category": rec.risk_category,
        "annualized_volatility": rec.annualized_volatility,
        "max_drawdown": rec.max_drawdown,
        "downside_deviation": rec.downside_deviation,
        "sharpe_ratio": rec.sharpe_ratio,
        "sortino_ratio": rec.sortino_ratio,
        "var_95_historical": rec.var_95_historical,
        "cvar_95": rec.cvar_95,
        "data_coverage_pct": rec.data_coverage_pct,
        "methodology_json": rec.methodology_json,
        "contributors_json": rec.contributors_json,
        "volatility_trend_json": rec.volatility_trend_json,
        "drawdown_series_json": rec.drawdown_series_json,
    }
