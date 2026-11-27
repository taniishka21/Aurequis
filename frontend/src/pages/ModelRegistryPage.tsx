import React, { useEffect, useState } from 'react';
import { CheckCircle2 } from 'lucide-react';
import { Badge, Button, Card, EmptyState, ErrorBanner, LoadingState } from '../components/ui';
import { useResearch } from '../hooks/useResearch';
import { apiClient } from '../services/api';

interface RegistryModel {
  id: number;
  name: string;
  model_type: string;
  version: string;
  symbol: string;
  dataset_id: number;
  feature_list_json: string[];
  metrics_json: {
    accuracy?: number;
    f1_score?: number;
    brier_score?: number;
    train_period?: string;
    val_period?: string;
    test_period?: string;
  };
  calibration_status: string;
  is_active: boolean;
  limitations_text: string;
  created_at: string;
}

export const ModelRegistryPage: React.FC = () => {
  const { notify } = useResearch();
  const [models, setModels] = useState<RegistryModel[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadModels = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.get<RegistryModel[]>('/api/models');
      setModels(res.data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load model registry.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadModels();
  }, []);

  const handleActivate = async (id: number) => {
    try {
      await apiClient.post(`/api/models/${id}/activate`);
      notify('success', 'Activated model version in registry.');
      await loadModels();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Activation failed.');
    }
  };

  if (loading) return <LoadingState message="Loading Model Registry & Model Cards..." />;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-semibold text-white">Model Registry &amp; Model Cards</h1>
        <p className="text-xs text-slate-400">
          Versioned models stored with training periods, feature schemas, calibration status, and
          known limitations.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      {models.length === 0 ? (
        <EmptyState
          title="Model Registry is Empty"
          description="Train models in Model Comparison to register versioned Model Cards here."
        />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {models.map((m) => (
            <Card
              key={m.id}
              title={m.name}
              subtitle={`Symbol: ${m.symbol} • Type: ${m.model_type.toUpperCase()} • Version: ${m.version}`}
              action={
                m.is_active ? (
                  <Badge variant="positive">
                    <CheckCircle2 className="h-3 w-3" />
                    ACTIVE
                  </Badge>
                ) : (
                  <Button variant="secondary" onClick={() => handleActivate(m.id)}>
                    Set Active
                  </Button>
                )
              }
            >
              <div className="space-y-2.5 text-xs">
                <div className="grid grid-cols-3 gap-2 rounded border border-slate-800 bg-[#070B12] p-2.5 font-mono">
                  <div>
                    <div className="text-[10px] text-slate-500">ACCURACY</div>
                    <div className="text-emerald-400">
                      {m.metrics_json.accuracy != null
                        ? `${(m.metrics_json.accuracy * 100).toFixed(1)}%`
                        : 'N/A'}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] text-slate-500">F1 SCORE</div>
                    <div>
                      {m.metrics_json.f1_score != null
                        ? `${(m.metrics_json.f1_score * 100).toFixed(1)}%`
                        : 'N/A'}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] text-slate-500">BRIER</div>
                    <div>
                      {m.metrics_json.brier_score != null
                        ? m.metrics_json.brier_score.toFixed(3)
                        : 'N/A'}
                    </div>
                  </div>
                </div>

                <div className="text-[11px] text-slate-400">
                  <strong>Periods:</strong> Train ({m.metrics_json.train_period || 'N/A'}) • Val (
                  {m.metrics_json.val_period || 'N/A'}) • Test ({m.metrics_json.test_period || 'N/A'})
                </div>
                <div className="text-[11px] text-slate-400">
                  <strong>Calibration:</strong> {m.calibration_status}
                </div>
                <div className="text-[11px] text-slate-400">
                  <strong>Features ({m.feature_list_json.length}):</strong>{' '}
                  <span className="font-mono text-slate-500">
                    {m.feature_list_json.slice(0, 6).join(', ')}
                    {m.feature_list_json.length > 6 ? '...' : ''}
                  </span>
                </div>
                <div className="rounded border border-amber-500/20 bg-amber-950/15 p-2 text-[11px] text-amber-200/90">
                  <strong>Limitations:</strong> {m.limitations_text}
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
