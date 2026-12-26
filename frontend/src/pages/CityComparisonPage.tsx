import { useCallback, useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { MapPin, Thermometer, X } from 'lucide-react';
import { compareCities } from '../services/api';
import type { CompareCityItem, LocationInfo } from '../types/aqi';
import { formatTime, getAqiMeta } from '../utils/aqi';
import LocationSearchBar from '../components/common/LocationSearchBar';
import { ErrorBanner, LoadingDashboard } from '../components/common/States';

const INITIAL_CITIES: LocationInfo[] = [
  { name: 'New Delhi', state: 'Delhi', country: 'India', latitude: 28.6139, longitude: 77.209 },
  { name: 'Mumbai', state: 'Maharashtra', country: 'India', latitude: 19.076, longitude: 72.8777 },
  { name: 'Bengaluru', state: 'Karnataka', country: 'India', latitude: 12.9716, longitude: 77.5946 },
  { name: 'Kolkata', state: 'West Bengal', country: 'India', latitude: 22.5726, longitude: 88.3639 },
];

const SERIES_COLORS = ['#0F766E', '#F97316', '#2563EB', '#DC2626'];

export default function CityComparisonPage() {
  const [selected, setSelected] = useState<LocationInfo[]>(INITIAL_CITIES);
  const [items, setItems] = useState<CompareCityItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (locs: LocationInfo[]) => {
    if (!locs.length) {
      setItems([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await compareCities(locs);
      setItems(res.cities.filter((c) => !c.error));
    } catch {
      setError('Unable to fetch comparison data right now.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load(selected);
  }, [selected, load]);

  const handleAdd = (loc: LocationInfo) => {
    if (selected.length >= 4) return;
    if (selected.some((c) => Math.abs(c.latitude - loc.latitude) < 0.05 && Math.abs(c.longitude - loc.longitude) < 0.05)) {
      return;
    }
    setSelected((prev) => [...prev, loc]);
  };

  const handleRemove = (idx: number) => {
    setSelected((prev) => prev.filter((_, i) => i !== idx));
  };

  // Build aligned 24-hour multi-city trend dataset
  const trendData = (() => {
    const first = items.find((it) => it.trend_24h && it.trend_24h.length > 0);
    if (!first || !first.trend_24h) return [];
    return first.trend_24h.map((pt, idx) => {
      const row: Record<string, string | number | null> = { label: formatTime(pt.observed_at) };
      items.forEach((city) => {
        row[city.location.name] = city.trend_24h?.[idx]?.aqi ?? null;
      });
      return row;
    });
  })();

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Multi-City Environmental Benchmark</p>
          <h1 className="mt-1 font-display text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Compare Cities (Up to 4)
          </h1>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Side-by-side live CPCB AQI, particulate concentrations, temperature, and 24-hour trends.
          </p>
        </div>

        <div className="w-full max-w-xs">
          <LocationSearchBar
            compact
            showGeolocate={false}
            placeholder={selected.length >= 4 ? 'Max 4 cities selected' : 'Add city to compare…'}
            onSelect={handleAdd}
          />
        </div>
      </div>

      {/* Selected chips */}
      <div className="flex flex-wrap gap-2">
        {selected.map((loc, idx) => (
          <span
            key={`${loc.name}-${idx}`}
            className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-semibold text-slate-700 shadow-sm dark:border-slate-700 dark:bg-[#132530] dark:text-slate-200"
          >
            <span className="h-2 w-2 rounded-full" style={{ backgroundColor: SERIES_COLORS[idx % SERIES_COLORS.length] }} />
            {loc.name}
            {selected.length > 1 && (
              <button
                type="button"
                onClick={() => handleRemove(idx)}
                className="ml-0.5 rounded-full p-0.5 hover:bg-slate-100 dark:hover:bg-slate-800"
                aria-label={`Remove ${loc.name}`}
              >
                <X className="h-3 w-3" />
              </button>
            )}
          </span>
        ))}
      </div>

      {loading && items.length === 0 ? (
        <LoadingDashboard label="Comparing live air quality across cities…" />
      ) : error ? (
        <ErrorBanner message={error} onRetry={() => load(selected)} />
      ) : (
        <>
          {/* City Cards */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {items.map((city, idx) => {
              const meta = getAqiMeta(city.aqi);
              const pm25 = city.pollutants.find((p) => p.code === 'pm25')?.concentration;
              const pm10 = city.pollutants.find((p) => p.code === 'pm10')?.concentration;
              return (
                <div key={`${city.location.name}-${idx}`} className="surface-card p-5 space-y-3">
                  <div className="flex items-start justify-between">
                    <div>
                      <div className="flex items-center gap-1.5 font-display text-base font-bold text-slate-900 dark:text-white">
                        <MapPin className="h-4 w-4" style={{ color: SERIES_COLORS[idx % SERIES_COLORS.length] }} />
                        {city.location.name}
                      </div>
                      <div className="text-[11px] text-slate-500">{city.location.state || city.location.country}</div>
                    </div>
                    <span
                      className="rounded-full px-2 py-0.5 text-[10px] font-bold"
                      style={{ backgroundColor: `${meta.color}20`, color: meta.color }}
                    >
                      {city.category}
                    </span>
                  </div>

                  <div className="flex items-baseline gap-2">
                    <span className="font-display text-4xl font-extrabold" style={{ color: meta.color }}>
                      {city.aqi ?? '—'}
                    </span>
                    <span className="text-xs font-medium text-slate-400">CPCB AQI</span>
                  </div>

                  <div className="grid grid-cols-2 gap-2 border-t border-slate-100 pt-3 text-xs dark:border-slate-800">
                    <div>
                      <span className="text-slate-500">PM2.5</span>
                      <div className="font-bold">{pm25 ?? '—'} µg/m³</div>
                    </div>
                    <div>
                      <span className="text-slate-500">PM10</span>
                      <div className="font-bold">{pm10 ?? '—'} µg/m³</div>
                    </div>
                    <div>
                      <span className="text-slate-500">Dominant</span>
                      <div className="font-bold">{city.dominant_pollutant_label ?? '—'}</div>
                    </div>
                    <div>
                      <span className="inline-flex items-center gap-1 text-slate-500">
                        <Thermometer className="h-3 w-3" /> Temp
                      </span>
                      <div className="font-bold">{city.weather.temperature ?? '—'}°C</div>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* 24h Trend Overlay */}
          <section className="surface-card p-6">
            <p className="eyebrow">24-Hour Overlay</p>
            <h2 className="mt-1 font-display text-lg font-bold text-slate-900 dark:text-white">
              Hourly CPCB AQI Comparison
            </h2>
            <div className="mt-4 h-[320px] w-full">
              <ResponsiveContainer>
                <LineChart data={trendData} margin={{ top: 10, right: 16, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#64748B' }} tickLine={false} axisLine={false} />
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
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  {items.map((city, idx) => (
                    <Line
                      key={city.location.name}
                      type="monotone"
                      dataKey={city.location.name}
                      stroke={SERIES_COLORS[idx % SERIES_COLORS.length]}
                      strokeWidth={2.4}
                      dot={false}
                      connectNulls
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>
        </>
      )}
    </motion.div>
  );
}
