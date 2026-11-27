import React, { useEffect, useState } from 'react';
import { RefreshCw, Wallet } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  ErrorBanner,
  LoadingState,
  MetricTile,
} from '../components/ui';
import { useResearch } from '../hooks/useResearch';
import { apiClient } from '../services/api';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

interface PortfolioState {
  portfolio_id: number;
  name: string;
  initial_capital: number;
  cash_balance: number;
  holdings_value: number;
  total_equity: number;
  realized_pnl: number;
  unrealized_pnl: number;
  total_return_pct: number;
  holdings: Array<{
    symbol: string;
    quantity: number;
    avg_cost: number;
    mark_price: number;
    market_value: number;
    unrealized_pnl: number;
    unrealized_pnl_pct: number;
  }>;
  equity_history: Array<{ step: string; portfolio_equity: number; benchmark_capital: number }>;
  simulation_notice: string;
}

interface TransactionItem {
  id: number;
  symbol: string;
  side: string;
  quantity: number;
  price: number;
  transaction_cost: number;
  realized_pnl: number;
  note: string;
  executed_at: string;
}

export const PaperTradingPage: React.FC = () => {
  const { selectedDataset, selectedSymbol, defaultCostsBps, notify } = useResearch();
  const [portfolio, setPortfolio] = useState<PortfolioState | null>(null);
  const [transactions, setTransactions] = useState<TransactionItem[]>([]);
  const [symbol, setSymbol] = useState(selectedSymbol || 'TECH_ALPHA');
  const [side, setSide] = useState<'BUY' | 'SELL'>('BUY');
  const [quantity, setQuantity] = useState('10');
  const [manualPrice, setManualPrice] = useState('');
  const [note, setNote] = useState('Research paper hypothesis allocation');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [pRes, tRes] = await Promise.all([
        apiClient.get<PortfolioState>('/api/paper/portfolio', {
          params: { dataset_id: selectedDataset?.id },
        }),
        apiClient.get<TransactionItem[]>('/api/paper/transactions'),
      ]);
      setPortfolio(pRes.data);
      setTransactions(tRes.data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load paper portfolio.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (selectedSymbol) setSymbol(selectedSymbol);
    loadData();
  }, [selectedDataset?.id, selectedSymbol]);

  const handleOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await apiClient.post('/api/paper/orders', {
        symbol: symbol.trim().toUpperCase(),
        side,
        quantity: Number(quantity),
        price: manualPrice ? Number(manualPrice) : undefined,
        dataset_id: selectedDataset?.id,
        transaction_cost_bps: defaultCostsBps,
        note,
      });
      notify('success', `Simulated ${side} order executed for ${quantity} ${symbol.toUpperCase()}.`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Paper order failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleReset = async () => {
    setSubmitting(true);
    setError(null);
    try {
      await apiClient.post('/api/paper/reset', { initial_capital: 100000 });
      notify('info', 'Virtual paper portfolio reset to $100,000.');
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reset failed.');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingState message="Loading virtual paper portfolio..." />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-white">Paper Trading Simulator</h1>
          <p className="text-xs text-slate-400">
            Virtual portfolio allocation &amp; P&amp;L ledger—strictly simulated, zero live broker
            connectivity.
          </p>
        </div>
        <Button onClick={handleReset} variant="secondary" loading={submitting}>
          <RefreshCw className="h-3.5 w-3.5" />
          Reset Virtual $100k
        </Button>
      </div>

      {portfolio && (
        <div className="rounded border border-amber-500/40 bg-amber-950/25 px-3.5 py-2 text-xs text-amber-200">
          {portfolio.simulation_notice}
        </div>
      )}
      {error && <ErrorBanner message={error} />}

      {portfolio && (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <MetricTile
              label="Total Virtual Equity"
              value={`$${portfolio.total_equity.toLocaleString()}`}
              hint={`Return: ${portfolio.total_return_pct.toFixed(2)}%`}
              tone={portfolio.total_return_pct >= 0 ? 'positive' : 'negative'}
            />
            <MetricTile
              label="Cash Balance"
              value={`$${portfolio.cash_balance.toLocaleString()}`}
              hint={`Initial: $${portfolio.initial_capital.toLocaleString()}`}
            />
            <MetricTile
              label="Holdings Market Value"
              value={`$${portfolio.holdings_value.toLocaleString()}`}
              hint={`${portfolio.holdings.length} active position(s)`}
            />
            <MetricTile
              label="Unrealized P&L"
              value={`$${portfolio.unrealized_pnl.toFixed(2)}`}
              tone={portfolio.unrealized_pnl >= 0 ? 'positive' : 'negative'}
            />
            <MetricTile
              label="Realized P&L"
              value={`$${portfolio.realized_pnl.toFixed(2)}`}
              tone={portfolio.realized_pnl >= 0 ? 'positive' : 'negative'}
            />
          </div>

          <div className="grid gap-5 lg:grid-cols-12">
            <Card title="Simulate Paper Order" className="lg:col-span-4">
              <form onSubmit={handleOrder} className="space-y-3 text-xs">
                <div>
                  <label className="mb-1 block text-slate-400">Symbol</label>
                  <input
                    type="text"
                    value={symbol}
                    onChange={(e) => setSymbol(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 font-mono text-slate-100"
                    required
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block text-slate-400">Side</label>
                    <select
                      value={side}
                      onChange={(e) => setSide(e.target.value as 'BUY' | 'SELL')}
                      className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 text-slate-100"
                    >
                      <option value="BUY">BUY</option>
                      <option value="SELL">SELL</option>
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-slate-400">Quantity</label>
                    <input
                      type="number"
                      step="any"
                      min="0.01"
                      value={quantity}
                      onChange={(e) => setQuantity(e.target.value)}
                      className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 font-mono text-slate-100"
                      required
                    />
                  </div>
                </div>
                <div>
                  <label className="mb-1 block text-slate-400">
                    Price Override (blank = latest dataset close)
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    value={manualPrice}
                    onChange={(e) => setManualPrice(e.target.value)}
                    placeholder="Auto from active dataset"
                    className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 font-mono text-slate-100"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-slate-400">Research Note</label>
                  <input
                    type="text"
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 text-slate-100"
                  />
                </div>
                <Button type="submit" loading={submitting} className="w-full">
                  <Wallet className="h-3.5 w-3.5" />
                  Execute Simulated {side}
                </Button>
              </form>
            </Card>

            <Card title="Portfolio Equity vs Flat Capital Benchmark" className="lg:col-span-8">
              <div style={{ width: '100%', height: 260 }}>
                <ResponsiveContainer>
                  <LineChart data={portfolio.equity_history}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                    <XAxis dataKey="step" tick={{ fontSize: 10, fill: '#94A3B8' }} />
                    <YAxis domain={['auto', 'auto']} tick={{ fontSize: 10, fill: '#94A3B8' }} width={64} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0A0F18',
                        border: '1px solid #1E293B',
                        fontSize: '11px',
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Line
                      type="monotone"
                      dataKey="portfolio_equity"
                      name="Simulated Portfolio"
                      stroke="#10B981"
                      strokeWidth={2}
                    />
                    <Line
                      type="monotone"
                      dataKey="benchmark_capital"
                      name="Starting Benchmark"
                      stroke="#64748B"
                      strokeDasharray="4 3"
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card title="Current Virtual Holdings">
              {portfolio.holdings.length === 0 ? (
                <p className="text-xs text-slate-400">No open positions in paper portfolio.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left font-mono text-xs">
                    <thead className="border-b border-slate-800 text-[11px] text-slate-400">
                      <tr>
                        <th className="py-1.5 pr-3">Symbol</th>
                        <th className="py-1.5 pr-3">Qty</th>
                        <th className="py-1.5 pr-3">Avg Cost</th>
                        <th className="py-1.5 pr-3">Mark</th>
                        <th className="py-1.5">Unrealized P&amp;L</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {portfolio.holdings.map((h) => (
                        <tr key={h.symbol}>
                          <td className="py-2 pr-3 font-semibold text-slate-200">{h.symbol}</td>
                          <td className="py-2 pr-3">{h.quantity}</td>
                          <td className="py-2 pr-3">${h.avg_cost}</td>
                          <td className="py-2 pr-3">${h.mark_price}</td>
                          <td className={h.unrealized_pnl >= 0 ? 'text-emerald-400' : 'text-red-400'}>
                            ${h.unrealized_pnl.toFixed(2)} ({h.unrealized_pnl_pct}%)
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>

            <Card title="Simulated Transaction History">
              {transactions.length === 0 ? (
                <p className="text-xs text-slate-400">No simulated transactions recorded yet.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left font-mono text-xs">
                    <thead className="border-b border-slate-800 text-[11px] text-slate-400">
                      <tr>
                        <th className="py-1.5 pr-3">Symbol</th>
                        <th className="py-1.5 pr-3">Side</th>
                        <th className="py-1.5 pr-3">Qty</th>
                        <th className="py-1.5 pr-3">Price</th>
                        <th className="py-1.5">Fee</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {transactions.slice(0, 15).map((t) => (
                        <tr key={t.id}>
                          <td className="py-2 pr-3">{t.symbol}</td>
                          <td className="py-2 pr-3">
                            <Badge variant={t.side === 'BUY' ? 'positive' : 'negative'}>{t.side}</Badge>
                          </td>
                          <td className="py-2 pr-3">{t.quantity}</td>
                          <td className="py-2 pr-3">${t.price}</td>
                          <td className="py-2">${t.transaction_cost}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
};
