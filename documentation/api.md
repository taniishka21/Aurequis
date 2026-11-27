# AUREQIS — Comprehensive REST API Specification

**Base URL:**
- Local Development: `http://localhost:8000`
- Production (Render): `https://aureqis-backend.onrender.com`

---

## 1. Authentication & System Diagnostics

### `GET /api/health`
Returns system status and database connectivity.
- **Auth:** None
- **Response:**
  ```json
  {
    "status": "healthy",
    "service": "AUREQIS",
    "version": "1.0.0",
    "environment": "development",
    "database": { "connected": true, "dialect": "sqlite" },
    "disclaimer": "Academic EDI Prototype...",
    "timestamp": "2026-11-27T10:00:00Z"
  }
  ```

### `POST /api/auth/register`
Register new researcher account.
- **Body:**
  ```json
  {
    "email": "user@vit.edu",
    "full_name": "Quant Researcher",
    "password": "Password123!",
    "organization": "VIT Pune"
  }
  ```

### `POST /api/auth/login`
Authenticate with email and password.
- **Body:**
  ```json
  {
    "email": "user@vit.edu",
    "password": "Password123!"
  }
  ```
- **Response:**
  ```json
  {
    "access_token": "eyJhbG...",
    "token_type": "bearer",
    "user": { "id": 1, "email": "user@vit.edu", "full_name": "Quant Researcher" }
  }
  ```

---

## 2. Market Data & Features

### `POST /api/data/validate`
Validate CSV without storing in database (`multipart/form-data`).

### `POST /api/data/upload`
Upload, validate, and persist market dataset (`multipart/form-data`).

### `POST /api/data/load-sample`
Ingest the pre-packaged 2-year TECH_ALPHA historical equity and options dataset.

### `GET /api/data/datasets`
List all ingested datasets.

### `GET /api/data/datasets/{id}`
Retrieve dataset metadata, validation summary, and preview rows.

### `GET /api/data/datasets/{id}/download`
Download cleaned CSV representation.

### `GET /api/data/features/catalog`
Retrieve documentation for the 28 point-in-time features.

### `POST /api/data/datasets/{id}/features`
Compute point-in-time features and verify zero leakage.

---

## 3. Models & Evaluation

### `POST /api/models/train`
Train models chronologically.
- **Body:**
  ```json
  {
    "dataset_id": 1,
    "symbol": "TECH_ALPHA",
    "model_types": ["rule_based", "xgboost", "lstm"]
  }
  ```

### `GET /api/models`
List registered models with performance metrics.

### `GET /api/models/compare`
Retrieve side-by-side comparison matrix across models.

### `POST /api/models/{id}/activate`
Set active model for real-time inference.

---

## 4. Analysis, Explainability, Risk & Backtesting

### `POST /api/analysis/run`
Run inference on historical bar and compute SHAP attributions.
- **Body:**
  ```json
  {
    "dataset_id": 1,
    "symbol": "TECH_ALPHA",
    "model_id": 2,
    "as_of_date": "2024-06-15"
  }
  ```

### `GET /api/analysis/{prediction_id}/explanation`
Retrieve full SHAP waterfall values, base value, and natural language summary.

### `POST /api/risk/analyze`
Calculate historical VaR, CVaR, Sharpe, Sortino, and Drawdown.

### `POST /api/backtest/run`
Execute $t+1$ Open simulation with transaction costs and slippage.

### `GET /api/paper/portfolio`
Retrieve paper trading portfolio, cash, positions, and equity history.

### `POST /api/paper/orders`
Place simulated market order.

### `POST /api/paper/reset`
Reset paper account balance to initial capital ($100,000).

### `GET /api/audit/logs`
Query immutable system event log.
