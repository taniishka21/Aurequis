# AUREQIS — Architecture & System Design

**Project Title:** AUREQIS: Explainable Machine Learning for Equity and Options Market Research  
**Partners:** Vishwakarma Institute of Technology (VIT Pune) & Chatake Innoworks Pvt. Ltd. (CodeSmith Division)  
**Standard:** Institutional Academic & Algorithmic Research Prototype  

---

## 1. System Topology & Tier Decomposition

AUREQIS is structured into decoupled, independently deployable tiers:

```
+-------------------------------------------------------------+
|                      Client Web Browser                      |
|             (React 18, TypeScript, Recharts, Tailwind)      |
+-------------------------------------------------------------+
                               |
                        HTTPS / JSON API
                               |
                               v
+-------------------------------------------------------------+
|                 FastAPI Application Tier                    |
|   - Sliding Window IP Rate Limiter                          |
|   - Bearer JWT Authentication (HS256)                       |
|   - Strict CORS & Security Headers                          |
|   - Domain Endpoints:                                       |
|     /api/auth, /api/data, /api/models, /api/analysis,        |
|     /api/risk, /api/backtest, /api/paper, /api/audit        |
+-------------------------------------------------------------+
          |                                      |
          v                                      v
+-----------------------+              +-----------------------+
|  Relational Storage   |              | ML & Analytics Engine |
|  SQLAlchemy 2.0 ORM   |              | - Feature Engineering |
|  Alembic Migrations   |              | - Baseline / XGB / LSTM|
|  SQLite (Dev) /       |              | - TreeSHAP & Explainer|
|  PostgreSQL (Prod)    |              | - Risk & Backtest     |
+-----------------------+              +-----------------------+
```

---

## 2. Core Methodological Constraints (Zero Leakage Doctrine)

1. **Chronological Splitting Only:**
   - Conventional random train-test splitting (e.g. `train_test_split(shuffle=True)`) creates lookahead bias and autocorrelation leakage in non-stationary financial time series.
   - AUREQIS partitions series chronologically:
     - **Training Window:** Oldest 60% of observations.
     - **Validation Window:** Next 20% of observations (used for hyperparameter tuning and early stopping).
     - **Test Window:** Final 20% unseen observations.

2. **Strict Point-in-Time Lagged Features:**
   - Every predictive feature computed for day $t$ uses market information available strictly up to and including $Close_t$.
   - Target labels represent future forward return $R_{t+1}$:
     $$\text{Target}_t = \text{sign}\left(\frac{\text{Close}_{t+1}}{\text{Close}_t} - 1.0\right)$$
   - Features never include contemporaneously sampled future closes or forward dividends.

3. **Execution Realism ($t+1$ Open Fill):**
   - Signal generated at $Close_t$ is executed strictly at $Open_{t+1}$.
   - Transaction costs (in basis points) and slippage penalties (in basis points) are deducted from cash balance on every trade.

4. **Transparent Explainability & Uncertainty:**
   - Every inference must provide feature attributions (TreeSHAP for XGBoost, KernelSHAP/Linear attribution for rule-based models).
   - Shannon entropy uncertainty score:
     $$U(x) = -\sum_{c \in C} P(y=c|x) \log_2 P(y=c|x)$$
   - Out-of-Distribution (OOD) distance metric based on Mahalanobis distance in PCA feature space.
