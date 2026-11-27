import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, BrainCircuit, Play } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  DisclaimerBanner,
  EmptyState,
  ErrorBanner,
  LoadingState,
  MetricTile,
  SampleDataBanner,
  SignalBadge,
} from '../components/ui';
import { ShapContributionsChart } from '../charts/FinancialCharts';
import { useResearch } from '../hooks/useResearch';
import { apiClient } from '../services/api';
import type { DatasetSummary } from '../types/api';

interface ModelItem {
  id: number;
  name: string;
  model_type: string;
  version: string;
  symbol: string;
  calibration_status: string;
  is_active: boolean;
}

interface AnalysisResult {
  id: number;
  dataset_id: number;
  model_id: number;
  symbol: string;
  prediction_date: string;
  signal_label: string;
  predicted_probability: number | null;
  calibrated_probability: number | null;
  class_probabilities: Record<string, number>;
  uncertainty_score: number;
  confidence_interval: { lower: number; upper: number; basis: string } | null;
  ood_warning: boolean;
  ood_details: string | null;
  calibration_status: string;
  data_coverage_pct: number;
  research_notes: string;
  explanation: {
    id: number;
    method: string;
    base_value: number;
    feature_contributions: Array<{ label: string; impact: number; value: number }>;
    plain_language_summary: string;
    supporting_factors: string[];
    opposing_factors: string[];
  } | null;
}

export const StockAnalysisPage: React.FC = () => {
  const {
    selectedDataset,
    setSelectedDataset,
    selectedSymbol,
    setSelectedSymbol,
    setLatestPredictionId,
    notify,
  } = useResearch();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [models, setModels] = useState<ModelItem[]>([]);
  const [pickedModelId, setPickedModelId] = useState<string>('');
  const [asOfDate, setAsOfDate] = useState<string>('');
  const [result, setResult] = useState<AnalysisResult | null>(null);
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
          const sym = selectedSymbol || ds.symbol;
          const mRes = await apiClient.get<ModelItem[]>('/api/models', {
            params: { dataset_id: ds.id, symbol: sym },
          });
          setModels(mRes.data);
          if (mRes.data.length > 0) {
            const active = mRes.data.find((m) => m.is_active) || mRes.data[0];
            setPickedModelId(String(active.id));
          } else {
            setPickedModelId('');
          }
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to initialize stock analysis.');
      } finally {
        setLoading(false);
      }
    };
    init();
  }, [selectedDataset?.id, selectedSymbol]);

  const activeDs = selectedDataset || datasets[0] || null;

  const handleRunAnalysis = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeDs) return;
    setRunning(true);
    setError(null);
    try {
      const res = await apiClient.post<AnalysisResult>('/api/analysis/run', {
        dataset_id: activeDs.id,
        symbol: selectedSymbol || activeDs.symbol,
        model_id: pickedModelId ? Number(pickedModelId) : undefined,
        as_of_date: asOfDate || undefined,
      });
      setResult(res.data);
      setLatestPredictionId(res.data.id);
      notify('success', `Generated ${res.data.signal_label} research hypothesis for ${res.data.symbol}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Analysis execution failed.');
    } finally {
      setRunning(false);
    }
  };

  if (loading) return <LoadingState message="Loading datasets and registered models..." />;

  if (!activeDs) {
    return (
      <EmptyState
        title="No Dataset Available"
        description="Load or upload a validated CSV dataset in Market Data Explorer first."
        action={
          <Link
            to="/data"
            className="rounded border border-emerald-500/50 bg-emerald-600 px-4 py-2 text-xs font-medium text-white"
          >
            Go to Market Data Explorer
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-semibold text-white">Stock Analysis &amp; Uncertainty Engine</h1>
        <p className="text-xs text-slate-400">
          Generate point-in-time research hypotheses with calibrated vs raw probabilities,
          out-of-distribution checks, and SHAP explanations.
        </p>
      </div>

      <DisclaimerBanner />
      {activeDs.is_sample && <SampleDataBanner source={activeDs.source} />}
      {error && <ErrorBanner message={error} />}

      <Card title="Analysis Configuration">
        <form onSubmit={handleRunAnalysis} className="grid gap-3 md:grid-cols-4">
          <div>
            <label className="mb-1 block text-xs text-slate-400">Dataset</label>
            <select
              value={activeDs.id}
              onChange={(e) => {
                const found = datasets.find((d) => d.id === Number(e.target.value));
                if (found) setSelectedDataset(found);
              }}
              className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 text-xs text-slate-100"
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </div>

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
            <label className="mb-1 block text-xs text-slate-400">Trained Model</label>
            <select
              value={pickedModelId}
              onChange={(e) => setPickedModelId(e.target.value)}
              className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-2 text-xs text-slate-100"
            >
              {models.length === 0 ? (
                <option value="">No models trained for symbol</option>
              ) : (
                models.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name} [{m.model_type}]
                  </option>
                ))
              )}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">As-Of Date (Optional)</label>
            <div className="flex gap-2">
              <input
                type="date"
                value={asOfDate}
                onChange={(e) => setAsOfDate(e.target.value)}
                className="w-full rounded border border-slate-700 bg-[#070B12] px-2.5 py-1.5 text-xs text-slate-100"
              />
              <Button type="submit" loading={running} disabled={models.length === 0}>
                <Play className="h-3.5 w-3.5" />
                Analyze
              </Button>
            </div>
          </div>
        </form>
        {models.length === 0 && (
          <p className="mt-3 text-xs text-amber-300">
            No trained model exists for {selectedSymbol || activeDs.symbol}. Train models in{' '}
            <Link to="/models" className="underline">
              Model Comparison
            </Link>{' '}
            first.
          </p>
        )}
      </Card>

      {result && (
        <>
          {result.ood_warning && (
            <div className="flex items-start gap-2.5 rounded-md border border-amber-500/40 bg-amber-950/30 px-4 py-3 text-xs text-amber-200">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
              <div>
                <strong>Out-of-Distribution Warning:</strong>{' '}
                {result.ood_details || 'Observation exhibits feature values outside training distribution.'}
              </div>
            </div>
          )}

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <div className="rounded-md border border-slate-800/90 bg-[#0D1422] px-4 py-3">
              <div className="text-[11px] uppercase tracking-wider text-slate-400">Research Signal</div>
              <div className="mt-2">
                <SignalBadge signal={result.signal_label} />
              </div>
              <div className="mt-1.5 font-mono text-[11px] text-slate-500">
                As of {result.prediction_date}
              </div>
            </div>

            <MetricTile
              label="Raw Predicted Prob."
              value={
                result.predicted_probability != null
                  ? `${(result.predicted_probability * 100).toFixed(1)}%`
                  : 'N/A'
              }
              hint="Model output score"
            />
            <MetricTile
              label="Calibrated Prob."
              value={
                result.calibrated_probability != null
                  ? `${(result.calibrated_probability * 100).toFixed(1)}%`
                  : 'Not Validated'
              }
              hint={result.calibration_status}
              tone={result.calibrated_probability != null ? 'positive' : 'warning'}
            />
            <MetricTile
              label="Prediction Uncertainty"
              value={`${(result.uncertainty_score * 100).toFixed(1)}%`}
              hint={
                result.confidence_interval
                  ? `95% Range: ${(result.confidence_interval.lower * 100).toFixed(1)}%–${(
                      result.confidence_interval.upper * 100
                    ).toFixed(1)}%`
                  : 'Confidence interval not statistically justified'
              }
              tone={result.uncertainty_score > 0.55 ? 'warning' : 'neutral'}
            />
            <MetricTile
              label="Data Coverage"
              value={`${result.data_coverage_pct.toFixed(1)}%`}
              hint={result.ood_warning ? 'OOD Warning Active' : 'In-Distribution'}
            />
          </div>

          <div className="grid gap-5 lg:grid-cols-12">
            <Card
              title="Explainable AI Rationale"
              subtitle={result.explanation?.method || 'No explanation available'}
              action={
                <Link
                  to={`/explainability?predictionId=${result.id}`}
                  className="inline-flex items-center gap-1 text-xs text-emerald-400 hover:underline"
                >
                  <BrainCircuit className="h-3.5 w-3.5" />
                  Full XAI View
                </Link>
              }
              className="lg:col-span-5"
            >
              {result.explanation ? (
                <div className="space-y-3 text-xs">
                  <p className="rounded border border-slate-800 bg-[#070B12] p-3 leading-relaxed text-slate-200">
                    {result.explanation.plain_language_summary}
                  </p>
                  <div>
                    <div className="mb-1 text-[11px] font-semibold uppercase text-emerald-400">
                      Supporting Factors
                    </div>
                    <ul className="space-y-1 text-slate-300">
                      {result.explanation.supporting_factors.length > 0 ? (
                        result.explanation.supporting_factors.map((f, i) => <li key={i}>• {f}</li>)
                      ) : (
                        <li className="text-slate-500">None identified.</li>
                      )}
                    </ul>
                  </div>
                  <div>
                    <div className="mb-1 text-[11px] font-semibold uppercase text-red-400">
                      Opposing Factors
                    </div>
                    <ul className="space-y-1 text-slate-300">
                      {result.explanation.opposing_factors.length > 0 ? (
                        result.explanation.opposing_factors.map((f, i) => <li key={i}>• {f}</li>)
                      ) : (
                        <li className="text-slate-500">None identified.</li>
                      )}
                    </ul>
                  </div>
                  <div className="pt-1 text-[11px] text-slate-500">{result.research_notes}</div>
                </div>
              ) : (
                <p className="text-xs text-slate-400">{result.research_notes}</p>
              )}
            </Card>

            <Card
              title="Feature Attribution Breakdown"
              subtitle="Top drivers ranked by absolute attribution magnitude"
              className="lg:col-span-7"
            >
              {result.explanation ? (
                <ShapContributionsChart
                  contributions={result.explanation.feature_contributions}
                  height={280}
                />
              ) : (
                <p className="text-xs text-slate-400">Insufficient observations for attribution.</p>
              )}
              <div className="mt-3 flex flex-wrap gap-2 text-[11px]">
                {Object.entries(result.class_probabilities).map(([cls, p]) => (
                  <Badge key={cls} variant={cls === result.signal_label ? 'positive' : 'neutral'}>
                    {cls}: {(p * 100).toFixed(1)}%
                  </Badge>
                ))}
              </div>
            </Card>
          </div>
        </>
      )}
    </div>
  );
};
