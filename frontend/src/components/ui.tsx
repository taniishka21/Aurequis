import React from 'react';
import { AlertTriangle, CheckCircle2, Info, Loader2, XCircle } from 'lucide-react';

export const Card: React.FC<{
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}> = ({ title, subtitle, action, children, className = '' }) => (
  <section
    className={`rounded-md border border-slate-800/90 bg-[#0C121D] shadow-sm ${className}`}
  >
    {(title || action) && (
      <header className="flex items-start justify-between gap-3 border-b border-slate-800/80 px-4 py-3">
        <div>
          {title && <h2 className="text-sm font-semibold tracking-wide text-slate-100">{title}</h2>}
          {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}
        </div>
        {action && <div className="shrink-0">{action}</div>}
      </header>
    )}
    <div className="p-4">{children}</div>
  </section>
);

export const MetricTile: React.FC<{
  label: string;
  value: string | number;
  hint?: string;
  tone?: 'neutral' | 'positive' | 'negative' | 'warning' | 'info';
  mono?: boolean;
}> = ({ label, value, hint, tone = 'neutral', mono = true }) => {
  const toneClass = {
    neutral: 'text-slate-100',
    positive: 'text-emerald-400',
    negative: 'text-red-400',
    warning: 'text-amber-400',
    info: 'text-blue-400',
  }[tone];

  return (
    <div className="rounded-md border border-slate-800/90 bg-[#0D1422] px-4 py-3">
      <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">{label}</div>
      <div
        className={`mt-1.5 text-xl font-semibold ${toneClass} ${
          mono ? 'font-mono tabular-nums' : ''
        }`}
      >
        {value}
      </div>
      {hint && <div className="mt-1 text-[11px] text-slate-500">{hint}</div>}
    </div>
  );
};

export const Badge: React.FC<{
  variant?: 'neutral' | 'positive' | 'negative' | 'warning' | 'info';
  children: React.ReactNode;
}> = ({ variant = 'neutral', children }) => {
  const styles = {
    neutral: 'border-slate-700 bg-slate-800/70 text-slate-300',
    positive: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300',
    negative: 'border-red-500/30 bg-red-500/10 text-red-300',
    warning: 'border-amber-500/30 bg-amber-500/10 text-amber-300',
    info: 'border-blue-500/30 bg-blue-500/10 text-blue-300',
  }[variant];

  return (
    <span
      className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium tracking-wide ${styles}`}
    >
      {children}
    </span>
  );
};

export const SignalBadge: React.FC<{ signal: string }> = ({ signal }) => {
  const normalized = signal.toUpperCase();
  if (normalized === 'POSITIVE') return <Badge variant="positive">RESEARCH POSITIVE</Badge>;
  if (normalized === 'NEGATIVE') return <Badge variant="negative">RESEARCH NEGATIVE</Badge>;
  if (normalized === 'INSUFFICIENT_DATA')
    return <Badge variant="warning">INSUFFICIENT DATA</Badge>;
  return <Badge variant="neutral">NEUTRAL</Badge>;
};

export const Button: React.FC<
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: 'primary' | 'secondary' | 'danger' | 'ghost';
    loading?: boolean;
  }
> = ({ variant = 'primary', loading = false, disabled, className = '', children, ...props }) => {
  const styles = {
    primary: 'bg-emerald-600 text-white hover:bg-emerald-500 border border-emerald-500/50',
    secondary: 'bg-slate-800 text-slate-200 hover:bg-slate-700 border border-slate-700',
    danger: 'bg-red-900/50 text-red-200 hover:bg-red-800/60 border border-red-700/60',
    ghost: 'bg-transparent text-slate-300 hover:bg-slate-800/70 border border-transparent',
  }[variant];

  return (
    <button
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 rounded px-3.5 py-2 text-xs font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${styles} ${className}`}
      {...props}
    >
      {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
      {children}
    </button>
  );
};

export const LoadingState: React.FC<{ message?: string }> = ({ message = 'Running computation...' }) => (
  <div className="flex items-center justify-center gap-2.5 rounded-md border border-slate-800/80 bg-[#0C121D] py-10 text-xs text-slate-400">
    <Loader2 className="h-4 w-4 animate-spin text-emerald-400" />
    <span>{message}</span>
  </div>
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ title, description, action }) => (
  <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-slate-800 bg-[#0A101A] px-6 py-10 text-center">
    <Info className="h-6 w-6 text-slate-500" />
    <h3 className="mt-3 text-sm font-medium text-slate-200">{title}</h3>
    <p className="mt-1 max-w-md text-xs text-slate-400">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const ErrorBanner: React.FC<{ message: string }> = ({ message }) => (
  <div className="flex items-start gap-2.5 rounded-md border border-red-500/40 bg-red-950/30 px-3.5 py-2.5 text-xs text-red-200">
    <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
    <span>{message}</span>
  </div>
);

export const SampleDataBanner: React.FC<{ source?: string }> = ({ source }) => (
  <div className="flex items-center gap-2 rounded-md border border-amber-500/40 bg-amber-950/25 px-3 py-2 text-xs text-amber-200">
    <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
    <span>
      <strong>SAMPLE / ILLUSTRATIVE DATA</strong>
      {source ? ` — Source: ${source}. ` : ' — '}
      Synthetic research dataset for academic demonstration only. Not live market quotes.
    </span>
  </div>
);

export const DisclaimerBanner: React.FC = () => (
  <div className="flex items-center gap-2 rounded border border-slate-800 bg-[#0A0F19] px-3 py-1.5 text-[11px] text-slate-400">
    <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
    <span>
      <strong>Research Prototype Only:</strong> Outputs represent historical statistical hypotheses, not
      financial advice or return guarantees. No live brokerage execution.
    </span>
  </div>
);
