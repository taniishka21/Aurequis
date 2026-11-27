import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { BrainCircuit } from 'lucide-react';
import { Badge, Card, EmptyState, ErrorBanner, LoadingState, SignalBadge } from '../components/ui';
import { ShapContributionsChart } from '../charts/FinancialCharts';
import { useResearch } from '../hooks/useResearch';
import { apiClient } from '../services/api';

interface ExplanationDetail {
  prediction_id: number;
  symbol: string;
  prediction_date: string;
  signal_label: string;
  method: string;
  base_value: number;
  feature_contributions: Array<{
    feature: string;
    label: string;
    value: number;
    impact: number;
    direction: string;
  }>;
  global_importance: Array<{
    feature: string;
    label: string;
    category: string;
    importance: number;
  }>;
  plain_language_summary: string;
  supporting_factors: string[];
  opposing_factors: string[];
}

export const ExplainabilityPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const { latestPredictionId, selectedDataset, selectedSymbol } = useResearch();
  const [explanation, setExplanation] = useState<ExplanationDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        let predId = searchParams.get('predictionId')
          ? Number(searchParams.get('predictionId'))
          : latestPredictionId;

        if (!predId) {
          const ov = await apiClient.get<{ latest_prediction: { id: number } | null }>(
            '/api/analysis/overview',
            { params: { dataset_id: selectedDataset?.id, symbol: selectedSymbol || undefined } }
          );
          predId = ov.data.latest_prediction?.id ?? null;
        }

        if (!predId) {
          setExplanation(null);
          return;
        }

        const res = await apiClient.get<ExplanationDetail>(
          `/api/analysis/${predId}/explanation`
        );
        setExplanation(res.data);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Unable to load explanation.');
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [searchParams, latestPredictionId, selectedDataset?.id, selectedSymbol]);

  if (loading) return <LoadingState message="Computing SHAP & feature attribution breakdown..." />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-white">Explainable AI (SHAP &amp; Attributions)</h1>
          <p className="text-xs text-slate-400">
            Global importance, local waterfall attributions, and truthful plain-language explanations.
          </p>
        </div>
        {explanation && (
          <div className="flex items-center gap-2">
            <Badge variant="info">{explanation.method}</Badge>
            <SignalBadge signal={explanation.signal_label} />
          </div>
        )}
      </div>

      {error && <ErrorBanner message={error} />}

      {!explanation ? (
        <EmptyState
          title="No Prediction Explanation Available"
          description="Run an analysis in Stock Analysis first to inspect TreeSHAP or model-specific feature attributions."
          action={
            <Link
              to="/analysis"
              className="rounded border border-emerald-500/50 bg-emerald-600 px-4 py-2 text-xs font-medium text-white"
            >
              Run Stock Analysis
            </Link>
          }
        />
      ) : (
        <>
          <Card
            title={`Research Hypothesis Explanation — ${explanation.symbol} (${explanation.prediction_date})`}
            subtitle={`Attribution Method: ${explanation.method} | Base Value: ${explanation.base_value}`}
          >
            <div className="grid gap-4 md:grid-cols-3">
              <div className="rounded border border-slate-800 bg-[#070B12] p-3 text-xs leading-relaxed text-slate-200 md:col-span-3">
                <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold uppercase text-blue-400">
                  <BrainCircuit className="h-3.5 w-3.5" />
                  Plain-Language Feature Summary
                </div>
                {explanation.plain_language_summary}
              </div>

              <div className="rounded border border-emerald-500/20 bg-emerald-950/15 p-3 text-xs">
                <div className="mb-1.5 font-semibold text-emerald-400">Supporting Factors (+)</div>
                <ul className="space-y-1 text-slate-300">
                  {explanation.supporting_factors.length > 0 ? (
                    explanation.supporting_factors.map((s, i) => <li key={i}>• {s}</li>)
                  ) : (
                    <li className="text-slate-500">No positive contributors detected.</li>
                  )}
                </ul>
              </div>

              <div className="rounded border border-red-500/20 bg-red-950/15 p-3 text-xs">
                <div className="mb-1.5 font-semibold text-red-400">Opposing Factors (-)</div>
                <ul className="space-y-1 text-slate-300">
                  {explanation.opposing_factors.length > 0 ? (
                    explanation.opposing_factors.map((o, i) => <li key={i}>• {o}</li>)
                  ) : (
                    <li className="text-slate-500">No negative contributors detected.</li>
                  )}
                </ul>
              </div>

              <div className="rounded border border-slate-800 bg-[#070B12] p-3 text-xs text-slate-400">
                <div className="mb-1 font-semibold text-slate-200">Methodological Note</div>
                SHAP / attribution scores explain how observed features moved the model output relative
                to its historical baseline; they do not prove causal market mechanics.
              </div>
            </div>
          </Card>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card title="Local Prediction Waterfall Impact" subtitle="Top 10 features for this observation">
              <ShapContributionsChart contributions={explanation.feature_contributions} height={320} />
            </Card>

            <Card
              title="Global Feature Importance"
              subtitle="Mean absolute impact across model background distribution"
            >
              <ShapContributionsChart
                contributions={explanation.global_importance.map((g) => ({
                  label: g.label,
                  impact: g.importance,
                }))}
                height={320}
              />
            </Card>
          </div>
        </>
      )}
    </div>
  );
};
