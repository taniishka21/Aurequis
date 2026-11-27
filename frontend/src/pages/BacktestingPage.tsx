import React, { useEffect, useState } from 'react';
import { History } from 'lucide-react';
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
import { DrawdownChart, EquityComparisonChart } from '../charts/FinancialCharts';
import { useResearch } from '../hooks/useResearch';
import { apiClient } from '../services/api';
import type { DatasetSummary } from '../types/api';

interface BacktestResult {
  id: number;
  symbol: string;
  strategy_name: string;
  start_date: string;
  end_date: string;
  initial_capital: number;
  final_capital: number;
  transaction_cost_bps: number;
  slippage_bps: number;
  position_size_pct: number;
  metrics: {
    total_return: number;
    annualized_return: number | null;
    benchmark_total_return: number;
    excess_return: number;
    max_drawdown: number;
    sharpe_ratio: number | null;
    num_trades: number;
    win_rate: number | null;
    total_transaction_costs: number;
    total_slippage_impact: number;
  };
  equity_curve: Array<{ date: string; strategy_equity: number; benchmark_equity: number }>;
  drawdown_curve: Array<{ date: string; drawdown: number }>;
  trades: Array<{
    date: string;
    side: string;
    shares: number;
    exec_price: number;
    fee: number;
    slippage_cost: number;
    realized_pnl: number | null;
  }>;
  disclaimer: string;
}

export const BacktestingPage: React.FC = () => {
  const {
    selectedDataset,
    setSelectedDataset,
    selectedSymbol,
    setSelectedSymbol,
    defaultCostsBps,
    defaultSlippageBps,
    notify,
  } = useResearch();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [models, setModels] = useState<Array<{ id: number; name: string; model_type: string }>>([]);
  const [modelId, setModelId] = useState<string>('');
  const [initialCapital, setInitialCapital] = useState('100000');
  const [costBps, setCostBps] = useState(String(defaultCostsBps));
  const [slippageBps, setSlippageBps] = useState(String(defaultSlippageBps));
  const [positionPct, setPositionPct] = useState('100');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [result, setResult] = useState<BacktestResult | null>(null);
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
          const mRes = await apiClient.get<Array<{ id: number; name: string; model_type: string }>>(
            '/api/models',
            { params: { dataset_id: ds.id, symbol: selectedSymbol || ds.symbol } }
          );
          setModels(mRes.data);
          setModelId(mRes.data[0] ? String(mRes.data[0].id) : '');
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load backtest context.');
      } finally {
        setLoading(false);
      }
    };
    init();
  }, [selectedDataset?.id, selectedSymbol]);

  const activeDs = selectedDataset || datasets[0] || null;

  const handleRunBacktest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeDs) return;
    setRunning(true);
    setError(null);
    try {
      const res = await apiClient.post<BacktestResult>('/api/backtest/run', {
        dataset_id: activeDs.id,
        symbol: selectedSymbol || activeDs.symbol,
        model_id: modelId ? Number(modelId) : undefined,
        strategy_name: modelId ? 'Model Signal Long / Cash (t+1 Open)' : 'Rule-Based Long / Cash (t+1 Open)',
        start_date: startDate || undefined,
        end_date: endDate || undefined,
        initial_capital: Number(initialCapital) || 100000,
        transaction_cost_bps: Number(costBps) || 0,
        slippage_bps: Number(slippageBps) || 0,
        position_size_pct: Math.min(1, Math.max(0.05, Number(positionPct) / 100)),
      });
      setResult(res.data);
      notify('success', 'Historical simulation completed chronologically.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Backtest execution failed.');
    } finally {
      setRunning(false);
    }
  };

  if (loading) return <LoadingState message="Initializing backtest engine..." />;

  if (!activeDs) {
    return (
      <EmptyState
        title="No Dataset Available"
        description="Load or upload a historical OHLCV dataset in Market Data Explorer before simulating."
      />
    );
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-semibold text-white">Historical Strategy Backtesting</h1>
        <p className="text-xs text-slate-400">
          Chronological t+1 Open execution with explicit transaction costs, slippage, and Buy &amp;
          Hold benchmark comparison.
        </p>
      </div>

      {activeDs.is_sample && <SampleDataBanner source={activeDs.source} />}
      {error && <ErrorBanner message={error} />}

      <Card title="Simulation Parameters">
        <form onSubmit={handleRunBacktest} className="grid gap-3 md:grid-cols-4">
          <div>
            <label className="mb-1 block text-xs text-slate-400">Symbol</label>
            <select
              value={selectedSymbol || activeDs.symbol}
              onChange={(e) => setSelectedSymbol(e.target.value)}
              className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 text-xs text-slate-100"
            >
              {activeDs.symbols_json.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">Signal Model</label>
            <select
              value={modelId}
              onChange={(e) => setModelId(e.target.value)}
              className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 text-xs text-slate-100"
            >
              <option value="">Built-in Rule Baseline</option>
              {models.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">Starting Capital ($)</label>
            <input
              type="number"
              min="1000"
              value={initialCapital}
              onChange={(e) => setInitialCapital(e.target.value)}
              className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 font-mono text-xs text-slate-100"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">Position Size (%)</label>
            <input
              type="number"
              min="5"
              max="100"
              value={positionPct}
              onChange={(e) => setPositionPct(e.target.value)}
              className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 font-mono text-xs text-slate-100"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">Transaction Cost (bps)</label>
            <input
              type="number"
              min="0"
              step="1"
              value={costBps}
              onChange={(e) => setCostBps(e.target.value)}
              className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 font-mono text-xs text-slate-100"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">Slippage (bps)</label>
            <input
              type="number"
              min="0"
              step="1"
              value={slippageBps}
              onChange={(e) => setSlippageBps(e.target.value)}
              className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 font-mono text-xs text-slate-100"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">Start Date (Optional)</label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 text-xs text-slate-100"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">End Date (Optional)</label>
            <div className="flex gap-2">
              <input
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 text-xs text-slate-100"
              />
              <Button type="submit" loading={running}>
                <History className="h-3.5 w-3.5" />
                Run
              </Button>
            </div>
          </div>
        </form>
      </Card>

      {result && (
        <>
          <div className="rounded border border-amber-500/40 bg-amber-950/25 px-3.5 py-2 text-xs text-amber-200">
            {result.disclaimer}
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <MetricTile
              label="Final Simulated Capital"
              value={`$${result.final_capital.toLocaleString()}`}
              hint={`Initial: $${result.initial_capital.toLocaleString()}`}
              tone={result.final_capital >= result.initial_capital ? 'positive' : 'negative'}
            />
            <MetricTile
              label="Total / Ann. Return"
              value={`${(result.metrics.total_return * 100).toFixed(2)}%`}
              hint={`Ann: ${
                result.metrics.annualized_return != null
                  ? `${(result.metrics.annualized_return * 100).toFixed(2)}%`
                  : 'N/A'
              }`}
              tone={result.metrics.total_return >= 0 ? 'positive' : 'negative'}
            />
            <MetricTile
              label="Benchmark Return"
              value={`${(result.metrics.benchmark_total_return * 100).toFixed(2)}%`}
              hint={`Excess: ${(result.metrics.excess_return * 100).toFixed(2)}%`}
            />
            <MetricTile
              label="Max Drawdown / Sharpe"
              value={`${(result.metrics.max_drawdown * 100).toFixed(2)}%`}
              hint={`Sharpe: ${result.metrics.sharpe_ratio ?? 'N/A'}`}
              tone="negative"
            />
            <MetricTile
              label="Trades / Costs + Slip"
              value={`${result.metrics.num_trades} (${
                result.metrics.win_rate != null
                  ? `${(result.metrics.win_rate * 100).toFixed(0)}% win`
                  : 'open'
              })`}
              hint={`Fees $${result.metrics.total_transaction_costs.toFixed(0)} + Slip $${result.metrics.total_slippage_impact.toFixed(0)}`}
            />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card title="Historical Equity Curve vs Benchmark" subtitle={`${result.start_date} → ${result.end_date}`}>
              <EquityComparisonChart data={result.equity_curve} height={260} />
            </Card>
            <Card title="Simulated Drawdown Curve" subtitle="Historical peak-to-trough decline">
              <DrawdownChart data={result.drawdown_curve} height={260} />
            </Card>
          </div>

          <Card title="Simulated Trade Ledger" subtitle="Executed strictly at t+1 Open">
            {result.trades.length === 0 ? (
              <p className="text-xs text-slate-400">No signal-triggered trades occurred in this period.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left font-mono text-xs">
                  <thead className="border-b border-slate-800 text-[11px] text-slate-400">
                    <tr>
                      <th className="py-1.5 pr-3">Date</th>
                      <th className="py-1.5 pr-3">Side</th>
                      <th className="py-1.5 pr-3">Shares</th>
                      <th className="py-1.5 pr-3">Exec Price</th>
                      <th className="py-1.5 pr-3">Fee</th>
                      <th className="py-1.5 pr-3">Slippage</th>
                      <th className="py-1.5">Realized P&amp;L</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {result.trades.slice(-25).reverse().map((t, i) => (
                      <tr key={i}>
                        <td className="py-1.5 pr-3">{t.date}</td>
                        <td className="py-1.5 pr-3">
                          <Badge variant={t.side === 'BUY' ? 'positive' : 'negative'}>{t.side}</Badge>
                        </td>
                        <td className="py-1.5 pr-3">{t.shares}</td>
                        <td className="py-1.5 pr-3">${t.exec_price}</td>
                        <td className="py-1.5 pr-3">${t.fee}</td>
                        <td className="py-1.5 pr-3">${t.slippage_cost}</td>
                        <td
                          className={`py-1.5 ${
                            t.realized_pnl == null
                              ? 'text-slate-500'
                              : t.realized_pnl >= 0
                                ? 'text-emerald-400'
                                : 'text-red-400'
                          }`}
                        >
                          {t.realized_pnl != null ? `$${t.realized_pnl}` : '—'}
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
