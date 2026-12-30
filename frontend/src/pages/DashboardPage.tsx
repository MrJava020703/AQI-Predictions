import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowRight,
  Clock,
  Droplets,
  Gauge,
  HeartPulse,
  MapPin,
  RefreshCw,
  Thermometer,
  TrendingDown,
  TrendingUp,
  Wind,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { fetchCurrentAQI, fetchForecast, fetchHistory } from '../services/api';
import type { CurrentAQIResponse, ForecastResponse, HistoryResponse } from '../types/aqi';
import { compassDirection, formatDateTime, getAqiMeta } from '../utils/aqi';
import AQIGauge from '../components/dashboard/AQIGauge';
import { TrendAreaChart } from '../components/charts/AQICharts';
import { DataBadge, ErrorBanner, LoadingDashboard } from '../components/common/States';

function readDashboardCache<T>(key: string): T | null {
  try {
    const value = sessionStorage.getItem(key);
    return value ? (JSON.parse(value) as T) : null;
  } catch {
    return null;
  }
}

function dashboardCacheKey(kind: string, location: { latitude: number; longitude: number }) {
  return `aerosense_dashboard_${kind}_${location.latitude.toFixed(4)}_${location.longitude.toFixed(4)}`;
}

export default function DashboardPage() {
  const { location, refreshIntervalSec } = useApp();
  const [current, setCurrent] = useState<CurrentAQIResponse | null>(() => readDashboardCache(dashboardCacheKey('current', location)));
  const [history, setHistory] = useState<HistoryResponse | null>(() => readDashboardCache(dashboardCacheKey('history', location)));
  const [forecast, setForecast] = useState<ForecastResponse | null>(() => readDashboardCache(dashboardCacheKey('forecast', location)));
  const [loading, setLoading] = useState(() => !readDashboardCache(dashboardCacheKey('current', location)));
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(!readDashboardCache(dashboardCacheKey('current', location)));
    setError(null);
    try {
      const [c, h, f] = await Promise.all([
        fetchCurrentAQI(location),
        fetchHistory(location, 1),
        fetchForecast(location, 48).catch(() => null),
      ]);
      setCurrent(c);
      setHistory(h);
      setForecast(f);
      try {
        sessionStorage.setItem(dashboardCacheKey('current', location), JSON.stringify(c));
        sessionStorage.setItem(dashboardCacheKey('history', location), JSON.stringify(h));
        if (f) sessionStorage.setItem(dashboardCacheKey('forecast', location), JSON.stringify(f));
      } catch {
        // The live dashboard still works when browser storage is unavailable.
      }
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response?.data?.error?.message;
      setError(msg || 'Could not reach the AeroSense API. Ensure the backend server is running.');
    } finally {
      setLoading(false);
    }
  }, [location]);

  useEffect(() => {
    loadAll();
    const timer = setInterval(loadAll, refreshIntervalSec * 1000);
    return () => clearInterval(timer);
  }, [loadAll, refreshIntervalSec]);

  if (loading && !current) return <LoadingDashboard />;
  if (error && !current) return <ErrorBanner message={error} onRetry={loadAll} />;
  if (!current) return null;

  const meta = getAqiMeta(current.aqi);
  const majorPollutants = current.pollutants.filter((p) =>
    ['pm25', 'pm10', 'no2', 'so2', 'co', 'o3'].includes(p.code)
  );

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
      className="space-y-6"
    >
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Environmental Intelligence Overview</p>
          <h1 className="mt-1 flex items-center gap-2 font-display text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white lg:text-3xl">
            <MapPin className="h-6 w-6 text-brand-primary" />
            {current.location.name}
            {current.location.state ? (
              <span className="text-lg font-medium text-slate-400">· {current.location.state}</span>
            ) : null}
          </h1>
          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
            <DataBadge kind={current.is_cached ? 'cached' : 'observed'} />
            <span className="inline-flex items-center gap-1">
              <Clock className="h-3.5 w-3.5" />
              Observed {formatDateTime(current.observed_at)}
            </span>
            <span>·</span>
            <span>{current.standard}</span>
          </div>
        </div>

        <button
          type="button"
          onClick={loadAll}
          disabled={loading}
          className="btn-secondary"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {/* Hero Grid */}
      <div className="grid gap-5 lg:grid-cols-3">
        {/* Main AQI Card */}
        <section className="surface-card p-6 lg:col-span-2">
          <div className="flex flex-col items-center gap-6 sm:flex-row">
            <AQIGauge aqi={current.aqi} size={220} />

            <div className="flex-1 space-y-4 text-center sm:text-left">
              <div>
                <p className="eyebrow">Current Air Quality Status</p>
                <h2 className="mt-1 font-display text-2xl font-extrabold" style={{ color: meta.color }}>
                  {current.category}
                </h2>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
                  {current.is_valid_aqi
                    ? current.health_impact
                    : current.validity_reason || 'Insufficient valid pollutant readings for CPCB AQI.'}
                </p>
              </div>

              <div className="flex flex-wrap justify-center gap-2 sm:justify-start">
                <div className="surface-muted px-3 py-1.5 text-xs">
                  <span className="text-slate-500 dark:text-slate-400">Dominant: </span>
                  <span className="font-bold text-slate-900 dark:text-white">
                    {current.dominant_pollutant_label || '—'}
                  </span>
                </div>
                <div className="surface-muted px-3 py-1.5 text-xs">
                  <span className="text-slate-500 dark:text-slate-400">Valid Pollutants: </span>
                  <span className="font-bold text-slate-900 dark:text-white">{current.valid_pollutant_count} / 8</span>
                </div>
              </div>

              {/* Weather row */}
              <div className="grid grid-cols-2 gap-3 pt-1 sm:grid-cols-4">
                <div className="surface-muted flex items-center gap-2 px-3 py-2">
                  <Thermometer className="h-4 w-4 text-brand-primary" />
                  <div className="text-left">
                    <div className="text-[10px] text-slate-500">Temp</div>
                    <div className="text-xs font-bold">{current.weather.temperature ?? '—'}°C</div>
                  </div>
                </div>
                <div className="surface-muted flex items-center gap-2 px-3 py-2">
                  <Droplets className="h-4 w-4 text-sky-500" />
                  <div className="text-left">
                    <div className="text-[10px] text-slate-500">Humidity</div>
                    <div className="text-xs font-bold">{current.weather.humidity ?? '—'}%</div>
                  </div>
                </div>
                <div className="surface-muted flex items-center gap-2 px-3 py-2">
                  <Wind className="h-4 w-4 text-teal-500" />
                  <div className="text-left">
                    <div className="text-[10px] text-slate-500">Wind</div>
                    <div className="text-xs font-bold">
                      {current.weather.wind_speed ?? '—'} km/h {compassDirection(current.weather.wind_direction)}
                    </div>
                  </div>
                </div>
                <div className="surface-muted flex items-center gap-2 px-3 py-2">
                  <Gauge className="h-4 w-4 text-slate-500" />
                  <div className="text-left">
                    <div className="text-[10px] text-slate-500">Pressure</div>
                    <div className="text-xs font-bold">{current.weather.pressure ? `${Math.round(current.weather.pressure)} hPa` : '—'}</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
          <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-[11px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
            <span>Source: {current.source}</span>
            <span>Standard: {current.standard}</span>
          </div>
        </section>

        {/* Forecast Summary Card */}
        <section className="surface-card flex flex-col justify-between p-6">
          <div>
            <div className="flex items-start justify-between">
              <div>
                <p className="eyebrow">ML Forecast Summary</p>
                <h3 className="mt-1 font-display text-lg font-bold text-slate-900 dark:text-white">
                  Upcoming Air Trend
                </h3>
              </div>
              <DataBadge kind={forecast?.model.is_trained ? 'forecast' : 'unavailable'} />
            </div>

            {forecast?.model.is_trained && forecast.forecasts.length > 0 ? (
              <>
                <div className="mt-3 flex items-center gap-1.5 text-xs font-medium text-slate-600 dark:text-slate-300">
                  {forecast.trend === 'improving' ? (
                    <TrendingDown className="h-4 w-4 text-emerald-500" />
                  ) : forecast.trend === 'worsening' ? (
                    <TrendingUp className="h-4 w-4 text-red-500" />
                  ) : null}
                  Expected 24h trajectory: <span className="font-bold capitalize">{forecast.trend}</span>
                </div>
                <div className="mt-4 divide-y divide-slate-100 dark:divide-slate-800">
                  {forecast.forecasts.map((f) => (
                    <div key={f.horizon_hours} className="flex items-center justify-between py-2.5 text-sm">
                      <span className="font-medium text-slate-500 dark:text-slate-400">+{f.horizon_hours}h</span>
                      <span className="font-display font-bold text-slate-900 dark:text-white">
                        {f.predicted_aqi}
                      </span>
                      <span
                        className="rounded-full px-2 py-0.5 text-[11px] font-semibold"
                        style={{ backgroundColor: `${f.color}20`, color: f.color }}
                      >
                        {f.category}
                      </span>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <p className="mt-6 text-sm text-slate-500 dark:text-slate-400">
                ML forecasting model is not trained yet. Train the model pipeline to unlock +1h to +48h predictions.
              </p>
            )}
          </div>

          <Link
            to="/predictions"
            className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-brand-primary hover:underline"
          >
            View full forecast & uncertainty
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </section>
      </div>

      {/* Pollutant Cards */}
      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
            Major Air Pollutants
          </h2>
          <Link to="/live" className="text-xs font-semibold text-brand-primary hover:underline">
            View all & sub-indices →
          </Link>
        </div>
        <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
          {majorPollutants.map((p) => {
            const pm = getAqiMeta(p.sub_index);
            const isDom = current.dominant_pollutant === p.code;
            return (
              <div
                key={p.code}
                className={`surface-card p-4 transition hover:border-brand-primary/40 ${
                  isDom ? 'ring-1 ring-brand-primary/35' : ''
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-700 dark:text-slate-200">{p.label}</span>
                  {isDom && (
                    <span className="rounded-md bg-brand-primary/10 px-1.5 py-0.5 text-[9px] font-bold uppercase text-brand-primary">
                      Dominant
                    </span>
                  )}
                </div>
                <div className="mt-2 font-display text-2xl font-extrabold text-slate-900 dark:text-white">
                  {p.concentration !== null ? p.concentration : '—'}
                </div>
                <div className="text-[11px] text-slate-500 dark:text-slate-400">
                  {p.unit} · {p.averaging_period}
                </div>
                <div className="mt-2.5 flex items-center justify-between border-t border-slate-100 pt-2 text-[11px] dark:border-slate-800">
                  <span className="text-slate-500">Sub-index</span>
                  <span className="font-bold" style={{ color: pm.color }}>
                    {p.sub_index !== null ? p.sub_index : 'N/A'}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Bottom Grid: 24h Trend + Health Guidance */}
      <div className="grid gap-5 lg:grid-cols-3">
        <section className="surface-card p-6 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <p className="eyebrow">Observed Historical Trend</p>
              <h3 className="mt-1 font-display text-lg font-bold text-slate-900 dark:text-white">
                Last 24 Hours CPCB AQI
              </h3>
            </div>
            <Link to="/analytics" className="text-xs font-semibold text-brand-primary hover:underline">
              Explore 7d / 30d →
            </Link>
          </div>
          <TrendAreaChart points={history?.points || []} />
        </section>

        <section className="surface-card flex flex-col justify-between p-6">
          <div>
            <div className="flex items-center gap-2">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-primary/10 text-brand-primary">
                <HeartPulse className="h-5 w-5" />
              </div>
              <div>
                <p className="eyebrow">Health Guidance</p>
                <h3 className="font-display text-base font-bold text-slate-900 dark:text-white">
                  {current.recommendations.category} Advisory
                </h3>
              </div>
            </div>
            <p className="mt-4 text-sm font-medium text-slate-700 dark:text-slate-200">
              {current.recommendations.summary}
            </p>
            <ul className="mt-3 space-y-2 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
              {current.recommendations.actions.map((act, i) => (
                <li key={i} className="flex gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-primary" />
                  <span>{act}</span>
                </li>
              ))}
            </ul>
          </div>
          <Link
            to="/health"
            className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-brand-primary hover:underline"
          >
            Vulnerable group guidance
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </section>
      </div>
    </motion.div>
  );
}
