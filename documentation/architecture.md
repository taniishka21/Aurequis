# AUREQIS — System Architecture & Implementation Plan

## 1. Overview
**AUREQIS** (*Explainable Machine Learning for Equity and Options Market Research*) is an academic EDI research prototype developed at **Vishwakarma Institute of Technology, Pune**, in collaboration with **Chatake Innoworks Pvt. Ltd. (CodeSmith Division)**.

> **Core Research Question**
> *"How can an explainable ML pipeline use historical equity and options features to rank research scenarios while making model risk, uncertainty, and backtest limitations visible?"*

**Important Boundaries**
- Research prototype only — not an automated trading platform.
- Never connects to live brokers or executes real-money orders.
- Never fabricates market data or silently imputes missing prices.
- Clearly distinguishes calibrated vs uncalibrated probabilities, sample vs user-uploaded data, and historical simulation vs live outcomes.

## 2. High-Level System Architecture

```
+-------------------------------------------------------------------+
|                   Frontend (React + Vite + TS)                    |
|  Tailwind CSS Dark Terminal UI | Recharts | Axios | React Router  |
+---------------------------------+---------------------------------+
                                  | HTTPS REST / JSON (CORS-gated)
+---------------------------------v---------------------------------+
|                    Backend API (FastAPI + Uvicorn)                |
|  Auth/JWT | Rate Limiting | Pydantic Schemas | Audit Middleware   |
+--------+----------------+-----------------+-----------------------+
         |                |                 |
+--------v-------+ +------v--------+ +------v-----------------------+
| Data Ingestion | | ML & XAI Core | | Risk, Backtest & Paper Sim   |
| - CSV Parser   | | - Features    | | - 0-100 Risk Composite       |
| - Validation   | | - Baseline    | | - VaR / CVaR / Drawdown      |
| - Provenance   | | - XGBoost     | | - Event Backtest (Costs+Slip)|
| - Clean Export | | - PyTorch LSTM| | - Virtual Portfolio Ledger   |
|                | | - SHAP Engine | |                              |
+--------+-------+ +------+--------+ +------+-----------------------+
         |                |                 |
+--------v----------------v-----------------v-----------------------+
|          PostgreSQL Database (SQLAlchemy 2.0 + Alembic)           |
|  Users | Datasets (CSV Blobs) | Validation | Features | Models    |
|  Predictions | SHAP | Risk | Backtests | Paper Trades | AuditLogs |
+-------------------------------------------------------------------+
```

## 3. Persistence Strategy (Stateless Cloud Friendly)
To avoid ephemeral container storage loss on Render, both validated CSV payloads (`raw_csv_text`, `cleaned_csv_text`) and trained model artifacts (`artifact_blob`) are persisted directly inside PostgreSQL alongside metadata, SHA-256 hashes, and version identifiers.

## 4. Phased Implementation Plan
1. **Phase 1**: Project scaffolding, Python venv, FastAPI app, SQLAlchemy models, Alembic migrations, Vite+React+Tailwind setup.
2. **Phase 2**: Dark financial terminal design system, Landing page, Login/Register, persistent sidebar/topbar layout, dashboard shell.
3. **Phase 3**: CSV market data ingestion (OHLCV & Options), strict validation reports, cleaned dataset download, sample datasets.
4. **Phase 4**: Point-in-time feature engineering engine with zero leakage, warm-up handling, and feature versioning.
5. **Phase 5**: Rule-Based Baseline, XGBoost classifier, and optional PyTorch LSTM sequential model with minimum-data guards.
6. **Phase 6**: Chronological walk-forward evaluation, SHAP TreeExplainer + honest model-specific fallbacks, uncertainty & OOD checks.
7. **Phase 7**: Risk analytics (0–100 composite, VaR/CVaR, Sharpe/Sortino, drawdown) and chronological historical backtester with transaction costs & slippage.
8. **Phase 8**: Paper trading simulator, model registry / model cards, and audit log tracking.
9. **Phase 9**: Full frontend-backend integration with loading, empty, error, and provenance states.
10. **Phase 10**: Comprehensive Pytest + Vitest + integration test suites and security hardening.
11. **Phase 11**: Netlify (`netlify.toml`) & Render (`Dockerfile` / `render.yaml`) deployment configuration and verification.
12. **Phase 12**: End-to-end verification and final documentation suite.
