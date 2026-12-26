import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Info, LocateFixed, RefreshCw } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { fetchCurrentAQI, fetchMapCities } from '../services/api';
import type { LocationInfo, MapMarker } from '../types/aqi';
import { CPCB_CATEGORIES } from '../utils/aqi';
import AQIMap from '../components/maps/AQIMap';
import LocationSearchBar from '../components/common/LocationSearchBar';
import { ErrorBanner } from '../components/common/States';

export default function MapPage() {
  const { dark, setLocation, geolocate, geoLoading } = useApp();
  const navigate = useNavigate();
  const [markers, setMarkers] = useState<MapMarker[]>([]);
  const [note, setNote] = useState('');
  const [center, setCenter] = useState<[number, number]>([22.5, 79.0]);
  const [zoom, setZoom] = useState<number>(5);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<MapMarker | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchMapCities();
      setMarkers(res.markers);
      setNote(res.note);
    } catch {
      setError('Unable to load live map markers.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleSearchSelect = async (loc: LocationInfo) => {
    setCenter([loc.latitude, loc.longitude]);
    setZoom(8);
    try {
      const curr = await fetchCurrentAQI(loc);
      const newMarker: MapMarker = {
        location: curr.location,
        aqi: curr.aqi,
        category: curr.category,
        color: curr.color,
        dominant_pollutant_label: curr.dominant_pollutant_label,
        pm25: curr.pollutants.find((p) => p.code === 'pm25')?.concentration ?? null,
        pm10: curr.pollutants.find((p) => p.code === 'pm10')?.concentration ?? null,
        temperature: curr.weather.temperature,
        humidity: curr.weather.humidity,
        observed_at: curr.observed_at,
        source: curr.source,
      };
      setMarkers((prev) => [
        ...prev.filter((m) => Math.abs(m.location.latitude - curr.location.latitude) > 0.05 || Math.abs(m.location.longitude - curr.location.longitude) > 0.05),
        newMarker,
      ]);
      setSelected(newMarker);
    } catch {
      // ignore single fetch failure
    }
  };

  const handleGeolocate = async () => {
    const err = await geolocate();
    if (!err && navigator.geolocation) {
      navigator.geolocation.getCurrentPosition((pos) => {
        setCenter([pos.coords.latitude, pos.coords.longitude]);
        setZoom(8);
      });
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Geographical Intelligence</p>
          <h1 className="mt-1 font-display text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Interactive Air Quality Map
          </h1>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Click any marker to inspect CPCB AQI, dominant pollutant, and meteorological details.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="w-60">
            <LocationSearchBar compact showGeolocate={false} placeholder="Locate city on map…" onSelect={handleSearchSelect} />
          </div>
          <button type="button" onClick={handleGeolocate} disabled={geoLoading} className="btn-secondary">
            <LocateFixed className="h-4 w-4" />
            My Location
          </button>
          <button type="button" onClick={load} disabled={loading} className="btn-primary">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Category legend */}
      <div className="flex flex-wrap items-center gap-2">
        {CPCB_CATEGORIES.map((c) => (
          <span
            key={c.label}
            className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium dark:border-slate-800 dark:bg-[#0f1d26]"
          >
            <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: c.color }} />
            <span className="font-semibold">{c.label}</span>
            <span className="text-slate-400">{c.range}</span>
          </span>
        ))}
      </div>

      {error ? (
        <ErrorBanner message={error} onRetry={load} />
      ) : (
        <div className="surface-card p-3">
          <AQIMap
            markers={markers}
            center={center}
            zoom={zoom}
            dark={dark}
            onSelectCity={(m) => setSelected(m)}
          />
          {selected && (
            <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 px-4 py-3 dark:bg-slate-900/50">
              <div className="flex items-center gap-3">
                <span
                  className="flex h-10 min-w-[48px] items-center justify-center rounded-xl px-2 font-display text-base font-extrabold text-white"
                  style={{ backgroundColor: selected.color }}
                >
                  {selected.aqi ?? '—'}
                </span>
                <div>
                  <div className="text-sm font-bold text-slate-900 dark:text-white">{selected.location.name}</div>
                  <div className="text-xs text-slate-500">
                    {selected.category} · Dominant: {selected.dominant_pollutant_label || '—'} · PM2.5: {selected.pm25 ?? '—'} µg/m³
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => {
                  setLocation(selected.location);
                  navigate('/');
                }}
                className="btn-primary text-xs"
              >
                Open Full Dashboard
              </button>
            </div>
          )}
        </div>
      )}

      {note && (
        <div className="flex items-start gap-2 rounded-xl border border-slate-200/80 bg-white px-4 py-3 text-xs text-slate-500 dark:border-slate-800 dark:bg-[#0f1d26] dark:text-slate-400">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-brand-primary" />
          <span>{note}</span>
        </div>
      )}
    </motion.div>
  );
}
