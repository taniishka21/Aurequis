import React, { useEffect, useState } from 'react';
import { Cpu } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  SampleDataBanner,
} from '../components/ui';
import { useResearch } from '../hooks/useResearch';
import { apiClient } from '../services/api';
import type { DatasetSummary } from '../types/api';

interface ComparedModel {
  id: number;
  name: string;
  model_type: string;
  version: string;
  symbol: string;
  calibration_status: string;
  is_active: boolean;
  feature_count: number;
  metrics: {
    accuracy: number;
    precision: number;
    recall: number;
    f1_score: number;
    roc_auc: number | null;
    roc_auc_note?: string;
    brier_score: number;
    confusion_matrix: number[][];
    class_labels: string[];
    train_period: string;
    val_period: string;
    test_period: string;
    walk_forward?: {
      n_folds: number;
      mean_accuracy: number | null;
      mean_f1: number | null;
      note: string;
      folds: Array<{
        fold: number;
        train_range: string;
        eval_range: string;
        accuracy: number;
        f1_score: number;
        brier_score: number;
      }>;
    };
  };
  limitations: string;
}

export const ModelComparisonPage: React.FC = () => {
  const { selectedDataset, setSelectedDataset, selectedSymbol, setSelectedSymbol, notify } =
    useResearch();
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [models, setModels] = useState<ComparedModel[]>([]);
  const [skippedNotes, setSkippedNotes] = useState<Array<{ model_type: string; reason: string }>>([]);
  const [includeLstm, setIncludeLstm] = useState(true);
  const [loading, setLoading] = useState(true);
  const [training, setTraining] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadComparison = async (dsId?: number, sym?: string) => {
    try {
      const cmp = await apiClient.get<{ comparison: ComparedModel[] }>('/api/models/compare', {
        params: { dataset_id: dsId, symbol: sym },
      });
      setModels(cmp.data.comparison);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load model comparison.');
    }
  };

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      try {
        const dsRes = await apiClient.get<DatasetSummary[]>('/api/data/datasets');
        setDatasets(dsRes.data);
        const ds = selectedDataset || dsRes.data[0] || null;
        if (ds) {
          if (!selectedDataset) setSelectedDataset(ds);
          await loadComparison(ds.id, selectedSymbol || ds.symbol);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Initialization failed.');
      } finally {
        setLoading(false);
      }
    };
    init();
  }, [selectedDataset?.id, selectedSymbol]);

  const activeDs = selectedDataset || datasets[0] || null;

  const handleTrainSuite = async () => {
    if (!activeDs) return;
    setTraining(true);
    setError(null);
    setSkippedNotes([]);
    try {
      const modelTypes = includeLstm ? ['rule_based', 'xgboost', 'lstm'] : ['rule_based', 'xgboost'];
      const res = await apiClient.post<{
        trained_models: Array<{ model_type: string }>;
        skipped_models: Array<{ model_type: string; reason: string }>;
      }>('/api/models/train', {
        dataset_id: activeDs.id,
        symbol: selectedSymbol || activeDs.symbol,
        model_types: modelTypes,
      });
      setSkippedNotes(res.data.skipped_models || []);
      notify(
        'success',
        `Trained ${res.data.trained_models.length} model(s) chronologically.`
      );
      await loadComparison(activeDs.id, selectedSymbol || activeDs.symbol);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Model training failed.');
    } finally {
      setTraining(false);
    }
  };

  if (loading) return <LoadingState message="Loading model comparison suite..." />;

  if (!activeDs) {
    return (
      <EmptyState
        title="No Dataset Selected"
        description="Load or upload a validated market dataset before training and comparing models."
      />
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-white">Model Training &amp; Comparison</h1>
          <p className="text-xs text-slate-400">
            Strict chronological Train / Validation / Test evaluation and expanding walk-forward
            validation—zero random train-test splitting.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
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
          <label className="flex items-center gap-1.5 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={includeLstm}
              onChange={(e) => setIncludeLstm(e.target.checked)}
            />
            Include Optional PyTorch LSTM
          </label>
          <Button onClick={handleTrainSuite} loading={training}>
            <Cpu className="h-3.5 w-3.5" />
            Train &amp; Compare Models
          </Button>
        </div>
      </div>

      {activeDs.is_sample && <SampleDataBanner source={activeDs.source} />}
      {error && <ErrorBanner message={error} />}

      {skippedNotes.length > 0 && (
        <div className="rounded border border-amber-500/40 bg-amber-950/25 p-3 text-xs text-amber-200">
          {skippedNotes.map((s, idx) => (
            <div key={idx}>
              <strong>{s.model_type.toUpperCase()} Skipped:</strong> {s.reason}
            </div>
          ))}
        </div>
      )}

      {models.length === 0 ? (
        <EmptyState
          title="No Trained Models Yet"
          description="Click 'Train & Compare Models' above to run chronological Baseline, XGBoost, and optional LSTM evaluation."
        />
      ) : (
        <>
          <Card title="Holdout Test Period Comparison" subtitle="Evaluated strictly out-of-sample">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Model</th>
                    <th className="py-2 pr-3">Version</th>
                    <th className="py-2 pr-3">Accuracy</th>
                    <th className="py-2 pr-3">Precision</th>
                    <th className="py-2 pr-3">Recall</th>
                    <th className="py-2 pr-3">F1</th>
                    <th className="py-2 pr-3">ROC-AUC</th>
                    <th className="py-2 pr-3">Brier</th>
                    <th className="py-2">Calibration</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70 font-mono">
                  {models.map((m) => (
                    <tr key={m.id}>
                      <td className="py-2.5 pr-3 font-sans font-semibold text-slate-200">
                        {m.model_type.toUpperCase()}{' '}
                        {m.is_active && <Badge variant="positive">ACTIVE</Badge>}
                      </td>
                      <td className="py-2.5 pr-3 text-slate-400">{m.version}</td>
                      <td className="py-2.5 pr-3 text-emerald-400">
                        {(m.metrics.accuracy * 100).toFixed(1)}%
                      </td>
                      <td className="py-2.5 pr-3">{(m.metrics.precision * 100).toFixed(1)}%</td>
                      <td className="py-2.5 pr-3">{(m.metrics.recall * 100).toFixed(1)}%</td>
                      <td className="py-2.5 pr-3">{(m.metrics.f1_score * 100).toFixed(1)}%</td>
                      <td className="py-2.5 pr-3">
                        {m.metrics.roc_auc != null ? m.metrics.roc_auc.toFixed(3) : 'N/A'}
                      </td>
                      <td className="py-2.5 pr-3">{m.metrics.brier_score.toFixed(3)}</td>
                      <td className="py-2.5 font-sans text-[11px] text-slate-300">
                        {m.calibration_status}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            {models.slice(0, 4).map((m) => (
              <Card
                key={m.id}
                title={`${m.name} — Chronological Windows & Confusion Matrix`}
                subtitle={`Train: ${m.metrics.train_period} | Val: ${m.metrics.val_period} | Test: ${m.metrics.test_period}`}
              >
                <div className="space-y-3 text-xs">
                  <div className="overflow-x-auto">
                    <table className="w-full border border-slate-800 text-center font-mono text-[11px]">
                      <thead className="bg-[#070B12] text-slate-400">
                        <tr>
                          <th className="border border-slate-800 p-1.5">Actual \ Pred</th>
                          {m.metrics.class_labels.map((l) => (
                            <th key={l} className="border border-slate-800 p-1.5">
                              {l}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {m.metrics.confusion_matrix.map((row, rIdx) => (
                          <tr key={rIdx}>
                            <td className="border border-slate-800 bg-[#070B12] p-1.5 font-semibold text-slate-300">
                              {m.metrics.class_labels[rIdx]}
                            </td>
                            {row.map((val, cIdx) => (
                              <td
                                key={cIdx}
                                className={`border border-slate-800 p-1.5 ${
                                  rIdx === cIdx ? 'bg-emerald-500/10 text-emerald-300' : 'text-slate-400'
                                }`}
                              >
                                {val}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  {m.metrics.walk_forward && m.metrics.walk_forward.folds.length > 0 ? (
                    <div className="rounded border border-slate-800 bg-[#070B12] p-2.5">
                      <div className="mb-1 text-[11px] font-semibold text-slate-300">
                        Walk-Forward Expanding Folds (Mean Acc:{' '}
                        {((m.metrics.walk_forward.mean_accuracy || 0) * 100).toFixed(1)}%)
                      </div>
                      <div className="space-y-1 font-mono text-[10px] text-slate-400">
                        {m.metrics.walk_forward.folds.map((f) => (
                          <div key={f.fold}>
                            Fold {f.fold} ({f.eval_range}): Acc {(f.accuracy * 100).toFixed(1)}% • F1{' '}
                            {(f.f1_score * 100).toFixed(1)}%
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : (
                    <p className="text-[11px] text-slate-500">{m.metrics.walk_forward?.note}</p>
                  )}
                </div>
              </Card>
            ))}
          </div>
        </>
      )}
    </div>
  );
};
