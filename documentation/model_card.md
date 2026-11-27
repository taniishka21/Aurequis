# AUREQIS — Quantitative Model Card & Explainability Disclosures

## 1. Model Overview

AUREQIS employs three complementary modeling approaches for quantitative research:

1. **Rule-Based Baseline (MA Cross + RSI Momentum):**
   - **Type:** Deterministic technical heuristic.
   - **Mechanism:** Computes SMA 20 vs SMA 50 crossover with 14-day RSI thresholding.
   - **Purpose:** Non-overfit benchmark anchor for all machine learning models.

2. **XGBoost Classifier (Gradient Boosted Decision Trees):**
   - **Type:** Multi-class tree ensemble.
   - **Objective:** `multi:softprob` ($num\_class=3$).
   - **Target Labels:**
     - `POSITIVE`: Forward 1-day return $> +0.25\%$.
     - `NEUTRAL`: $-0.25\% \le$ Forward 1-day return $\le +0.25\%$.
     - `NEGATIVE`: Forward 1-day return $< -0.25\%$.
   - **Calibration:** Temperature-scaled softmax probabilities.
   - **Explainability:** Fast exact Shapley value computation via TreeSHAP.

3. **LSTM Recurrent Sequence Model:**
   - **Type:** PyTorch sequence neural network (2 layers, hidden dimension 32, dropout 0.2).
   - **Input:** Temporal lookback window of 10 consecutive trading days across 28 normalized features.
   - **Out-of-Distribution (OOD):** Mahalanobis distance check in latent feature space triggers caution flag when market regimes diverge from training history.

---

## 2. Quantitative Performance & Walk-Forward Validation

- Models are trained strictly on chronologically prior data ($T_{train} \in [0, 0.6T]$) and tested on unseen future periods ($T_{test} \in [0.8T, T]$).
- Expanding walk-forward validation ($k=3$ or $k=5$) evaluates temporal stability and parameter decay across rolling market regimes.
- Metrics evaluated:
  - Multi-class Accuracy
  - Macro F1-Score
  - Logarithmic Loss
  - Area Under the ROC Curve (One-vs-Rest)

---

## 3. Disclaimers & Institutional Limitations

1. **Non-Stationarity & Regime Shifts:**
   - Market dynamics exhibit structural breaks (e.g. macro rate changes, liquidity crises). Past statistical patterns may not persist.
2. **Execution Costs & Market Impact:**
   - Backtesting models fixed basis-point costs and slippage; large real-world orders would incur non-linear square-root law market impact.
3. **No Direct Trading Advice:**
   - AUREQIS is strictly an academic research prototype developed by Vishwakarma Institute of Technology (VIT Pune) and Chatake Innoworks Pvt. Ltd. It is not financial or investment advice.
