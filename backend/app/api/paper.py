import io
from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
import pandas as pd
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.session import get_db
from app.models.entities import (
    Dataset,
    PaperPortfolio,
    PaperPosition,
    SimulatedTransaction,
    User,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/paper", tags=["Paper Trading Simulator"])


class PaperOrderRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=64)
    side: str = Field(..., pattern="^(BUY|SELL)$")
    quantity: float = Field(..., gt=0, le=1e7)
    price: Optional[float] = Field(default=None, gt=0)
    dataset_id: Optional[int] = None
    transaction_cost_bps: float = Field(default=10.0, ge=0.0, le=500.0)
    note: Optional[str] = Field(default="Simulated paper research order", max_length=255)


class ResetPortfolioRequest(BaseModel):
    initial_capital: float = Field(default=100000.0, gt=0, le=1e9)


def _get_or_create_portfolio(db: Session, user: User) -> PaperPortfolio:
    portfolio = (
        db.query(PaperPortfolio)
        .filter(PaperPortfolio.user_id == user.id)
        .order_by(PaperPortfolio.id.asc())
        .first()
    )
    if not portfolio:
        portfolio = PaperPortfolio(
            user_id=user.id,
            name="Primary Research Paper Portfolio",
            initial_capital=100000.0,
            cash_balance=100000.0,
        )
        db.add(portfolio)
        db.commit()
        db.refresh(portfolio)
    return portfolio


def _resolve_latest_price(db: Session, symbol: str, dataset_id: Optional[int]) -> Optional[float]:
    q = db.query(Dataset)
    if dataset_id is not None:
        q = q.filter(Dataset.id == dataset_id)
    datasets = q.order_by(Dataset.created_at.desc(), Dataset.id.desc()).limit(10).all()
    sym_u = symbol.strip().upper()
    for ds in datasets:
        if sym_u in [s.upper() for s in (ds.symbols_json or [])]:
            csv_text = ds.cleaned_csv_text or ds.raw_csv_text
            df = pd.read_csv(io.StringIO(csv_text))
            df["Symbol"] = df["Symbol"].astype(str).str.strip().str.upper()
            sub = df[df["Symbol"] == sym_u].sort_values("Date")
            if not sub.empty:
                return float(sub["Close"].iloc[-1])
    return None


@router.get("/portfolio")
def get_portfolio(
    dataset_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    portfolio = _get_or_create_portfolio(db, current_user)
    positions = (
        db.query(PaperPosition)
        .filter(PaperPosition.portfolio_id == portfolio.id, PaperPosition.quantity > 0)
        .all()
    )
    txs = (
        db.query(SimulatedTransaction)
        .filter(SimulatedTransaction.portfolio_id == portfolio.id)
        .order_by(SimulatedTransaction.executed_at.asc(), SimulatedTransaction.id.asc())
        .all()
    )

    realized_pnl_total = sum(t.realized_pnl for t in txs)
    holdings = []
    market_value_total = 0.0
    unrealized_pnl_total = 0.0

    for pos in positions:
        latest_p = _resolve_latest_price(db, pos.symbol, dataset_id) or pos.last_price or pos.avg_cost
        mv = pos.quantity * latest_p
        upnl = (latest_p - pos.avg_cost) * pos.quantity
        market_value_total += mv
        unrealized_pnl_total += upnl
        holdings.append(
            {
                "symbol": pos.symbol,
                "quantity": round(pos.quantity, 4),
                "avg_cost": round(pos.avg_cost, 4),
                "mark_price": round(latest_p, 4),
                "market_value": round(mv, 2),
                "unrealized_pnl": round(upnl, 2),
                "unrealized_pnl_pct": round(((latest_p / pos.avg_cost) - 1.0) * 100.0, 2)
                if pos.avg_cost > 0
                else 0.0,
            }
        )

    total_equity = portfolio.cash_balance + market_value_total
    total_return_pct = (
        ((total_equity / portfolio.initial_capital) - 1.0) * 100.0
        if portfolio.initial_capital > 0
        else 0.0
    )

    # Reconstruct simulated equity trajectory across transactions + benchmark flat baseline
    equity_history = [
        {
            "step": "Start",
            "portfolio_equity": round(portfolio.initial_capital, 2),
            "benchmark_capital": round(portfolio.initial_capital, 2),
        }
    ]
    running_cash = portfolio.initial_capital
    running_pos: Dict[str, float] = {}
    last_prices: Dict[str, float] = {}
    for idx, t in enumerate(txs, start=1):
        last_prices[t.symbol] = t.price
        if t.side == "BUY":
            running_cash -= t.quantity * t.price + t.transaction_cost
            running_pos[t.symbol] = running_pos.get(t.symbol, 0.0) + t.quantity
        else:
            running_cash += t.quantity * t.price - t.transaction_cost
            running_pos[t.symbol] = max(0.0, running_pos.get(t.symbol, 0.0) - t.quantity)
        holdings_val = sum(q * last_prices.get(s, 0.0) for s, q in running_pos.items())
        equity_history.append(
            {
                "step": f"Tx #{idx} ({t.symbol})",
                "portfolio_equity": round(running_cash + holdings_val, 2),
                "benchmark_capital": round(portfolio.initial_capital, 2),
            }
        )

    return {
        "portfolio_id": portfolio.id,
        "name": portfolio.name,
        "initial_capital": round(portfolio.initial_capital, 2),
        "cash_balance": round(portfolio.cash_balance, 2),
        "holdings_value": round(market_value_total, 2),
        "total_equity": round(total_equity, 2),
        "realized_pnl": round(realized_pnl_total, 2),
        "unrealized_pnl": round(unrealized_pnl_total, 2),
        "total_return_pct": round(total_return_pct, 2),
        "holdings": holdings,
        "equity_history": equity_history,
        "simulation_notice": "VIRTUAL PAPER TRADING ONLY — Zero live broker connectivity or real capital at risk.",
    }


@router.post("/orders", status_code=status.HTTP_201_CREATED)
def place_paper_order(
    payload: PaperOrderRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    portfolio = _get_or_create_portfolio(db, current_user)
    symbol = payload.symbol.strip().upper()
    fill_price = payload.price or _resolve_latest_price(db, symbol, payload.dataset_id)
    if fill_price is None or fill_price <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Cannot determine reference price for '{symbol}'. Provide a positive price or load a dataset containing {symbol}.",
        )

    notional = payload.quantity * fill_price
    fee = notional * (payload.transaction_cost_bps / 10000.0)

    pos = (
        db.query(PaperPosition)
        .filter(PaperPosition.portfolio_id == portfolio.id, PaperPosition.symbol == symbol)
        .first()
    )

    realized_pnl = 0.0
    if payload.side == "BUY":
        total_debit = notional + fee
        if total_debit > portfolio.cash_balance:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient virtual cash balance (${portfolio.cash_balance:,.2f}) for order cost (${total_debit:,.2f}).",
            )
        portfolio.cash_balance -= total_debit
        if pos and pos.quantity > 0:
            new_qty = pos.quantity + payload.quantity
            pos.avg_cost = ((pos.quantity * pos.avg_cost) + notional) / new_qty
            pos.quantity = new_qty
            pos.last_price = fill_price
        else:
            if pos is None:
                pos = PaperPosition(
                    portfolio_id=portfolio.id,
                    symbol=symbol,
                    quantity=payload.quantity,
                    avg_cost=fill_price,
                    last_price=fill_price,
                )
                db.add(pos)
            else:
                pos.quantity = payload.quantity
                pos.avg_cost = fill_price
                pos.last_price = fill_price
    else:  # SELL
        if not pos or pos.quantity < payload.quantity:
            held = pos.quantity if pos else 0.0
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient virtual shares of {symbol} (held: {held:.4f}, requested: {payload.quantity:.4f}).",
            )
        proceeds = notional - fee
        realized_pnl = (fill_price - pos.avg_cost) * payload.quantity - fee
        portfolio.cash_balance += proceeds
        pos.quantity -= payload.quantity
        pos.last_price = fill_price

    tx = SimulatedTransaction(
        portfolio_id=portfolio.id,
        symbol=symbol,
        side=payload.side,
        quantity=payload.quantity,
        price=fill_price,
        transaction_cost=round(fee, 4),
        realized_pnl=round(realized_pnl, 4),
        note=(payload.note or "Simulated paper order").strip()[:255],
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)

    record_audit_log(
        db,
        action="PAPER_ORDER_EXECUTED",
        resource_type="simulated_transaction",
        resource_id=str(tx.id),
        user_id=current_user.id,
        details={
            "symbol": symbol,
            "side": payload.side,
            "quantity": payload.quantity,
            "price": fill_price,
            "fee": round(fee, 4),
        },
        ip_address=request.client.host if request.client else None,
    )

    return {
        "id": tx.id,
        "symbol": tx.symbol,
        "side": tx.side,
        "quantity": tx.quantity,
        "price": tx.price,
        "transaction_cost": tx.transaction_cost,
        "realized_pnl": tx.realized_pnl,
        "note": tx.note,
        "executed_at": tx.executed_at.isoformat(),
        "cash_balance": round(portfolio.cash_balance, 2),
    }


@router.get("/transactions")
def get_transactions(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    portfolio = _get_or_create_portfolio(db, current_user)
    txs = (
        db.query(SimulatedTransaction)
        .filter(SimulatedTransaction.portfolio_id == portfolio.id)
        .order_by(SimulatedTransaction.executed_at.desc(), SimulatedTransaction.id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": t.id,
            "symbol": t.symbol,
            "side": t.side,
            "quantity": t.quantity,
            "price": t.price,
            "transaction_cost": t.transaction_cost,
            "realized_pnl": t.realized_pnl,
            "note": t.note,
            "executed_at": t.executed_at.isoformat(),
        }
        for t in txs
    ]


@router.post("/reset")
def reset_portfolio(
    payload: ResetPortfolioRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    portfolio = _get_or_create_portfolio(db, current_user)
    db.query(PaperPosition).filter(PaperPosition.portfolio_id == portfolio.id).delete()
    db.query(SimulatedTransaction).filter(SimulatedTransaction.portfolio_id == portfolio.id).delete()
    portfolio.initial_capital = payload.initial_capital
    portfolio.cash_balance = payload.initial_capital
    db.commit()

    record_audit_log(
        db,
        action="PAPER_PORTFOLIO_RESET",
        resource_type="paper_portfolio",
        resource_id=str(portfolio.id),
        user_id=current_user.id,
        details={"initial_capital": payload.initial_capital},
        ip_address=request.client.host if request.client else None,
    )
    return {"status": "reset", "initial_capital": payload.initial_capital}
