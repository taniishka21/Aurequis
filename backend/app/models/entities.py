from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    LargeBinary,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(50), default="researcher", nullable=False)
    organization: Mapped[str] = mapped_column(
        String(200), default="VIT Pune / Chatake Innoworks", nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    datasets: Mapped[List["Dataset"]] = relationship("Dataset", back_populates="uploader")
    portfolios: Mapped[List["PaperPortfolio"]] = relationship("PaperPortfolio", back_populates="user")


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    symbol: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    symbols_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    asset_type: Mapped[str] = mapped_column(String(32), default="equity", nullable=False)  # equity | options | combined
    source: Mapped[str] = mapped_column(String(200), default="User CSV Upload", nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    version: Mapped[str] = mapped_column(String(64), default="v1.0", nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    start_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    end_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    schema_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    raw_csv_text: Mapped[str] = mapped_column(Text, nullable=False)
    cleaned_csv_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    options_csv_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    uploaded_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    uploader: Mapped[Optional["User"]] = relationship("User", back_populates="datasets")
    validation_reports: Mapped[List["DataValidationReport"]] = relationship(
        "DataValidationReport", back_populates="dataset", cascade="all, delete-orphan"
    )
    feature_sets: Mapped[List["FeatureSet"]] = relationship(
        "FeatureSet", back_populates="dataset", cascade="all, delete-orphan"
    )


class DataValidationReport(Base):
    __tablename__ = "data_validation_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # PASSED | PASSED_WITH_WARNINGS | FAILED
    total_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valid_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    invalid_date_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    negative_price_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ohlc_mismatch_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_trading_days_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    report_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    dataset: Mapped["Dataset"] = relationship("Dataset", back_populates="validation_reports")


class FeatureSet(Base):
    __tablename__ = "feature_sets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    feature_list_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    warmup_rows_dropped: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    leakage_check_passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    dataset: Mapped["Dataset"] = relationship("Dataset", back_populates="feature_sets")


class TrainingExperiment(Base):
    __tablename__ = "training_experiments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    feature_set_id: Mapped[Optional[int]] = mapped_column(ForeignKey("feature_sets.id", ondelete="SET NULL"), nullable=True)
    symbol: Mapped[str] = mapped_column(String(64), nullable=False)
    model_type: Mapped[str] = mapped_column(String(64), nullable=False)  # rule_based | xgboost | lstm
    train_period: Mapped[str] = mapped_column(String(120), nullable=False)
    val_period: Mapped[str] = mapped_column(String(120), nullable=False)
    test_period: Mapped[str] = mapped_column(String(120), nullable=False)
    hyperparameters_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    metrics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    walk_forward_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="COMPLETED", nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ModelRegistry(Base):
    __tablename__ = "model_registry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    model_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    symbol: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    experiment_id: Mapped[Optional[int]] = mapped_column(ForeignKey("training_experiments.id", ondelete="SET NULL"), nullable=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    feature_list_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    metrics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    calibration_status: Mapped[str] = mapped_column(String(64), default="Uncalibrated", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    artifact_blob: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)
    limitations_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("model_registry.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    prediction_date: Mapped[str] = mapped_column(String(32), nullable=False)
    signal_label: Mapped[str] = mapped_column(String(32), nullable=False)  # POSITIVE | NEUTRAL | NEGATIVE | INSUFFICIENT_DATA
    predicted_probability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    calibrated_probability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    class_probabilities_json: Mapped[Dict[str, float]] = mapped_column(JSON, default=dict, nullable=False)
    uncertainty_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    confidence_interval_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    ood_warning: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ood_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    calibration_status: Mapped[str] = mapped_column(String(64), default="Uncalibrated", nullable=False)
    data_coverage_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    research_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    explanation: Mapped[Optional["ShapExplanation"]] = relationship(
        "ShapExplanation", back_populates="prediction", uselist=False, cascade="all, delete-orphan"
    )


class ShapExplanation(Base):
    __tablename__ = "shap_explanations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id", ondelete="CASCADE"), unique=True, nullable=False)
    method: Mapped[str] = mapped_column(String(64), nullable=False)
    base_value: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    feature_contributions_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    global_importance_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    plain_language_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    supporting_factors_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    opposing_factors_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    prediction: Mapped["Prediction"] = relationship("Prediction", back_populates="explanation")


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    as_of_date: Mapped[str] = mapped_column(String(32), nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_category: Mapped[str] = mapped_column(String(32), nullable=False)  # LOW | MODERATE | ELEVATED | HIGH
    annualized_volatility: Mapped[float] = mapped_column(Float, nullable=False)
    max_drawdown: Mapped[float] = mapped_column(Float, nullable=False)
    downside_deviation: Mapped[float] = mapped_column(Float, nullable=False)
    sharpe_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sortino_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    var_95_historical: Mapped[float] = mapped_column(Float, nullable=False)
    cvar_95: Mapped[float] = mapped_column(Float, nullable=False)
    methodology_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    contributors_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    volatility_trend_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    drawdown_series_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    data_coverage_pct: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class BacktestRun(Base):
    __tablename__ = "backtest_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    model_id: Mapped[Optional[int]] = mapped_column(ForeignKey("model_registry.id", ondelete="SET NULL"), nullable=True)
    symbol: Mapped[str] = mapped_column(String(64), nullable=False)
    strategy_name: Mapped[str] = mapped_column(String(120), nullable=False)
    start_date: Mapped[str] = mapped_column(String(32), nullable=False)
    end_date: Mapped[str] = mapped_column(String(32), nullable=False)
    initial_capital: Mapped[float] = mapped_column(Float, nullable=False)
    final_capital: Mapped[float] = mapped_column(Float, nullable=False)
    transaction_cost_bps: Mapped[float] = mapped_column(Float, nullable=False)
    slippage_bps: Mapped[float] = mapped_column(Float, nullable=False)
    position_size_pct: Mapped[float] = mapped_column(Float, nullable=False)
    metrics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    equity_curve_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    drawdown_curve_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    trades_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PaperPortfolio(Base):
    __tablename__ = "paper_portfolios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), default="Research Paper Portfolio", nullable=False)
    initial_capital: Mapped[float] = mapped_column(Float, default=100000.0, nullable=False)
    cash_balance: Mapped[float] = mapped_column(Float, default=100000.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="portfolios")
    positions: Mapped[List["PaperPosition"]] = relationship(
        "PaperPosition", back_populates="portfolio", cascade="all, delete-orphan"
    )
    transactions: Mapped[List["SimulatedTransaction"]] = relationship(
        "SimulatedTransaction", back_populates="portfolio", cascade="all, delete-orphan"
    )


class PaperPosition(Base):
    __tablename__ = "paper_positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("paper_portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    last_price: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    portfolio: Mapped["PaperPortfolio"] = relationship("PaperPortfolio", back_populates="positions")


class SimulatedTransaction(Base):
    __tablename__ = "simulated_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("paper_portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(64), nullable=False)
    side: Mapped[str] = mapped_column(String(16), nullable=False)  # BUY | SELL
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    transaction_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    realized_pnl: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    note: Mapped[str] = mapped_column(String(255), default="Simulated paper order", nullable=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    portfolio: Mapped["PaperPortfolio"] = relationship("PaperPortfolio", back_populates="transactions")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="SUCCESS", nullable=False)
    details_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
