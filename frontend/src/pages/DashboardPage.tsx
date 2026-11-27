import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Badge,
  Card,
  DisclaimerBanner,
  EmptyState,
  ErrorBanner,
  LoadingState,
  MetricTile,
  SampleDataBanner,
  SignalBadge,
} from '../components/ui';
import { useResearch } from '../hooks/useResearch';
import { apiClient } from '../services/api';
import type { DatasetSummary } from '../types/api';

interface DashboardOverview {
  dataset_count: number;
  model_count: number;
  active_model: {
    id: number;
    name: string;
    model_type: string;
    version: string;
    calibration_status: string;
  } | null;
  latest_prediction: {
    id: number;
    symbol: string;
    prediction_date: string;
    signal_label: string;
    predicted_probability: number | null;
    calibrated_probability: number | null;
    uncertainty_score: number;
    calibration_status: string;
    data_coverage_pct: number;
    ood_warning: boolean;
  } | null;
  latest_risk: {
    risk_score: number;
    risk_category: string;
    annualized_volatility: number;
    max_drawdown: number;
    data_coverage_pct: number;
  } | null;
  recent_analyses: Array<{
    id: number;
    symbol: string;
    prediction_date: string;
    signal_label: string;
    predicted_probability: number | null;
    uncertainty_score: number;
    created_at: string;
  }>;
}

export const DashboardPage: React.FC = () => {
  const { selectedDataset, setSelectedDataset, selectedSymbol } = useResearch();
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [overview, setOverview] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const dsRes = await apiClient.get<DatasetSummary[]>('/api/data/datasets');
        if (!active) return;
        setDatasets(dsRes.data);
        if (!selectedDataset && dsRes.data.length > 0) {
          setSelectedDataset(dsRes.data[0]);
        }
        const ovRes = await apiClient.get<DashboardOverview>('/api/analysis/overview', {
          params: {
            dataset_id: selectedDataset?.id ?? dsRes.data[0]?.id,
            symbol: selectedSymbol || dsRes.data[0]?.symbol,
          },
        });
        if (active) setOverview(ovRes.data);
      } catch (err) {
        // Endpoint /api/analysis/overview will be populated in Phase 6; handle cleanly if not yet seeded
        if (active) setError(err instanceof Error ? err.message : 'Unable to load overview.');
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, [selectedDataset?.id, selectedSymbol]);

  const activeDs = selectedDataset || datasets[0] || null;
  const pred = overview?.latest_prediction;
  const risk = overview?.latest_risk;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-white">Main Research Dashboard</h1>
          <p className="text-xs text-slate-400">
            Consolidated quantitative signal, uncertainty, risk telemetry, and provenance status.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/data"
            className="rounded border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
          >
            Manage Datasets
          </Link>
          <Link
            to="/analysis"
            className="rounded border border-emerald-500/50 bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500"
          >
            Run Stock Analysis
          </Link>
        </div>
      </div>

      <DisclaimerBanner />
      {activeDs?.is_sample && <SampleDataBanner source={activeDs.source} />}
      {error && <ErrorBanner message={error} />}

      {loading ? (
        <LoadingState message="Synchronizing research workspace telemetry..." />
      ) : !activeDs ? (
        <EmptyState
          title="No Validated Market Dataset Loaded"
          description="Ingest an equity OHLCV CSV or load the documented sample dataset in Market Data Explorer to begin feature engineering, ML training, and risk analysis."
          action={
            <Link
              to="/data"
              className="rounded border border-emerald-500/50 bg-emerald-600 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-500"
            >
              Open Market Data Explorer
            </Link>
          }
        />
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <MetricTile
              label="Selected Symbol"
              value={selectedSymbol || activeDs.symbol}
              hint={`Dataset v${activeDs.version}`}
              tone="info"
            />
            <MetricTile
              label="Latest Data Date"
              value={activeDs.end_date || 'N/A'}
              hint={`${activeDs.row_count} validated rows`}
            />
            <MetricTile
              label="Research Signal"
              value={pred ? pred.signal_label : 'NO RUN YET'}
              hint={
                pred?.predicted_probability != null
                  ? `Raw Prob: ${(pred.predicted_probability * 100).toFixed(1)}%`
                  : 'Run analysis to generate signal'
              }
              tone={
                pred?.signal_label === 'POSITIVE'
                  ? 'positive'
                  : pred?.signal_label === 'NEGATIVE'
                    ? 'negative'
                    : 'warning'
              }
            />
            <MetricTile
              label="Model Uncertainty"
              value={pred ? `${(pred.uncertainty_score * 100).toFixed(1)}%` : 'N/A'}
              hint={pred ? `Status: ${pred.calibration_status}` : 'Awaiting prediction'}
              tone={pred && pred.uncertainty_score > 0.5 ? 'warning' : 'neutral'}
            />
            <MetricTile
              label="Risk Score (0–100)"
              value={risk ? `${risk.risk_score.toFixed(1)}` : 'N/A'}
              hint={risk ? `Category: ${risk.risk_category}` : 'Run risk analytics'}
              tone={
                risk && risk.risk_score >= 65
                  ? 'negative'
                  : risk && risk.risk_score >= 40
                    ? 'warning'
                    : 'positive'
              }
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <MetricTile
              label="Annualized Volatility"
              value={risk ? `${(risk.annualized_volatility * 100).toFixed(2)}%` : 'N/A'}
              hint="252-day annualization"
            />
            <MetricTile
              label="Maximum Drawdown"
              value={risk ? `${(risk.max_drawdown * 100).toFixed(2)}%` : 'N/A'}
              hint="Peak-to-trough historical"
              tone="negative"
            />
            <MetricTile
              label="Data Coverage"
              value={
                pred
                  ? `${pred.data_coverage_pct.toFixed(1)}%`
                  : risk
                    ? `${risk.data_coverage_pct.toFixed(1)}%`
                    : `${activeDs.schema_valid ? 'Validated' : 'Unvalidated'}`
              }
              hint={`${activeDs.start_date || '?'} → ${activeDs.end_date || '?'}`}
            />
            <MetricTile
              label="Model Status"
              value={overview?.active_model ? overview.active_model.model_type.toUpperCase() : 'UNTRAINED'}
              hint={
                overview?.active_model
                  ? `${overview.active_model.version} • ${overview.active_model.calibration_status}`
                  : 'Train models in Model Comparison'
              }
            />
          </div>

          <Card
            title="Recent Analysis History"
            subtitle="Chronologically logged research signals with probability and uncertainty metadata"
          >
            {!overview?.recent_analyses?.length ? (
              <p className="text-xs text-slate-400">
                No predictions generated yet for this dataset. Navigate to{' '}
                <Link to="/analysis" className="text-emerald-400 underline">
                  Stock Analysis
                </Link>{' '}
                to run a research evaluation.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
                    <tr>
                      <th className="py-2 pr-4">Symbol</th>
                      <th className="py-2 pr-4">As-Of Date</th>
                      <th className="py-2 pr-4">Signal</th>
                      <th className="py-2 pr-4">Probability</th>
                      <th className="py-2 pr-4">Uncertainty</th>
                      <th className="py-2">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {overview.recent_analyses.map((item) => (
                      <tr key={item.id}>
                        <td className="py-2.5 pr-4 font-mono font-medium text-slate-200">
                          {item.symbol}
                        </td>
                        <td className="py-2.5 pr-4 font-mono text-slate-400">
                          {item.prediction_date}
                        </td>
                        <td className="py-2.5 pr-4">
                          <SignalBadge signal={item.signal_label} />
                        </td>
                        <td className="py-2.5 pr-4 font-mono text-slate-200">
                          {item.predicted_probability != null
                            ? `${(item.predicted_probability * 100).toFixed(1)}%`
                            : 'N/A'}
                        </td>
                        <td className="py-2.5 pr-4 font-mono text-slate-300">
                          <Badge variant={item.uncertainty_score > 0.5 ? 'warning' : 'neutral'}>
                            {(item.uncertainty_score * 100).toFixed(1)}%
                          </Badge>
                        </td>
                        <td className="py-2.5">
                          <Link
                            to={`/explainability?predictionId=${item.id}`}
                            className="text-emerald-400 hover:underline"
                          >
                            Inspect SHAP
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
};
