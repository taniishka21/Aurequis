import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  BrainCircuit,
  Database,
  History,
  Lock,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react';
import { apiClient } from '../services/api';
import type { HealthResponse } from '../types/api';
import { Badge, Card, DisclaimerBanner } from '../components/ui';

export const LandingPage: React.FC = () => {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiClient
      .get<HealthResponse>('/api/health')
      .then((res) => {
        if (active) setHealth(res.data);
      })
      .catch(() => {
        if (active) setHealthError('Backend API unreachable');
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="min-h-screen bg-[#070B12] text-slate-100">
      <header className="border-b border-slate-800/80 bg-[#0A0F18]">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded border border-emerald-500/40 bg-emerald-500/10">
              <Activity className="h-5 w-5 text-emerald-400" />
            </div>
            <div>
              <div className="text-base font-bold tracking-widest text-white">AUREQIS</div>
              <div className="text-[11px] text-slate-400">
                Explainable ML for Equity &amp; Options Research
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {health ? (
              <Badge variant="positive">API ONLINE • {health.database.dialect.toUpperCase()}</Badge>
            ) : healthError ? (
              <Badge variant="warning">API STANDBY</Badge>
            ) : (
              <Badge variant="neutral">CHECKING API</Badge>
            )}
            <Link
              to="/auth"
              className="rounded border border-slate-700 bg-slate-800/80 px-3.5 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700"
            >
              Sign In
            </Link>
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-1.5 rounded border border-emerald-500/50 bg-emerald-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-emerald-500"
            >
              Open Terminal
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-8 px-6 py-10">
        <DisclaimerBanner />

        <section className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-7">
            <Badge variant="info">
              VIT Pune EDI Project • Chatake Innoworks Pvt. Ltd. (CodeSmith Division)
            </Badge>
            <h1 className="text-3xl font-bold tracking-tight text-white sm:text-4xl">
              Institutional-Grade Explainable Quantitative Research Terminal
            </h1>
            <p className="text-sm leading-relaxed text-slate-300">
              AUREQIS treats every machine learning signal as a testable{' '}
              <span className="text-emerald-400">research hypothesis</span> rather than a guaranteed
              outcome. Inspect raw market data integrity, prevent future leakage, compare
              chronological models, audit SHAP attributions, quantify risk, and simulate historical
              execution with realistic transaction costs.
            </p>

            <div className="rounded-md border border-slate-800 bg-[#0C121D] p-4">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Core Research Question
              </div>
              <p className="mt-1.5 font-mono text-xs leading-relaxed text-emerald-300">
                &ldquo;How can an explainable ML pipeline use historical equity and options features
                to rank research scenarios while making model risk, uncertainty, and backtest
                limitations visible?&rdquo;
              </p>
            </div>

            <div className="flex flex-wrap gap-3 pt-1">
              <Link
                to="/auth"
                className="inline-flex items-center gap-2 rounded border border-emerald-500/50 bg-emerald-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-emerald-500"
              >
                <Lock className="h-3.5 w-3.5" />
                Register / Sign In to Workspace
              </Link>
              <Link
                to="/data"
                className="inline-flex items-center gap-2 rounded border border-slate-700 bg-slate-800/80 px-4 py-2.5 text-xs font-semibold text-slate-200 hover:bg-slate-700"
              >
                <Database className="h-3.5 w-3.5" />
                Explore Market Data Pipeline
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5">
            <Card
              title="Research Safeguards &amp; Guarantees"
              subtitle="Strict methodological constraints enforced across every module"
            >
              <ul className="space-y-3 text-xs text-slate-300">
                <li className="flex items-start gap-2.5">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-400" />
                  <span>
                    <strong>Zero Silent Imputation:</strong> Missing prices, OHLC mismatches, and
                    duplicates are flagged in validation reports before ingestion.
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-400" />
                  <span>
                    <strong>Chronological Discipline:</strong> Walk-forward splits only—never random
                    shuffling or test-set leakage.
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-400" />
                  <span>
                    <strong>Honest Uncertainty:</strong> Calibration status, sample sufficiency, and
                    out-of-distribution warnings are explicitly surfaced.
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-red-400" />
                  <span>
                    <strong>No Live Brokerage Execution:</strong> Backtesting and paper trading are
                    strictly historical/virtual simulations.
                  </span>
                </li>
              </ul>
            </Card>
          </div>
        </section>

        <section className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          <Card title="Data &amp; Leakage Guard">
            <Database className="mb-2 h-5 w-5 text-blue-400" />
            <p className="text-xs text-slate-400">
              OHLCV and options chain CSV validation, missing trading-day checks, and point-in-time
              feature computation.
            </p>
          </Card>
          <Card title="Multi-Model Suite">
            <TrendingUp className="mb-2 h-5 w-5 text-emerald-400" />
            <p className="text-xs text-slate-400">
              Rule-Based Baseline, XGBoost Classifier, and optional PyTorch LSTM with strict
              dataset-size guards.
            </p>
          </Card>
          <Card title="SHAP Explainability">
            <BrainCircuit className="mb-2 h-5 w-5 text-amber-400" />
            <p className="text-xs text-slate-400">
              TreeSHAP waterfall decomposition, supporting vs opposing factors, and plain-language
              research rationales.
            </p>
          </Card>
          <Card title="Risk &amp; Backtesting">
            <div className="mb-2 flex items-center gap-2">
              <ShieldAlert className="h-5 w-5 text-red-400" />
              <History className="h-5 w-5 text-slate-400" />
            </div>
            <p className="text-xs text-slate-400">
              0–100 composite risk scoring, Historical VaR/CVaR, and t+1 execution backtests with
              transaction costs and slippage.
            </p>
          </Card>
        </section>
      </main>
    </div>
  );
};
