import { AlertTriangle, RefreshCw } from 'lucide-react';

export function LoadingDashboard({ label = 'Loading live air quality intelligence…' }: { label?: string }) {
  return (
    <div className="space-y-6 animate-pulse">
      <div className="flex items-center justify-between">
        <div className="space-y-2">
          <div className="h-3 w-36 rounded bg-slate-200 dark:bg-slate-800" />
          <div className="h-8 w-64 rounded-lg bg-slate-200 dark:bg-slate-800" />
        </div>
      </div>
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="h-64 rounded-2xl bg-slate-200/80 dark:bg-slate-800/70 lg:col-span-2" />
        <div className="h-64 rounded-2xl bg-slate-200/80 dark:bg-slate-800/70" />
      </div>
      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
        {Array.from({ length: 6 }).map((_, i) => (
          <div key={i} className="h-24 rounded-2xl bg-slate-200/70 dark:bg-slate-800/60" />
        ))}
      </div>
      <p className="text-center text-xs text-slate-500 dark:text-slate-400">{label}</p>
    </div>
  );
}

export function ErrorBanner({
  title = 'Unable to load air quality data',
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="surface-card flex flex-col items-center justify-center gap-3 px-6 py-12 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-red-500/10 text-red-600 dark:text-red-400">
        <AlertTriangle className="h-6 w-6" />
      </div>
      <div>
        <h3 className="font-display text-base font-bold text-slate-900 dark:text-white">{title}</h3>
        <p className="mt-1 max-w-md text-sm text-slate-500 dark:text-slate-400">{message}</p>
      </div>
      {onRetry && (
        <button type="button" onClick={onRetry} className="btn-primary mt-1">
          <RefreshCw className="h-4 w-4" />
          Try Again
        </button>
      )}
    </div>
  );
}

export function DataBadge({
  kind,
  text,
}: {
  kind: 'observed' | 'forecast' | 'cached' | 'unavailable';
  text?: string;
}) {
  const styles = {
    observed: 'bg-emerald-500/10 text-emerald-700 border-emerald-500/25 dark:text-emerald-300',
    forecast: 'bg-teal-500/10 text-teal-700 border-teal-500/25 dark:text-teal-300',
    cached: 'bg-amber-500/10 text-amber-700 border-amber-500/25 dark:text-amber-300',
    unavailable: 'bg-slate-500/10 text-slate-600 border-slate-500/25 dark:text-slate-300',
  };
  const dots = {
    observed: 'bg-emerald-500',
    forecast: 'bg-teal-500',
    cached: 'bg-amber-500',
    unavailable: 'bg-slate-400',
  };
  const labels = {
    observed: 'Live Observed',
    forecast: 'ML Forecast',
    cached: 'Cached (<5m)',
    unavailable: 'Unavailable',
  };
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${styles[kind]}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${dots[kind]}`} />
      {text || labels[kind]}
    </span>
  );
}
