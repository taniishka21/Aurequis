# AUREQIS — Testing & Quality Assurance Documentation

## 1. Test Architecture

The testing framework guarantees institutional academic reliability, zero temporal leakage, and strict security across both backend and frontend layers.

### Test Matrix

| Layer | Runner | Test Files | Coverage Areas |
|---|---|---|---|
| **Backend** | Pytest 8.3.4 | `tests/test_phase1_auth_health.py` | Health diagnostics, registration, JWT authentication |
| **Backend** | Pytest 8.3.4 | `tests/test_phase3_data.py` | CSV schema parsing, anomaly checks, sample generator |
| **Backend** | Pytest 8.3.4 | `tests/test_phase4_features.py` | 28 point-in-time features, lookahead prevention |
| **Backend** | Pytest 8.3.4 | `tests/test_phase5_6_ml_shap.py` | Chronological split, XGBoost/LSTM training, TreeSHAP |
| **Backend** | Pytest 8.3.4 | `tests/test_phase7_risk_backtest.py` | VaR/CVaR, Max Drawdown, $t+1$ Open backtest execution |
| **Backend** | Pytest 8.3.4 | `tests/test_phase8_e2e_api.py` | Full multi-stage research workflow via HTTP endpoints |
| **Backend** | Pytest 8.3.4 | `tests/test_phase10_comprehensive.py` | Unauthenticated route protection, cost & slippage degradation, paper orders |
| **Frontend** | Vitest 2.1.9 | `tests/phase2.test.tsx` | Landing page disclosures, auth form client-side validation |
| **Frontend** | Vitest 2.1.9 | `tests/phase10.test.tsx` | Settings parameter persistence, dashboard empty states |

---

## 2. Executing Test Suites

### Running Backend Tests
```bash
cd backend
.venv\Scripts\python.exe -m pytest -v
```
All 12 backend test cases execute in ~23 seconds and pass with 100% success rate.

### Running Frontend Tests
```bash
cd frontend
npm test
```
All 4 frontend component tests execute and pass with 100% success rate.

### Type-Check & Production Build
```bash
cd frontend
npm run build
```
Executes `tsc -b && vite build` verifying zero TypeScript type errors.
