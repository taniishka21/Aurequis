import React, { useEffect, useState } from 'react';
import { ShieldAlert } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  MetricTile,
  SampleDataBanner,
} from '../components/ui';
import { DrawdownChart, VolatilityTrendChart } from '../charts/FinancialCharts';
import { useResearch } from '../hooks/useResearch';
import { apiClient } from '../services/api';
import type { DatasetSummary } from '../types/api';

interface RiskResult {
  id: number;
  symbol: string;
  as_of_date: string;
  risk_score: number;
  risk_category: string;
  annualized_volatility: number;
  max_drawdown: number;
  downside_deviation: number;
  sharpe_ratio: number | null;
  sortino_ratio: number | null;
  var_95_historical: number;
  cvar_95: number;
  data_coverage_pct: number;
  methodology_json: {
    var_methodology: string;
    cvar_methodology: string;
    limitation_notice: string;
  };
  contributors_json: Array<{
    factor: string;
    weight: number;
    raw_value: number;
    component_score: number;
    weighted_contribution: number;
  }>;
  volatility_trend_json: Array<{ date: string; annualized_vol: number }>;
  drawdown_series_json: Array<{ date: string; drawdown: number }>;
}

export const RiskAnalyticsPage: React.FC = () => {
  const { selectedDataset, setSelectedDataset, selectedSymbol, setSelectedSymbol, notify } =
    useResearch();
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [risk, setRisk] = useState<RiskResult | null>(null);
  const [rfRate, setRfRate] = useState('0.04');
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      try {
        const dsRes = await apiClient.get<DatasetSummary[]>('/api/data/datasets');
        setDatasets(dsRes.data);
        const ds = selectedDataset || dsRes.data[0] || null;
        if (ds) {
          if (!selectedDataset) setSelectedDataset(ds);
          try {
            const latest = await apiClient.get<RiskResult>('/api/risk/latest', {
              params: { dataset_id: ds.id, symbol: selectedSymbol || ds.symbol },
            });
            setRisk(latest.data);
          } catch {
            setRisk(null);
          }
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load risk data.');
      } finally {
        setLoading(false);
      }
    };
    init();
  }, [selectedDataset?.id, selectedSymbol]);

  const activeDs = selectedDataset || datasets[0] || null;

  const handleComputeRisk = async () => {
    if (!activeDs) return;
    setRunning(true);
    setError(null);
    try {
      const res = await apiClient.post<RiskResult>('/api/risk/analyze', {
        dataset_id: activeDs.id,
        symbol: selectedSymbol || activeDs.symbol,
        risk_free_rate_annual: Number(rfRate) || 0.04,
      });
      setRisk(res.data);
      notify('success', `Computed risk assessment (${res.data.risk_score}/100 - ${res.data.risk_category}).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Risk analysis failed.');
    } finally {
      setRunning(false);
    }
  };

  if (loading) return <LoadingState message="Loading risk analytics..." />;

  if (!activeDs) {
    return (
      <EmptyState
        title="No Dataset Selected"
        description="Upload or load a dataset in Market Data Explorer to compute historical risk analytics."
      />
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-white">Quantitative Risk Analytics</h1>
          <p className="text-xs text-slate-400">
            Transparent 0–100 historical risk composite, Historical VaR/CVaR, drawdown profile, and
            downside dispersion.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {activeDs.symbols_json.length > 1 && (
            <select
              value={selectedSymbol || activeDs.symbol}
              onChange={(e) => setSelectedSymbol(e.target.value)}
              className="rounded border border-slate-700 bg-[#070B12] px-2.5 py-1.5 text-xs text-slate-100"
            >
              {activeDs.symbols_json.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          )}
          <input
            type="number"
            step="0.01"
            min="0"
            max="0.2"
            value={rfRate}
            onChange={(e) => setRfRate(e.target.value)}
            aria-label="Annual Risk-Free Rate"
            className="w-24 rounded border border-slate-700 bg-[#070B12] px-2.5 py-1.5 font-mono text-xs text-slate-100"
          />
          <Button onClick={handleComputeRisk} loading={running}>
            <ShieldAlert className="h-3.5 w-3.5" />
            Compute Risk Metrics
          </Button>
        </div>
      </div>

      {activeDs.is_sample && <SampleDataBanner source={activeDs.source} />}
      {error && <ErrorBanner message={error} />}

      {!risk ? (
        <EmptyState
          title="No Risk Assessment Computed Yet"
          description="Click 'Compute Risk Metrics' above to evaluate volatility, drawdown, VaR/CVaR, and the 0–100 composite score."
        />
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <MetricTile
              label="Composite Risk Score"
              value={`${risk.risk_score.toFixed(1)} / 100`}
              hint={`Category: ${risk.risk_category}`}
              tone={
                risk.risk_score >= 65 ? 'negative' : risk.risk_score >= 40 ? 'warning' : 'positive'
              }
            />
            <MetricTile
              label="Annualized Volatility"
              value={`${(risk.annualized_volatility * 100).toFixed(2)}%`}
              hint={`Downside Dev: ${(risk.downside_deviation * 100).toFixed(2)}%`}
            />
            <MetricTile
              label="Max Drawdown"
              value={`${(risk.max_drawdown * 100).toFixed(2)}%`}
              hint={`Data coverage: ${risk.data_coverage_pct.toFixed(1)}%`}
              tone="negative"
            />
            <MetricTile
              label="1-Day 95% VaR / CVaR"
              value={`${(risk.var_95_historical * 100).toFixed(2)}% / ${(risk.cvar_95 * 100).toFixed(
                2
              )}%`}
              hint={`Sharpe: ${risk.sharpe_ratio ?? 'N/A'} | Sortino: ${risk.sortino_ratio ?? 'N/A'}`}
              tone="warning"
            />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card title="Historical Drawdown Trajectory" subtitle="Peak-to-trough underwater curve">
              <DrawdownChart data={risk.drawdown_series_json} height={220} />
            </Card>
            <Card title="20-Day Rolling Volatility Trend" subtitle="Annualized daily return std">
              <VolatilityTrendChart data={risk.volatility_trend_json} height={220} />
            </Card>
          </div>

          <Card
            title="Transparent Risk Score Weighting &amp; Methodology"
            subtitle={risk.methodology_json.limitation_notice}
          >
            <div className="grid gap-4 md:grid-cols-2">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
                  <tr>
                    <th className="py-1.5">Contributor</th>
                    <th className="py-1.5">Weight</th>
                    <th className="py-1.5">Observed</th>
                    <th className="py-1.5">Weighted Pts</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70 font-mono">
                  {risk.contributors_json.map((c) => (
                    <tr key={c.factor}>
                      <td className="py-2 font-sans text-slate-200">{c.factor}</td>
                      <td className="py-2">{(c.weight * 100).toFixed(0)}%</td>
                      <td className="py-2">{(c.raw_value * 100).toFixed(2)}%</td>
                      <td className="py-2 text-amber-400">{c.weighted_contribution.toFixed(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <div className="space-y-2 rounded border border-slate-800 bg-[#070B12] p-3 text-xs text-slate-300">
                <div>
                  <Badge variant="info">VaR Methodology</Badge>
                  <p className="mt-1 text-slate-400">{risk.methodology_json.var_methodology}</p>
                </div>
                <div>
                  <Badge variant="info">CVaR Methodology</Badge>
                  <p className="mt-1 text-slate-400">{risk.methodology_json.cvar_methodology}</p>
                </div>
              </div>
            </div>
          </Card>
        </>
      )}
    </div>
  );
};
