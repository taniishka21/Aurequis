import React, { useEffect, useState } from 'react';
import { Save } from 'lucide-react';
import { Badge, Button, Card, DisclaimerBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { useResearch } from '../hooks/useResearch';
import { apiClient, API_BASE_URL } from '../services/api';
import type { HealthResponse } from '../types/api';

export const SettingsAboutPage: React.FC = () => {
  const { user } = useAuth();
  const {
    defaultCostsBps,
    setDefaultCostsBps,
    defaultSlippageBps,
    setDefaultSlippageBps,
    notify,
  } = useResearch();

  const [costs, setCosts] = useState(String(defaultCostsBps));
  const [slippage, setSlippage] = useState(String(defaultSlippageBps));
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    apiClient
      .get<HealthResponse>('/api/health')
      .then((res) => setHealth(res.data))
      .catch(() => setHealth(null));
  }, []);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    setDefaultCostsBps(Math.max(0, Number(costs) || 0));
    setDefaultSlippageBps(Math.max(0, Number(slippage) || 0));
    notify('success', 'Default simulation settings saved.');
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-semibold text-white">Settings &amp; Academic Provenance</h1>
        <p className="text-xs text-slate-400">
          Configure persistent simulation defaults, inspect backend diagnostics, and review project
          limitations.
        </p>
      </div>

      <DisclaimerBanner />

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Persistent Simulation Defaults" subtitle="Saved locally in browser storage">
          <form onSubmit={handleSave} className="space-y-3 text-xs">
            <div>
              <label className="mb-1 block text-slate-400">Default Transaction Cost (bps)</label>
              <input
                type="number"
                min="0"
                step="1"
                value={costs}
                onChange={(e) => setCosts(e.target.value)}
                className="w-full rounded border border-slate-700 bg-[#070B12] px-3 py-2 font-mono text-slate-100"
              />
            </div>
            <div>
              <label className="mb-1 block text-slate-400">Default Slippage (bps)</label>
              <input
                type="number"
                min="0"
                step="1"
                value={slippage}
                onChange={(e) => setSlippage(e.target.value)}
                className="w-full rounded border border-slate-700 bg-[#070B12] px-3 py-2 font-mono text-slate-100"
              />
            </div>
            <Button type="submit">
              <Save className="h-3.5 w-3.5" />
              Save Preferences
            </Button>
          </form>
        </Card>

        <Card title="System &amp; Researcher Profile">
          <div className="space-y-2 text-xs text-slate-300">
            <div>
              <strong>Researcher:</strong> {user?.full_name} ({user?.email})
            </div>
            <div>
              <strong>Institution:</strong> {user?.organization}
            </div>
            <div>
              <strong>API Endpoint:</strong> <span className="font-mono text-slate-400">{API_BASE_URL}</span>
            </div>
            <div className="flex items-center gap-2 pt-1">
              <span>Backend Status:</span>
              {health ? (
                <Badge variant="positive">
                  {health.status.toUpperCase()} • {health.database.dialect.toUpperCase()}
                </Badge>
              ) : (
                <Badge variant="warning">UNREACHABLE</Badge>
              )}
            </div>
          </div>
        </Card>
      </div>

      <Card
        title="About AUREQIS — EDI Project Disclosure"
        subtitle="Vishwakarma Institute of Technology, Pune • Chatake Innoworks Pvt. Ltd. (CodeSmith Division)"
      >
        <div className="space-y-2 text-xs leading-relaxed text-slate-300">
          <p>
            AUREQIS investigates how explainable machine learning pipelines can rank historical
            equity and options research scenarios while surfacing model risk, calibration status,
            out-of-distribution warnings, and backtest limitations.
          </p>
          <p className="text-slate-400">
            <strong>Known Limitations:</strong> Historical simulations cannot capture unexpected
            macroeconomic regime shifts, liquidity droughts, or live execution impact. Predictions
            are strictly research hypotheses for academic demonstration.
          </p>
        </div>
      </Card>
    </div>
  );
};
