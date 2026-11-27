import io
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
import joblib
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.session import get_db
from app.ml.backtesting.engine import run_historical_backtest
from app.models.entities import BacktestRun, Dataset, ModelRegistry, User
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/backtest", tags=["Historical Backtesting"])


class BacktestRunRequest(BaseModel):
    dataset_id: int
    symbol: Optional[str] = None
    model_id: Optional[int] = None
    strategy_name: str = Field(default="Signal Long / Cash", max_length=120)
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    initial_capital: float = Field(default=100000.0, gt=0, le=1e9)
    transaction_cost_bps: float = Field(default=10.0, ge=0.0, le=500.0)
    slippage_bps: float = Field(default=5.0, ge=0.0, le=500.0)
    position_size_pct: float = Field(default=1.0, ge=0.05, le=1.0)


@router.post("/run", status_code=status.HTTP_201_CREATED)
def execute_backtest(
    payload: BacktestRunRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    symbol = (payload.symbol or dataset.symbol).strip().upper()
    csv_text = dataset.cleaned_csv_text or dataset.raw_csv_text

    model_artifact = None
    model_id = payload.model_id
    if model_id is not None:
        m = db.query(ModelRegistry).filter(ModelRegistry.id == model_id).first()
        if not m:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found.")
        if m.artifact_blob:
            model_artifact = joblib.load(io.BytesIO(m.artifact_blob))

    try:
        res = run_historical_backtest(
            ohlcv_csv_text=csv_text,
            symbol=symbol,
            options_csv_text=dataset.options_csv_text,
            model_artifact=model_artifact,
            strategy_name=payload.strategy_name,
            start_date=payload.start_date,
            end_date=payload.end_date,
            initial_capital=payload.initial_capital,
            transaction_cost_bps=payload.transaction_cost_bps,
            slippage_bps=payload.slippage_bps,
            position_size_pct=payload.position_size_pct,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    run_rec = BacktestRun(
        dataset_id=dataset.id,
        model_id=model_id,
        symbol=res["symbol"],
        strategy_name=res["strategy_name"],
        start_date=res["start_date"],
        end_date=res["end_date"],
        initial_capital=res["initial_capital"],
        final_capital=res["final_capital"],
        transaction_cost_bps=res["transaction_cost_bps"],
        slippage_bps=res["slippage_bps"],
        position_size_pct=res["position_size_pct"],
        metrics_json=res["metrics"],
        equity_curve_json=res["equity_curve"],
        drawdown_curve_json=res["drawdown_curve"],
        trades_json=res["trades"],
        disclaimer=res["disclaimer"],
        created_by=current_user.id,
    )
    db.add(run_rec)
    db.commit()
    db.refresh(run_rec)

    record_audit_log(
        db,
        action="BACKTEST_EXECUTED",
        resource_type="backtest_run",
        resource_id=str(run_rec.id),
        user_id=current_user.id,
        details={
            "symbol": symbol,
            "strategy": run_rec.strategy_name,
            "total_return": res["metrics"]["total_return"],
            "num_trades": res["metrics"]["num_trades"],
        },
        ip_address=request.client.host if request.client else None,
    )

    return {"id": run_rec.id, "dataset_id": dataset.id, "model_id": model_id, **res}


@router.get("")
def list_backtests(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    runs = db.query(BacktestRun).order_by(BacktestRun.created_at.desc(), BacktestRun.id.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "dataset_id": r.dataset_id,
            "model_id": r.model_id,
            "symbol": r.symbol,
            "strategy_name": r.strategy_name,
            "start_date": r.start_date,
            "end_date": r.end_date,
            "initial_capital": r.initial_capital,
            "final_capital": r.final_capital,
            "metrics": r.metrics_json,
            "created_at": r.created_at.isoformat(),
        }
        for r in runs
    ]


@router.get("/{backtest_id}")
def get_backtest(
    backtest_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    r = db.query(BacktestRun).filter(BacktestRun.id == backtest_id).first()
    if not r:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Backtest run not found.")
    return {
        "id": r.id,
        "dataset_id": r.dataset_id,
        "model_id": r.model_id,
        "symbol": r.symbol,
        "strategy_name": r.strategy_name,
        "start_date": r.start_date,
        "end_date": r.end_date,
        "initial_capital": r.initial_capital,
        "final_capital": r.final_capital,
        "transaction_cost_bps": r.transaction_cost_bps,
        "slippage_bps": r.slippage_bps,
        "position_size_pct": r.position_size_pct,
        "metrics": r.metrics_json,
        "equity_curve": r.equity_curve_json,
        "drawdown_curve": r.drawdown_curve_json,
        "trades": r.trades_json,
        "disclaimer": r.disclaimer,
        "created_at": r.created_at.isoformat(),
    }
