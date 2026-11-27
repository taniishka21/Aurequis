import React, { useEffect, useState } from 'react';
import { Badge, Card, EmptyState, ErrorBanner, LoadingState } from '../components/ui';
import { apiClient } from '../services/api';

interface AuditEntry {
  id: number;
  user_id: number | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  status: string;
  details: Record<string, unknown>;
  created_at: string;
}

export const AuditLogsPage: React.FC = () => {
  const [logs, setLogs] = useState<AuditEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [actionFilter, setActionFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadLogs = async (action?: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.get<{ total: number; items: AuditEntry[] }>('/api/audit/logs', {
        params: { action: action || undefined, limit: 100 },
      });
      setLogs(res.data.items);
      setTotal(res.data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load audit logs.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadLogs();
  }, []);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-white">System Audit Logs</h1>
          <p className="text-xs text-slate-400">
            Immutable provenance trail of authentications, CSV ingestions, training runs, analyses,
            backtests, and paper orders ({total} total events).
          </p>
        </div>
        <select
          value={actionFilter}
          onChange={(e) => {
            setActionFilter(e.target.value);
            loadLogs(e.target.value);
          }}
          className="rounded border border-slate-700 bg-[#070B12] px-3 py-1.5 text-xs text-slate-100"
        >
          <option value="">All Audit Actions</option>
          <option value="DATASET_UPLOADED">DATASET_UPLOADED</option>
          <option value="SAMPLE_DATASET_LOADED">SAMPLE_DATASET_LOADED</option>
          <option value="MODELS_TRAINED">MODELS_TRAINED</option>
          <option value="ANALYSIS_EXECUTED">ANALYSIS_EXECUTED</option>
          <option value="RISK_ANALYZED">RISK_ANALYZED</option>
          <option value="BACKTEST_EXECUTED">BACKTEST_EXECUTED</option>
          <option value="PAPER_ORDER_EXECUTED">PAPER_ORDER_EXECUTED</option>
        </select>
      </div>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <LoadingState message="Fetching audit log records..." />
      ) : logs.length === 0 ? (
        <EmptyState title="No Matching Audit Events" description="Actions performed in the terminal appear here." />
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Timestamp (UTC)</th>
                  <th className="py-2 pr-3">Action</th>
                  <th className="py-2 pr-3">Resource</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70 font-mono">
                {logs.map((item) => (
                  <tr key={item.id}>
                    <td className="py-2 pr-3 text-slate-400">
                      {new Date(item.created_at).toISOString().replace('T', ' ').slice(0, 19)}
                    </td>
                    <td className="py-2 pr-3 font-semibold text-slate-200">{item.action}</td>
                    <td className="py-2 pr-3 text-slate-400">
                      {item.resource_type}#{item.resource_id || '-'}
                    </td>
                    <td className="py-2 pr-3">
                      <Badge variant={item.status === 'SUCCESS' ? 'positive' : 'negative'}>
                        {item.status}
                      </Badge>
                    </td>
                    <td className="py-2 font-sans text-[11px] text-slate-400">
                      {JSON.stringify(item.details)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
};
