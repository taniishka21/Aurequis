import React, { useEffect, useState } from 'react';
import { Download, FileCheck2, FlaskConical, UploadCloud } from 'lucide-react';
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
import { PriceHistoryChart } from '../charts/FinancialCharts';
import { useResearch } from '../hooks/useResearch';
import { apiClient } from '../services/api';
import type { DatasetSummary, ValidationReport } from '../types/api';

interface DatasetDetail extends DatasetSummary {
  preview_rows: Array<{
    Date: string;
    Symbol: string;
    Open: number;
    High: number;
    Low: number;
    Close: number;
    Volume: number;
  }>;
  options_preview_rows: Array<Record<string, string | number>>;
  validation_report: ValidationReport | null;
}

export const MarketDataPage: React.FC = () => {
  const { selectedDataset, setSelectedDataset, selectedSymbol, setSelectedSymbol, notify } =
    useResearch();
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [detail, setDetail] = useState<DatasetDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [ohlcvFile, setOhlcvFile] = useState<File | null>(null);
  const [optionsFile, setOptionsFile] = useState<File | null>(null);
  const [sourceLabel, setSourceLabel] = useState('Historical CSV Research Upload');
  const [preValidation, setPreValidation] = useState<ValidationReport | null>(null);
  const [validating, setValidating] = useState(false);
  const [uploading, setUploading] = useState(false);

  const fetchDatasets = async (pickId?: number) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.get<DatasetSummary[]>('/api/data/datasets');
      setDatasets(res.data);
      const target =
        res.data.find((d) => d.id === (pickId ?? selectedDataset?.id)) ?? res.data[0] ?? null;
      if (target) {
        setSelectedDataset(target);
        const detRes = await apiClient.get<DatasetDetail>(`/api/data/datasets/${target.id}`, {
          params: { symbol: selectedSymbol || target.symbol },
        });
        setDetail(detRes.data);
      } else {
        setDetail(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load datasets.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDatasets();
  }, []);

  const handleLoadSample = async () => {
    setUploading(true);
    setError(null);
    try {
      const res = await apiClient.post<{ dataset: DatasetSummary }>('/api/data/load-sample');
      notify('success', 'Loaded illustrative sample equity & options dataset.');
      await fetchDatasets(res.data.dataset.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load sample dataset.');
    } finally {
      setUploading(false);
    }
  };

  const handlePreviewValidate = async () => {
    if (!ohlcvFile) {
      setError('Select an OHLCV CSV file before running validation.');
      return;
    }
    setValidating(true);
    setError(null);
    try {
      const form = new FormData();
      form.append('file', ohlcvFile);
      if (optionsFile) form.append('options_file', optionsFile);
      form.append('source', sourceLabel);
      const res = await apiClient.post<ValidationReport>('/api/data/validate', form);
      setPreValidation(res.data);
      notify(
        res.data.status === 'FAILED' ? 'warning' : 'info',
        `Validation report: ${res.data.status} (${res.data.valid_rows}/${res.data.total_rows} valid rows)`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Validation failed.');
    } finally {
      setValidating(false);
    }
  };

  const handleUploadAccept = async () => {
    if (!ohlcvFile) {
      setError('Select an OHLCV CSV file to ingest.');
      return;
    }
    setUploading(true);
    setError(null);
    try {
      const form = new FormData();
      form.append('file', ohlcvFile);
      if (optionsFile) form.append('options_file', optionsFile);
      form.append('source', sourceLabel);
      const res = await apiClient.post<{ dataset: DatasetSummary }>('/api/data/upload', form);
      setPreValidation(null);
      setOhlcvFile(null);
      setOptionsFile(null);
      notify('success', `Ingested validated dataset: ${res.data.dataset.name}`);
      await fetchDatasets(res.data.dataset.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Dataset ingestion rejected.');
    } finally {
      setUploading(false);
    }
  };

  const handleSelectDataset = async (ds: DatasetSummary, sym?: string) => {
    setSelectedDataset(ds);
    const activeSym = sym || ds.symbol;
    setSelectedSymbol(activeSym);
    try {
      const detRes = await apiClient.get<DatasetDetail>(`/api/data/datasets/${ds.id}`, {
        params: { symbol: activeSym },
      });
      setDetail(detRes.data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dataset preview.');
    }
  };

  const handleDownloadCleaned = async (id: number, symbol: string) => {
    try {
      const res = await apiClient.get(`/api/data/datasets/${id}/download`, {
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement('a');
      a.href = url;
      a.download = `${symbol.toLowerCase()}_cleaned.csv`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to download cleaned CSV.');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-white">Market Data Explorer &amp; Ingestion</h1>
          <p className="text-xs text-slate-400">
            Upload historical OHLCV &amp; Options CSVs, inspect pre-ingestion validation reports, and
            export cleaned observations.
          </p>
        </div>
        <Button onClick={handleLoadSample} loading={uploading} variant="secondary">
          <FlaskConical className="h-3.5 w-3.5 text-amber-400" />
          Load Illustrative Sample Dataset
        </Button>
      </div>

      {detail?.is_sample && <SampleDataBanner source={detail.source} />}
      {error && <ErrorBanner message={error} />}

      {/* Upload + Pre-Validation Card */}
      <Card
        title="Ingest Historical CSV Dataset"
        subtitle="Strict schema verification before acceptance — missing values are never silently imputed"
      >
        <div className="grid gap-4 md:grid-cols-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">
              Equity OHLCV CSV (Required)
            </label>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => {
                setOhlcvFile(e.target.files?.[0] || null);
                setPreValidation(null);
              }}
              className="w-full rounded border border-slate-700 bg-[#070B12] p-2 text-xs text-slate-300"
            />
            <p className="mt-1 text-[10px] text-slate-500">
              Columns: Date, Symbol, Open, High, Low, Close, Volume
            </p>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">
              Options Chain CSV (Optional)
            </label>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => {
                setOptionsFile(e.target.files?.[0] || null);
                setPreValidation(null);
              }}
              className="w-full rounded border border-slate-700 bg-[#070B12] p-2 text-xs text-slate-300"
            />
            <p className="mt-1 text-[10px] text-slate-500">
              Columns: Date, Symbol, Expiry, Strike, Option Type, Last Price, Volume, Open Interest,
              Implied Volatility
            </p>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">
              Data Source / Provenance Label
            </label>
            <input
              type="text"
              value={sourceLabel}
              onChange={(e) => setSourceLabel(e.target.value)}
              className="w-full rounded border border-slate-700 bg-[#070B12] px-3 py-2 text-xs text-slate-100"
            />
            <div className="mt-2.5 flex gap-2">
              <Button onClick={handlePreviewValidate} loading={validating} variant="secondary">
                <FileCheck2 className="h-3.5 w-3.5" />
                Validate First
              </Button>
              <Button
                onClick={handleUploadAccept}
                loading={uploading}
                disabled={preValidation?.status === 'FAILED'}
              >
                <UploadCloud className="h-3.5 w-3.5" />
                Accept &amp; Ingest
              </Button>
            </div>
          </div>
        </div>

        {preValidation && (
          <div className="mt-4 rounded border border-slate-800 bg-[#070B12] p-3.5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-slate-200">Pre-Acceptance Validation Report</span>
              <Badge
                variant={
                  preValidation.status === 'PASSED'
                    ? 'positive'
                    : preValidation.status === 'PASSED_WITH_WARNINGS'
                      ? 'warning'
                      : 'negative'
                }
              >
                {preValidation.status}
              </Badge>
            </div>
            <div className="mt-2 grid gap-2 sm:grid-cols-4">
              <div>Valid / Total: {preValidation.valid_rows} / {preValidation.total_rows}</div>
              <div>Missing Cells: {preValidation.missing_count}</div>
              <div>OHLC Mismatches: {preValidation.ohlc_mismatch_count}</div>
              <div>Neg. Prices / Vol: {preValidation.negative_price_count}</div>
            </div>
            {preValidation.report_json.errors.length > 0 && (
              <ul className="mt-2 list-disc pl-4 text-red-300">
                {preValidation.report_json.errors.map((e, i) => (
                  <li key={i}>{e}</li>
                ))}
              </ul>
            )}
            {preValidation.report_json.warnings.length > 0 && (
              <ul className="mt-2 list-disc pl-4 text-amber-300">
                {preValidation.report_json.warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            )}
          </div>
        )}
      </Card>

      {loading ? (
        <LoadingState message="Loading validated datasets..." />
      ) : datasets.length === 0 ? (
        <EmptyState
          title="No Datasets Ingested Yet"
          description="Upload a validated historical CSV or click 'Load Illustrative Sample Dataset' above to explore OHLCV + Options data."
        />
      ) : (
        <div className="grid gap-5 lg:grid-cols-12">
          {/* Upload History */}
          <Card title="Dataset History &amp; Provenance" className="lg:col-span-4">
            <div className="space-y-2">
              {datasets.map((ds) => {
                const isSel = detail?.id === ds.id;
                return (
                  <div
                    key={ds.id}
                    onClick={() => handleSelectDataset(ds)}
                    className={`cursor-pointer rounded border p-3 text-xs transition-colors ${
                      isSel
                        ? 'border-emerald-500/40 bg-emerald-500/5'
                        : 'border-slate-800 bg-[#0A0F18] hover:border-slate-700'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-slate-200">{ds.name}</span>
                      {ds.is_sample && <Badge variant="warning">SAMPLE</Badge>}
                    </div>
                    <div className="mt-1 font-mono text-[11px] text-slate-400">
                      Symbols: {ds.symbols_json.join(', ')} • {ds.row_count} rows
                    </div>
                    <div className="mt-1 text-[10px] text-slate-500">
                      {ds.start_date} → {ds.end_date} • {ds.asset_type.toUpperCase()}
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>

          {/* Explorer & Chart */}
          <div className="space-y-4 lg:col-span-8">
            {detail && (
              <>
                <Card
                  title={`OHLCV Explorer — ${selectedSymbol || detail.symbol}`}
                  subtitle={`Provenance: ${detail.source} (SHA-256: ${detail.sha256_hash.slice(0, 12)}...)`}
                  action={
                    <div className="flex items-center gap-2">
                      {detail.symbols_json.length > 1 && (
                        <select
                          value={selectedSymbol || detail.symbol}
                          onChange={(e) => handleSelectDataset(detail, e.target.value)}
                          className="rounded border border-slate-700 bg-[#070B12] px-2.5 py-1.5 text-xs text-slate-100"
                        >
                          {detail.symbols_json.map((s) => (
                            <option key={s} value={s}>
                              {s}
                            </option>
                          ))}
                        </select>
                      )}
                      <Button
                        variant="secondary"
                        onClick={() => handleDownloadCleaned(detail.id, selectedSymbol || detail.symbol)}
                      >
                        <Download className="h-3.5 w-3.5" />
                        Cleaned CSV
                      </Button>
                    </div>
                  }
                >
                  <PriceHistoryChart data={detail.preview_rows} />
                </Card>

                {detail.validation_report && (
                  <div className="grid gap-3 sm:grid-cols-4">
                    <MetricTile
                      label="Validation Status"
                      value={detail.validation_report.status}
                      tone={detail.validation_report.status === 'PASSED' ? 'positive' : 'warning'}
                    />
                    <MetricTile
                      label="Valid Rows"
                      value={`${detail.validation_report.valid_rows}/${detail.validation_report.total_rows}`}
                    />
                    <MetricTile
                      label="Weekday Gaps"
                      value={detail.validation_report.missing_trading_days_count}
                      hint="Exchange holidays / gaps"
                    />
                    <MetricTile
                      label="Integrity Errors"
                      value={
                        detail.validation_report.ohlc_mismatch_count +
                        detail.validation_report.negative_price_count +
                        detail.validation_report.invalid_date_count
                      }
                    />
                  </div>
                )}

                <Card title="Recent Observations (Tail 12)">
                  <div className="overflow-x-auto">
                    <table className="w-full text-left font-mono text-xs">
                      <thead className="border-b border-slate-800 text-[11px] text-slate-400">
                        <tr>
                          <th className="py-1.5 pr-3">Date</th>
                          <th className="py-1.5 pr-3">Open</th>
                          <th className="py-1.5 pr-3">High</th>
                          <th className="py-1.5 pr-3">Low</th>
                          <th className="py-1.5 pr-3">Close</th>
                          <th className="py-1.5">Volume</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/70">
                        {detail.preview_rows.slice(-12).reverse().map((r, i) => (
                          <tr key={i}>
                            <td className="py-1.5 pr-3 text-slate-300">{r.Date}</td>
                            <td className="py-1.5 pr-3">{r.Open}</td>
                            <td className="py-1.5 pr-3">{r.High}</td>
                            <td className="py-1.5 pr-3">{r.Low}</td>
                            <td className="py-1.5 pr-3 text-emerald-400">{r.Close}</td>
                            <td className="py-1.5 text-slate-400">{r.Volume.toLocaleString()}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </Card>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
