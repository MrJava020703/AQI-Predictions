import { useEffect, useRef, useState } from 'react';
import { Loader2, LocateFixed, MapPin, Search, X } from 'lucide-react';
import { searchLocations } from '../../services/api';
import { useApp } from '../../context/AppContext';
import type { LocationInfo } from '../../types/aqi';

interface Props {
  onSelect?: (loc: LocationInfo) => void;
  placeholder?: string;
  compact?: boolean;
  showGeolocate?: boolean;
}

export default function LocationSearchBar({
  onSelect,
  placeholder = 'Search city, state, or location…',
  compact = false,
  showGeolocate = true,
}: Props) {
  const { setLocation, geolocate, geoLoading } = useApp();
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<LocationInfo[]>([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const wrapperRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setResults([]);
      return;
    }
    const timer = setTimeout(async () => {
      setLoading(true);
      setErrorMsg(null);
      try {
        const res = await searchLocations(trimmed);
        setResults(res.results || []);
        setOpen(true);
      } catch {
        setErrorMsg('Search unavailable');
        setResults([]);
      } finally {
        setLoading(false);
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [query]);

  const handleChoose = (loc: LocationInfo) => {
    if (onSelect) {
      onSelect(loc);
    } else {
      setLocation(loc);
    }
    setQuery('');
    setOpen(false);
    setResults([]);
  };

  const handleGeo = async () => {
    setErrorMsg(null);
    const err = await geolocate();
    if (err) setErrorMsg(err);
  };

  return (
    <div ref={wrapperRef} className={`relative ${compact ? 'w-full max-w-xs' : 'w-full max-w-md'}`}>
      <div className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 shadow-sm transition focus-within:border-brand-primary focus-within:ring-2 focus-within:ring-brand-primary/15 dark:border-slate-700/80 dark:bg-[#132530]">
        <Search className="h-4 w-4 shrink-0 text-slate-400" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onFocus={() => results.length > 0 && setOpen(true)}
          placeholder={placeholder}
          aria-label="Search city or location"
          className="w-full min-w-0 bg-transparent py-1 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none dark:text-slate-100"
        />
        {loading && <Loader2 className="h-4 w-4 shrink-0 animate-spin text-brand-primary" />}
        {query && !loading && (
          <button
            type="button"
            onClick={() => {
              setQuery('');
              setResults([]);
              setOpen(false);
            }}
            className="rounded-md p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800"
            aria-label="Clear search"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        )}
        {showGeolocate && (
          <button
            type="button"
            onClick={handleGeo}
            disabled={geoLoading}
            title="Use my current location"
            aria-label="Use my current location"
            className="ml-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-slate-200 text-slate-600 transition hover:border-brand-primary hover:bg-brand-primary/10 hover:text-brand-primary dark:border-slate-700 dark:text-slate-300"
          >
            {geoLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <LocateFixed className="h-3.5 w-3.5" />}
          </button>
        )}
      </div>

      {errorMsg && (
        <p className="mt-1 text-xs text-red-600 dark:text-red-400">{errorMsg}</p>
      )}

      {open && (
        <div className="absolute left-0 right-0 top-full z-50 mt-2 max-h-72 overflow-y-auto rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl dark:border-slate-700 dark:bg-[#0f1d26]">
          {results.length === 0 ? (
            <div className="px-3 py-4 text-center text-xs text-slate-500 dark:text-slate-400">
              No matching locations found.
            </div>
          ) : (
            results.map((loc, idx) => (
              <button
                key={`${loc.latitude}-${loc.longitude}-${idx}`}
                type="button"
                onClick={() => handleChoose(loc)}
                className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left transition hover:bg-slate-100 dark:hover:bg-slate-800/80"
              >
                <MapPin className="h-4 w-4 shrink-0 text-brand-primary" />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">
                    {loc.name}
                  </div>
                  <div className="truncate text-xs text-slate-500 dark:text-slate-400">
                    {[loc.state, loc.country].filter(Boolean).join(', ')} · {loc.latitude.toFixed(2)}°, {loc.longitude.toFixed(2)}°
                  </div>
                </div>
              </button>
            ))
          )}
        </div>
      )}
    </div>
  );
}
