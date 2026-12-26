import { useCallback, useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { AlertCircle, BrainCircuit, CheckCircle2, TrendingDown, TrendingUp } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { fetchForecast, fetchHistory } from '../services/api';
import type { ForecastResponse, HistoryResponse } from '../types/aqi';
import { formatDateTime, getAqiMeta } from '../utils/aqi';
import { ActualVsForecastChart } from '../components/charts/AQICharts';
import { DataBadge, ErrorBanner, LoadingDashboard } from '../components/common/States';

const HORIZON_OPTIONS = [1, 6, 12, 24, 48];

export default function PredictionPage() {
  const { location } = useApp();
  const [horizon, setHorizon] = useState<number>(48);
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [history, setHistory] = useState<HistoryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [f, h] = await Promise.all([
        fetchForecast(location, horizon),
        fetchHistory(location, 1),
      ]);
      setForecast(f);
      setHistory(h);
    } catch {
      setError('Could not generate ML forecast for this location.');
    } finally {
      setLoading(false);
    }
  }, [location, horizon]);

  useEffect(() => {
    load();
  }, [load]);

  if (loading && !forecast) return <LoadingDashboard label="Running trained ML forecasting models…" />;
  if (error && !forecast) return <ErrorBanner message={error} onRetry={load} />;
  if (!forecast) return null;

  const obsMeta = getAqiMeta(forecast.observed_aqi);

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Machine Learning Forecasting Engine</p>
          <h1 className="mt-1 font-display text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            {forecast.location.name} — AQI Forecast
          </h1>
          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
            <DataBadge kind={forecast.model.is_trained ? 'forecast' : 'unavailable'} />
            <span>Model {forecast.model.model_version}</span>
            <span>·</span>
            <span>Based on observed reading {formatDateTime(forecast.observed_at)}</span>
          </div>
        </div>

        {/* Horizon Selector */}
        <div className="flex items-center gap-1 rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-700 dark:bg-[#132530]">
          {HORIZON_OPTIONS.map((h) => (
            <button
              key={h}
              type="button"
              onClick={() => setHorizon(h)}
              className={`rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                horizon === h
                  ? 'bg-brand-primary text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'
              }`}
            >
              +{h}h
            </button>
          ))}
        </div>
      </div>

      {/* Main Forecast Chart + Observed Summary */}
      <div className="grid gap-5 lg:grid-cols-4">
        <section className="surface-card p-6 lg:col-span-3">
          <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
            <div>
              <p className="eyebrow">Observed vs Predicted Trajectory</p>
              <h2 className="mt-1 font-display text-lg font-bold text-slate-900 dark:text-white">
                Next {horizon} Hours Forecast with 80% Calibrated Interval
              </h2>
            </div>
            <div className="flex items-center gap-2 text-xs font-semibold">
              {forecast.trend === 'improving' && (
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/10 px-2.5 py-1 text-emerald-700 dark:text-emerald-300">
                  <TrendingDown className="h-3.5 w-3.5" /> Improving
                </span>
              )}
              {forecast.trend === 'worsening' && (
                <span className="inline-flex items-center gap-1 rounded-full bg-red-500/10 px-2.5 py-1 text-red-700 dark:text-red-300">
                  <TrendingUp className="h-3.5 w-3.5" /> Worsening
                </span>
              )}
              {forecast.trend === 'stable' && (
                <span className="inline-flex items-center gap-1 rounded-full bg-slate-500/10 px-2.5 py-1 text-slate-600 dark:text-slate-300">
                  Stable
                </span>
              )}
            </div>
          </div>

          {forecast.model.is_trained && forecast.forecasts.length > 0 ? (
            <ActualVsForecastChart history={history?.points || []} forecasts={forecast.forecasts} height={330} />
          ) : (
            <div className="flex h-72 flex-col items-center justify-center gap-2 text-center text-sm text-slate-500">
              <AlertCircle className="h-8 w-8 text-amber-500" />
              <p className="font-semibold">ML Model Not Yet Trained</p>
              <p className="max-w-md text-xs">
                AeroSense never manufactures fake forecasts. Run the training pipeline to enable predictions.
              </p>
            </div>
          )}
        </section>

        {/* Side Model Info Card */}
        <section className="surface-card flex flex-col justify-between p-6">
          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-primary/10 text-brand-primary">
                <BrainCircuit className="h-5 w-5" />
              </div>
              <div>
                <p className="eyebrow">Observed Baseline</p>
                <div className="flex items-baseline gap-2">
                  <span className="font-display text-2xl font-extrabold" style={{ color: obsMeta.color }}>
                    {forecast.observed_aqi ?? '—'}
                  </span>
                  <span className="text-xs font-semibold" style={{ color: obsMeta.color }}>
                    {forecast.observed_category}
                  </span>
                </div>
              </div>
            </div>

            <div className="border-t border-slate-100 pt-4 dark:border-slate-800 space-y-2.5 text-xs">
              <div className="flex justify-between">
                <span className="text-slate-500">Version</span>
                <span className="font-bold text-slate-900 dark:text-white">{forecast.model.model_version}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Avg MAE</span>
                <span className="font-bold text-slate-900 dark:text-white">{forecast.model.mae ?? '—'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Avg RMSE</span>
                <span className="font-bold text-slate-900 dark:text-white">{forecast.model.rmse ?? '—'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Avg Test R²</span>
                <span className="font-bold text-emerald-600 dark:text-emerald-400">
                  {forecast.model.r2 !== null ? forecast.model.r2.toFixed(3) : '—'}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Training Rows</span>
                <span className="font-bold text-slate-900 dark:text-white">
                  {forecast.model.training_records.toLocaleString()}
                </span>
              </div>
            </div>
          </div>

          <div className="mt-4 rounded-xl bg-slate-50 p-3 text-[11px] leading-relaxed text-slate-600 dark:bg-slate-900/60 dark:text-slate-400">
            <span className="font-semibold text-slate-700 dark:text-slate-200">Note:</span>{' '}
            {forecast.model.limitation_note}
          </div>
        </section>
      </div>

      {/* Horizon Cards */}
      {forecast.forecasts.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {forecast.forecasts.map((f) => (
            <div key={f.horizon_hours} className="surface-card p-5">
              <div className="flex items-center justify-between">
                <span className="eyebrow">+{f.horizon_hours} Hours</span>
                <span
                  className="rounded-full px-2 py-0.5 text-[10px] font-bold"
                  style={{ backgroundColor: `${f.color}20`, color: f.color }}
                >
                  {f.category}
                </span>
              </div>
              <div className="mt-2 font-display text-3xl font-extrabold text-slate-900 dark:text-white">
                {f.predicted_aqi}
              </div>
              <div className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
                {f.lower_bound !== null && f.upper_bound !== null
                  ? `80% interval: ${f.lower_bound}–${f.upper_bound}`
                  : 'Point forecast'}
              </div>
              <div className="mt-2 text-[10px] text-slate-400">
                For {formatDateTime(f.predicted_for)}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Horizon-by-Horizon Validation Metrics Table */}
      {forecast.model.horizon_metrics && (
        <section className="surface-card overflow-hidden">
          <div className="border-b border-slate-100 px-6 py-4 dark:border-slate-800">
            <p className="eyebrow">Chronological Held-Out Evaluation</p>
            <h3 className="mt-1 font-display text-lg font-bold text-slate-900 dark:text-white">
              Model Performance by Horizon (70/15/15 Split)
            </h3>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              {forecast.model.evaluation_method}
            </p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:bg-slate-900/50 dark:text-slate-400">
                <tr>
                  <th className="px-6 py-3">Horizon</th>
                  <th className="px-4 py-3">Selected Algorithm</th>
                  <th className="px-4 py-3">MAE</th>
                  <th className="px-4 py-3">RMSE</th>
                  <th className="px-4 py-3">Baseline RMSE</th>
                  <th className="px-4 py-3">Test R²</th>
                  <th className="px-6 py-3">Train Rows</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {Object.values(forecast.model.horizon_metrics)
                  .sort((a, b) => a.horizon_hours - b.horizon_hours)
                  .map((hm) => (
                    <tr key={hm.horizon_hours} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30">
                      <td className="px-6 py-3 font-bold">+{hm.horizon_hours}h</td>
                      <td className="px-4 py-3">
                        <span className="inline-flex items-center gap-1.5 font-medium text-brand-primary">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          {hm.algorithm}
                        </span>
                      </td>
                      <td className="px-4 py-3">{hm.mae}</td>
                      <td className="px-4 py-3 font-semibold">{hm.rmse}</td>
                      <td className="px-4 py-3 text-slate-500">{hm.baseline_rmse}</td>
                      <td className="px-4 py-3 font-bold text-emerald-600 dark:text-emerald-400">
                        {hm.r2.toFixed(3)}
                      </td>
                      <td className="px-6 py-3 text-slate-500">{hm.training_records.toLocaleString()}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </motion.div>
  );
}
