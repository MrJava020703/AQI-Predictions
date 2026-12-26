import { useCallback, useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useApp } from '../context/AppContext';
import { fetchAnalyticsSummary, fetchHistory } from '../services/api';
import type { AnalyticsSummaryResponse, HistoryResponse } from '../types/aqi';
import { CPCB_CATEGORIES } from '../utils/aqi';
import { PollutantComparisonChart, TrendAreaChart } from '../components/charts/AQICharts';
import { ErrorBanner, LoadingDashboard } from '../components/common/States';

const WINDOWS = [
  { label: '24 Hours', days: 1 },
  { label: '7 Days', days: 7 },
  { label: '30 Days', days: 30 },
];

export default function AnalyticsPage() {
  const { location } = useApp();
  const [days, setDays] = useState<number>(7);
  const [history, setHistory] = useState<HistoryResponse | null>(null);
  const [summary, setSummary] = useState<AnalyticsSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [h, s] = await Promise.all([
        fetchHistory(location, days),
        fetchAnalyticsSummary(location),
      ]);
      setHistory(h);
      setSummary(s);
    } catch {
      setError('Unable to load historical air quality data for this location.');
    } finally {
      setLoading(false);
    }
  }, [location, days]);

  useEffect(() => {
    load();
  }, [load]);

  if (loading && !history) return <LoadingDashboard label="Loading historical analytics…" />;
  if (error && !history) return <ErrorBanner message={error} onRetry={load} />;
  if (!history) return null;

  const distData = CPCB_CATEGORIES.map((c) => ({
    name: c.label,
    hours: summary?.category_distribution_30d?.[c.label] || 0,
    color: c.color,
  }));

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Historical Analytics</p>
          <h1 className="mt-1 font-display text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            {history.location.name} — Trends & Summary
          </h1>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Source: {history.source} · {history.available_count} hourly observations in window
          </p>
        </div>

        <div className="flex items-center gap-1 rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-700 dark:bg-[#132530]">
          {WINDOWS.map((w) => (
            <button
              key={w.days}
              type="button"
              onClick={() => setDays(w.days)}
              className={`rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                days === w.days
                  ? 'bg-brand-primary text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'
              }`}
            >
              {w.label}
            </button>
          ))}
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="surface-card p-5">
          <div className="eyebrow">Average AQI ({history.range_label})</div>
          <div className="mt-2 font-display text-3xl font-extrabold text-brand-primary">
            {history.summary.avg_aqi ?? '—'}
          </div>
          <div className="mt-1 text-[11px] text-slate-500">PM2.5 avg: {history.summary.avg_pm25 ?? '—'} µg/m³</div>
        </div>
        <div className="surface-card p-5">
          <div className="eyebrow">Highest AQI</div>
          <div className="mt-2 font-display text-3xl font-extrabold text-red-600 dark:text-red-400">
            {history.summary.max_aqi ?? '—'}
          </div>
          <div className="mt-1 text-[11px] text-slate-500">Peak in {history.range_label} window</div>
        </div>
        <div className="surface-card p-5">
          <div className="eyebrow">Lowest AQI</div>
          <div className="mt-2 font-display text-3xl font-extrabold text-emerald-600 dark:text-emerald-400">
            {history.summary.min_aqi ?? '—'}
          </div>
          <div className="mt-1 text-[11px] text-slate-500">Cleanest hour recorded</div>
        </div>
        <div className="surface-card p-5">
          <div className="eyebrow">30-Day Monthly Avg</div>
          <div className="mt-2 font-display text-3xl font-extrabold text-slate-900 dark:text-white">
            {summary?.window_30d.avg_aqi ?? '—'}
          </div>
          <div className="mt-1 text-[11px] text-slate-500">
            Dominant: {summary?.window_30d.dominant_pollutant || '—'}
          </div>
        </div>
      </div>

      {/* Main AQI History */}
      <section className="surface-card p-6">
        <div className="mb-4">
          <p className="eyebrow">CPCB AQI Time Series</p>
          <h2 className="mt-1 font-display text-lg font-bold text-slate-900 dark:text-white">
            {history.range_label} Air Quality Trend
          </h2>
        </div>
        <TrendAreaChart points={history.points} isMultiDay={days > 1} height={300} />
      </section>

      {/* Pollutant Comparison + 30d Category Distribution */}
      <div className="grid gap-5 lg:grid-cols-5">
        <section className="surface-card p-6 lg:col-span-3">
          <p className="eyebrow">Multi-Pollutant Dynamics</p>
          <h2 className="mt-1 font-display text-lg font-bold text-slate-900 dark:text-white">
            Pollutant Concentration Comparison
          </h2>
          <div className="mt-4">
            <PollutantComparisonChart points={history.points} height={270} />
          </div>
        </section>

        <section className="surface-card p-6 lg:col-span-2">
          <p className="eyebrow">30-Day Exposure Profile</p>
          <h2 className="mt-1 font-display text-lg font-bold text-slate-900 dark:text-white">
            Hours by CPCB Category
          </h2>
          <div className="mt-4 h-[270px] w-full">
            <ResponsiveContainer>
              <BarChart data={distData} margin={{ top: 10, right: 10, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#64748B' }} tickLine={false} axisLine={false} />
                <YAxis tick={{ fontSize: 11, fill: '#64748B' }} tickLine={false} axisLine={false} />
                <Tooltip
                  contentStyle={{
                    borderRadius: 12,
                    border: '1px solid rgba(148,163,184,0.25)',
                    background: 'rgba(15,29,38,0.95)',
                    color: '#f8fafc',
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="hours" name="Hours" radius={[6, 6, 0, 0]}>
                  {distData.map((d, i) => (
                    <Cell key={i} fill={d.color} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>
    </motion.div>
  );
}
