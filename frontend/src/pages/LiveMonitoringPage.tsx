import { useCallback, useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Clock, Database, RefreshCw } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { fetchCurrentAQI } from '../services/api';
import type { CurrentAQIResponse } from '../types/aqi';
import { formatDateTime, getAqiMeta } from '../utils/aqi';
import { SubIndexBarChart } from '../components/charts/AQICharts';
import { DataBadge, ErrorBanner, LoadingDashboard } from '../components/common/States';

const INTERVAL_OPTIONS = [
  { label: '1 min', value: 60 },
  { label: '5 min', value: 300 },
  { label: '15 min', value: 900 },
  { label: '30 min', value: 1800 },
];

export default function LiveMonitoringPage() {
  const { location, refreshIntervalSec, setRefreshIntervalSec } = useApp();
  const [data, setData] = useState<CurrentAQIResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchCurrentAQI(location);
      setData(res);
    } catch {
      setError('Unable to retrieve live pollutant readings right now.');
    } finally {
      setLoading(false);
    }
  }, [location]);

  useEffect(() => {
    load();
    const id = setInterval(load, refreshIntervalSec * 1000);
    return () => clearInterval(id);
  }, [load, refreshIntervalSec]);

  if (loading && !data) return <LoadingDashboard label="Fetching live pollutant concentrations…" />;
  if (error && !data) return <ErrorBanner message={error} onRetry={load} />;
  if (!data) return null;

  const meta = getAqiMeta(data.aqi);

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Real-Time Pollutant Telemetry</p>
          <h1 className="mt-1 font-display text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            {data.location.name} — Live Monitoring
          </h1>
          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
            <DataBadge kind={data.is_cached ? 'cached' : 'observed'} />
            <span className="inline-flex items-center gap-1">
              <Clock className="h-3.5 w-3.5" />
              Observed: {formatDateTime(data.observed_at)}
            </span>
            <span className="inline-flex items-center gap-1">
              <Database className="h-3.5 w-3.5" />
              {data.source}
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={refreshIntervalSec}
            onChange={(e) => setRefreshIntervalSec(Number(e.target.value))}
            aria-label="Auto-refresh interval"
            className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 dark:border-slate-700 dark:bg-[#132530] dark:text-slate-200"
          >
            {INTERVAL_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                Auto-refresh: {o.label}
              </option>
            ))}
          </select>
          <button type="button" onClick={load} disabled={loading} className="btn-primary">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh Now
          </button>
        </div>
      </div>

      {/* KPI Summary Strip */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="surface-card p-5">
          <div className="eyebrow">Calculated CPCB AQI</div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="font-display text-3xl font-extrabold" style={{ color: meta.color }}>
              {data.aqi ?? 'N/A'}
            </span>
            <span className="text-xs font-semibold" style={{ color: meta.color }}>{data.category}</span>
          </div>
        </div>
        <div className="surface-card p-5">
          <div className="eyebrow">Dominant Pollutant</div>
          <div className="mt-2 font-display text-2xl font-extrabold text-slate-900 dark:text-white">
            {data.dominant_pollutant_label || 'Unavailable'}
          </div>
        </div>
        <div className="surface-card p-5">
          <div className="eyebrow">Valid Pollutants</div>
          <div className="mt-2 font-display text-2xl font-extrabold text-slate-900 dark:text-white">
            {data.valid_pollutant_count} <span className="text-sm font-medium text-slate-400">/ 8 CPCB</span>
          </div>
        </div>
        <div className="surface-card p-5">
          <div className="eyebrow">Last Fetched</div>
          <div className="mt-2 text-sm font-bold text-slate-900 dark:text-white">
            {formatDateTime(data.fetched_at)}
          </div>
          <div className="text-[11px] text-slate-500">{data.is_cached ? 'Served from 5-min cache' : 'Fresh upstream fetch'}</div>
        </div>
      </div>

      {/* Sub-index chart + full pollutant breakdown */}
      <div className="grid gap-5 lg:grid-cols-5">
        <section className="surface-card p-6 lg:col-span-2">
          <p className="eyebrow">CPCB Contribution</p>
          <h2 className="mt-1 font-display text-lg font-bold text-slate-900 dark:text-white">
            Pollutant Sub-Indices
          </h2>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Overall AQI equals the maximum valid sub-index under CPCB methodology.
          </p>
          <div className="mt-4">
            <SubIndexBarChart pollutants={data.pollutants} height={280} />
          </div>
        </section>

        <section className="surface-card overflow-hidden lg:col-span-3">
          <div className="border-b border-slate-100 px-6 py-4 dark:border-slate-800">
            <p className="eyebrow">Complete CPCB Pollutant Panel</p>
            <h2 className="mt-1 font-display text-lg font-bold text-slate-900 dark:text-white">
              Concentrations & Averaging Periods
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:bg-slate-900/50 dark:text-slate-400">
                <tr>
                  <th className="px-6 py-3">Pollutant</th>
                  <th className="px-4 py-3">Concentration</th>
                  <th className="px-4 py-3">Averaging</th>
                  <th className="px-4 py-3">Sub-Index</th>
                  <th className="px-6 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {data.pollutants.map((p) => {
                  const pm = getAqiMeta(p.sub_index);
                  const isDom = data.dominant_pollutant === p.code;
                  return (
                    <tr key={p.code} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30">
                      <td className="px-6 py-3.5">
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-slate-900 dark:text-white">{p.label}</span>
                          {isDom && (
                            <span className="rounded bg-brand-primary/10 px-1.5 py-0.5 text-[10px] font-bold text-brand-primary">
                              DOMINANT
                            </span>
                          )}
                        </div>
                        <div className="text-[11px] text-slate-500">{p.full_name}</div>
                      </td>
                      <td className="px-4 py-3.5 font-semibold text-slate-900 dark:text-slate-100">
                        {p.concentration !== null ? `${p.concentration} ${p.unit}` : 'Not reported'}
                      </td>
                      <td className="px-4 py-3.5 text-xs text-slate-500">{p.averaging_period}</td>
                      <td className="px-4 py-3.5 font-bold" style={{ color: p.sub_index !== null ? pm.color : '#64748B' }}>
                        {p.sub_index !== null ? p.sub_index : '—'}
                      </td>
                      <td className="px-6 py-3.5">
                        {p.available ? (
                          <span
                            className="rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
                            style={{ backgroundColor: `${pm.color}1f`, color: pm.color }}
                          >
                            {pm.label}
                          </span>
                        ) : (
                          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-500 dark:bg-slate-800 dark:text-slate-400">
                            Unavailable
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {data.warnings.length > 0 && (
            <div className="border-t border-amber-200/70 bg-amber-50/70 px-6 py-3 text-xs text-amber-800 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-200">
              {data.warnings.join(' ')}
            </div>
          )}
        </section>
      </div>
    </motion.div>
  );
}
