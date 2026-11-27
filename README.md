# AUREQIS

> **Explainable Machine Learning for Equity and Options Market Research**  
> Academic & Quantitative Engineering Prototype  
> Developed jointly by **Vishwakarma Institute of Technology (VIT Pune)** & **Chatake Innoworks Pvt. Ltd. (CodeSmith Division)**

---

## Overview

AUREQIS is an institutional-grade quantitative research platform that demonstrates how machine learning models (XGBoost, LSTM, and Baseline technical rules) can be applied to equity and options market data **without lookahead bias, data leakage, or black-box opacity**.

### Core Capabilities

- **Zero Temporal Leakage:** Strict chronological Train / Validation / Test partitions and anchored expanding walk-forward validation.
- **Point-in-Time Feature Pipeline:** 28 engineered features (Momentum, Volatility, Moving Averages, Volume Dynamics, Options Implied Volatility & Skew).
- **Exact & Truthful Explainability:** TreeSHAP waterfall attributions, global feature importance rankings, and plain-language research synthesis.
- **Realistic Backtesting Engine:** Execution simulated strictly at $t+1$ Open with explicit transaction costs (bps) and slippage (bps) versus Buy & Hold.
- **Risk Analytics:** Historical Value at Risk (VaR 95%), Conditional VaR (CVaR 95%), Maximum Drawdown, Sharpe, and Sortino ratios.
- **Virtual Paper Trading:** Multi-asset virtual position ledger with simulated execution, PnL tracking, and cash management.
- **Audit Logging:** Immutable provenance trail of all data uploads, model trainings, analyses, and virtual transactions.

---

## Architecture & Technology Stack

- **Backend:** FastAPI, Python 3.12, SQLAlchemy 2.0, Alembic, SQLite (dev) / PostgreSQL (production), Scikit-Learn, XGBoost, PyTorch, SHAP.
- **Frontend:** React 18, TypeScript, Tailwind CSS, Recharts, Lucide Icons, Vite.
- **Deployment:** Netlify (Frontend SPA) + Render (Backend Web Service + Managed PostgreSQL).

---

## Quickstart Guide

### 1. Backend Setup
```bash
cd backend
python -m venv .venv
# On Windows:
.venv\Scripts\activate
# On Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```
API Documentation will be available at `http://localhost:8000/docs`.

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## Running the Test Suite

### Backend (Pytest)
```bash
cd backend
.venv\Scripts\python.exe -m pytest -v
```
*(All 12 backend unit and integration test suites pass.)*

### Frontend (Vitest)
```bash
cd frontend
npm test
```
*(All frontend tests pass.)*

### Frontend Production Build
```bash
cd frontend
npm run build
```

---

## Academic & Regulatory Disclaimer

AUREQIS is an educational and academic research tool. All inferences, model predictions, backtest results, and simulated paper trades are statistical hypotheses derived from historical data. They do not constitute financial, investment, legal, or tax advice. No real capital or live brokerage accounts are connected.
