# AUREQIS — Project Handover & System Audit Report

**Date:** 2026-11-27  
**Project:** AUREQIS (Explainable Machine Learning for Equity and Options Market Research)  
**Lead Academic/Industry Partners:** Vishwakarma Institute of Technology (VIT Pune) & Chatake Innoworks Pvt. Ltd. (CodeSmith Division)  
**Handover Author:** Antigravity AI Assistant

---

## 1. Executive Summary & Existing Architecture

AUREQIS is an institutional-grade, academically rigorous web platform for explainable machine learning research on equity and options market data. It specifically rejects "black-box" ML and speculative hype, strictly enforcing:
- Temporal order without data leakage (no lookahead, no random train-test splits).
- Point-in-time feature transformations (all features lagged, rolling statistics exclude day $t$).
- Execution realism in backtesting ($t+1$ Open execution, explicit transaction costs and slippage in basis points).
- Transparent explainability via SHAP (Kernel/Tree SHAP and feature attributions with uncertainty quantification and out-of-distribution detection).
- Comprehensive audit trails for every research hypothesis, paper order, model registration, and data upload.

### Architectural Stack

- **Backend:**
  - **Framework:** FastAPI `0.115.6`, Uvicorn `0.34.0`, Python 3.12
  - **Validation & Settings:** Pydantic `2.10.6`, Pydantic Settings `2.7.1`
  - **ORM & Database:** SQLAlchemy `2.0.37`, Alembic `1.14.1`, SQLite (dev) / PostgreSQL (production with `psycopg` 3.2.4 binary)
  - **Machine Learning & Analytics:** Scikit-Learn `1.6.1`, XGBoost `2.1.3`, PyTorch `2.5.1`, SHAP `0.46.0`, Pandas `2.2.3`, NumPy `2.1.3`, Joblib `1.4.2`
  - **Security:** Bcrypt `4.2.1` password hashing, PyJWT `2.10.1` HS256 tokens, sliding-window in-memory IP rate limiter, strict CORS middleware

- **Frontend:**
  - **Framework:** React `18.3.1`, TypeScript `5.7.3`, Vite `5.4.21`
  - **Styling & UI:** Tailwind CSS `3.4.17`, Lucide React `0.469.0`, Custom design system with institutional dark theme
  - **Routing:** React Router DOM `7.1.5`
  - **Data Visualization:** Recharts `2.15.0` (Candlestick/Price History, Waterfall SHAP charts, Equity curves, Drawdown series, Feature importance bar charts)
  - **HTTP Client:** Axios `1.7.9` with Bearer token interceptor and standardized error response extraction

---

## 2. Completed Functionality (Phases 1 - 8)

The previous development phases delivered a robust, complete domain and ML core:

1. **Phase 1 — Project Initialization, Backend & Database:**
   - FastAPI structure with modular routing (`auth`, `data`, `models_api`, `analysis`, `risk`, `backtest`, `paper`, `audit`, `health`).
   - SQLAlchemy declarative models (`User`, `Dataset`, `DataValidationReport`, `FeatureSet`, `TrainingExperiment`, `ModelRegistry`, `Prediction`, `ShapExplanation`, `RiskAssessment`, `BacktestRun`, `PaperPortfolio`, `PaperPosition`, `SimulatedTransaction`, `AuditLog`).
   - Alembic migration `782caf823bb8` applied cleanly to database head.

2. **Phase 2 — Design System, Authentication & Navigation:**
   - Institutional dark-mode design system (`#070B12`, `#0D131F`, emerald/cyan accents, amber warnings, crimson risks).
   - Reusable UI kit (`Card`, `Button`, `MetricTile`, `Badge`, `SignalBadge`, `LoadingState`, `EmptyState`, `ErrorBanner`, `DisclaimerBanner`, `SampleDataBanner`).
   - JWT authentication (`/api/auth/register`, `/api/auth/login`, `/api/auth/me`), protected routes, and session persistence in `localStorage`.

3. **Phase 3 — Market Data Ingestion & Validation:**
   - Strict OHLCV schema verification (`Date`, `Open`, `High`, `Low`, `Close`, `Volume`), optional Options chain support (`strike`, `iv`, `delta`, `gamma`, `vega`, `theta`).
   - Validation engine checks for monotonic dates, missing trading days/gaps, negative values, and $High < Low$ anomalies.
   - Sample dataset generator with realistic synthetic/geometric Brownian motion market dynamics (`sample_equity_ohlcv.csv`, `sample_options_chain.csv`).

4. **Phase 4 — Feature Engineering & Preprocessing Pipeline:**
   - 28 point-in-time features computed without lookahead:
     - Returns & momentum: 1d, 5d, 20d lagged returns, MACD, RSI (14-day Wilder smoothing).
     - Volatility & spreads: Realized 20d volatility, Bollinger Bands, ATR.
     - Moving averages: SMA 20, SMA 50, EMA 12, EMA 26.
     - Volume dynamics: 20-day Volume SMA ratio, OBV.
     - Options implied surface: ATM IV, IV Skew (25-delta Put vs Call), Options Volume Put/Call ratio.
   - Warmup row trimming and feature schema metadata storage.

5. **Phase 5 — Baseline, XGBoost & LSTM Models:**
   - **Baseline Rule-Based Model:** Interpretable moving average crossover + RSI momentum signal.
   - **XGBoost Classifier:** Tree-based multi-class model (`POSITIVE`, `NEUTRAL`, `NEGATIVE`) with early stopping, class probability calibration, and uncertainty scoring.
   - **LSTM Sequence Network:** PyTorch recurrent neural network for temporal feature windows with softmax probabilities and out-of-distribution (OOD) distance checking.
   - Strict chronological Train (60%), Validation (20%), and Test (20%) partitioning.

6. **Phase 6 — Walk-Forward Evaluation & SHAP Explainability:**
   - Anchored expanding walk-forward cross-validation ($k=3$ or $k=5$ chronological folds).
   - TreeSHAP for XGBoost and KernelSHAP / linear gradient proxy for baseline/LSTM.
   - Local waterfall breakdown, top supporting & opposing drivers, and synthesized plain-language research explanation.

7. **Phase 7 — Risk Analytics & Historical Backtesting:**
   - Comprehensive risk metrics: Annualized Volatility, Historical VaR 95%, CVaR 95% (Expected Shortfall), Maximum Drawdown, Downside Deviation, Sharpe & Sortino ratios.
   - Discrete historical backtest engine with $t+1$ Open fill price, explicit transaction costs (bps), slippage (bps), and benchmark Buy & Hold comparison.

8. **Phase 8 — Paper Trading, Model Registry & Audit Logs:**
   - Virtual paper portfolio with $100,000 cash balance, multi-asset position ledger, PnL tracking, and transaction history.
   - Model Registry with model versioning, active model toggling, calibration status, and academic limitation notices.
   - Immutable audit logging for all user interactions, model trainings, and financial executions.

---

## 3. Database Schema & Models

| Table Name | Description | Key Columns / Constraints |
|---|---|---|
| `users` | User accounts and credentials | `id`, `email` (unique), `hashed_password`, `role`, `organization`, `is_active` |
| `datasets` | Ingested market data files | `id`, `name`, `symbol`, `symbols_json`, `asset_type`, `sha256_hash`, `raw_csv_text`, `cleaned_csv_text` |
| `data_validation_reports` | Data quality checks | `id`, `dataset_id`, `status`, `valid_rows`, `ohlc_mismatch_count`, `report_json` |
| `feature_sets` | Computed feature matrices | `id`, `dataset_id`, `symbol`, `version`, `feature_list_json`, `leakage_check_passed` |
| `training_experiments` | Model training runs | `id`, `dataset_id`, `model_type`, `train_period`, `val_period`, `test_period`, `metrics_json` |
| `model_registry` | Production-ready models | `id`, `name`, `model_type`, `version`, `symbol`, `calibration_status`, `is_active`, `artifact_blob` |
| `predictions` | Point-in-time inferences | `id`, `dataset_id`, `model_id`, `symbol`, `prediction_date`, `signal_label`, `uncertainty_score` |
| `shap_explanations` | Feature attributions | `id`, `prediction_id` (unique), `method`, `base_value`, `feature_contributions_json`, `plain_language_summary` |
| `risk_assessments` | Historical risk analyses | `id`, `dataset_id`, `symbol`, `as_of_date`, `risk_score`, `annualized_volatility`, `max_drawdown`, `var_95_historical` |
| `backtest_runs` | Strategy backtests | `id`, `dataset_id`, `model_id`, `symbol`, `strategy_name`, `metrics_json`, `equity_curve_json`, `trades_json` |
| `paper_portfolios` | Virtual user portfolios | `id`, `user_id`, `cash_balance`, `initial_capital` |
| `paper_positions` | Open paper holdings | `id`, `portfolio_id`, `symbol`, `quantity`, `avg_cost`, `last_price` |
| `simulated_transactions` | Executed paper orders | `id`, `portfolio_id`, `symbol`, `side`, `quantity`, `price`, `transaction_cost`, `realized_pnl` |
| `audit_logs` | Audit trail | `id`, `user_id`, `action`, `resource_type`, `resource_id`, `status`, `details_json`, `ip_address` |

---

## 4. API Endpoints Map

### Health & Auth
- `GET /health` & `GET /api/health` — API status and database connectivity check.
- `POST /api/auth/register` — Create researcher account.
- `POST /api/auth/login` — Authenticate and receive JWT token.
- `GET /api/auth/me` — Retrieve active session profile.

### Market Data & Feature Engineering
- `POST /api/data/validate` — Validate raw OHLCV and options CSV without persisting.
- `POST /api/data/upload` — Ingest, validate, and store dataset.
- `POST /api/data/load-sample` — Ingest bundled sample equity and options data.
- `GET /api/data/datasets` — List available datasets.
- `GET /api/data/datasets/{id}` — Get dataset details, preview rows, and validation report.
- `GET /api/data/datasets/{id}/validation` — Retrieve full validation report.
- `GET /api/data/datasets/{id}/download` — Export cleaned CSV.
- `GET /api/data/features/catalog` — List 28 feature definitions and formulas.
- `POST /api/data/datasets/{id}/features` — Compute and cache point-in-time features.

### Models & Training
- `POST /api/models/train` — Train Rule-Based, XGBoost, and LSTM models with chronological split.
- `GET /api/models` — List registered models (filter by `dataset_id`, `symbol`).
- `GET /api/models/compare` — Compare metrics (Accuracy, F1, Log Loss, ROC-AUC) across models.
- `GET /api/models/{id}` — Get single model metadata.
- `POST /api/models/{id}/activate` — Activate selected model for inference.

### Research Analysis & Explainability
- `GET /api/analysis/overview` — Dashboard summary metrics, latest prediction, and risk score.
- `POST /api/analysis/run` — Run hypothesis inference on specified date with SHAP attribution.
- `GET /api/analysis/{prediction_id}` — Get prediction record.
- `GET /api/analysis/{prediction_id}/explanation` — Get detailed SHAP waterfall and factor summaries.

### Risk & Backtesting
- `POST /api/risk/analyze` — Calculate full risk profile (VaR, CVaR, Drawdown, Sharpe, Sortino).
- `GET /api/risk/latest` — Get latest risk assessment for dataset and symbol.
- `POST /api/backtest/run` — Run $t+1$ Open backtest simulation with costs and slippage.
- `GET /api/backtest` — List backtest history.
- `GET /api/backtest/{id}` — Retrieve backtest detail including equity curve and trade logs.

### Paper Trading & Audit
- `GET /api/paper/portfolio` — Get user portfolio value, cash, positions, and current PnL.
- `POST /api/paper/orders` — Place virtual BUY/SELL order with slippage and commission.
- `GET /api/paper/transactions` — Get executed paper transaction log.
- `POST /api/paper/reset` — Reset portfolio to initial capital.
- `GET /api/audit/logs` — Query audit logs with pagination and action filtering.

---

## 5. Frontend Pages & Current Integration Status (Phase 9)

| Frontend Page | Path | Status | Connected Endpoints | Notes |
|---|---|---|---|---|
| **Landing** | `/` | Operational | None (public) | Hero, academic disclosures, feature overview, CTA |
| **Auth** | `/auth` | Operational | `/api/auth/login`, `/api/auth/register` | Toggle between Login/Register, token storage |
| **Dashboard** | `/dashboard` | Operational | `/api/data/datasets`, `/api/analysis/overview` | Summary tiles, latest signal, risk gauge, quick actions |
| **Market Data** | `/data` | Operational | `/api/data/datasets`, `/api/data/load-sample`, `/api/data/validate`, `/api/data/upload`, `/api/data/datasets/{id}/download` | CSV upload, sample loader, OHLCV chart, validation details |
| **Stock Analysis** | `/analysis` | Operational | `/api/data/datasets`, `/api/models`, `/api/analysis/run` | Point-in-time date selector, signal badge, confidence, factors |
| **Model Comparison** | `/models` | Operational | `/api/models/compare`, `/api/models/train`, `/api/data/datasets` | Chronological metrics, walk-forward fold scores, train trigger |
| **Explainability** | `/explainability` | Operational | `/api/analysis/overview`, `/api/analysis/{id}/explanation` | SHAP waterfall chart, global feature bar chart, factor lists |
| **Risk Analytics** | `/risk` | Operational | `/api/data/datasets`, `/api/risk/latest`, `/api/risk/analyze` | VaR/CVaR cards, volatility trend chart, underwater drawdown chart |
| **Backtesting** | `/backtesting` | Operational | `/api/data/datasets`, `/api/models`, `/api/backtest/run` | Parameter configuration, equity curve chart, trade log table |
| **Paper Trading** | `/paper-trading` | Operational | `/api/paper/portfolio`, `/api/paper/transactions`, `/api/paper/orders`, `/api/paper/reset` | Order entry form, holdings table, trade history, portfolio reset |
| **Model Registry** | `/registry` | Operational | `/api/models`, `/api/models/{id}/activate` | Registry table, active badge, limitations disclosure, activation |
| **Audit Logs** | `/audit` | Operational | `/api/audit/logs` | Searchable audit table, JSON detail modal, status badges |
| **Settings & About** | `/settings` | Operational | `/api/health`, `/api/data/features/catalog` | Version information, API health check, 28-feature catalog, academic references |

---

## 6. Verification Status & Test Execution

### Tests Executed During Handover Inspection
- **Frontend Vitest:** Executed 2/2 tests in `frontend/tests/phase2.test.tsx` (`100% PASS`).
- **Frontend TypeScript & Vite Build:** Executed `tsc -b && vite build` (`100% PASS`, zero type errors).
- **Backend Pytest Suite:** Executed all 8 test modules in `backend/tests/` (`8/8 PASSED in 24.75s`):
  - `test_phase1_auth_health.py` (2 tests: Health & Auth flow)
  - `test_phase3_data.py` (2 tests: Ingestion & Validation logic)
  - `test_phase4_features.py` (1 test: Feature engineering pipeline)
  - `test_phase5_6_ml_shap.py` (1 test: Model training, walk-forward, SHAP)
  - `test_phase7_risk_backtest.py` (1 test: VaR/CVaR risk & Backtest engine)
  - `test_phase8_e2e_api.py` (1 test: Complete end-to-end API pipeline)

---

## 7. Remaining Tasks for Phases 9 – 12

1. **Phase 9 Final Polish:**
   - Complete end-to-end integration walkthrough across all 13 pages.
   - Verify loading, empty, and error handling states across all API-calling pages.
   - Check and streamline CORS and token authorization handling.

2. **Phase 10 — Comprehensive Testing:**
   - Add dedicated unit and integration tests covering:
     - Edge cases in data validation (e.g. non-monotonic dates, negative prices).
     - Strict execution of $t+1$ Open in backtesting with high slippage/fees.
     - SHAP explanations for edge cases (e.g. missing options features).
     - Security tests (rate limiting, unauthenticated route protection, SQL injection prevention).
     - Frontend component tests for key pages (`MarketDataPage`, `StockAnalysisPage`, `BacktestingPage`).

3. **Phase 11 — Deployment Configuration:**
   - Create production-ready `render.yaml` or Dockerfile/build script for Render backend hosting.
   - Ensure Render uses Python 3.12, sets proper environment variables (`ENVIRONMENT=production`, `DATABASE_URL` for PostgreSQL), runs Alembic migrations on startup, and configures production CORS.
   - Configure Netlify build settings (`netlify.toml` verified, production API URL environment binding).

4. **Phase 12 — Final Verification & Documentation:**
   - Update comprehensive technical documentation:
     - `README.md`
     - `documentation/architecture.md`
     - `documentation/api.md`
     - `documentation/deployment.md`
     - `documentation/testing.md`
     - `documentation/model_card.md`
   - Run end-to-end user journey verification with sample data.
