export interface AQICategoryMeta {
  label: string;
  color: string;
  bgClass: string;
  textClass: string;
  borderClass: string;
  range: string;
  impact: string;
}

export const CPCB_CATEGORIES: AQICategoryMeta[] = [
  {
    label: 'Good',
    color: '#16A34A',
    bgClass: 'bg-emerald-500/12 dark:bg-emerald-500/20',
    textClass: 'text-emerald-700 dark:text-emerald-300',
    borderClass: 'border-emerald-500/30',
    range: '0–50',
    impact: 'Minimal impact',
  },
  {
    label: 'Satisfactory',
    color: '#84CC16',
    bgClass: 'bg-lime-500/12 dark:bg-lime-500/20',
    textClass: 'text-lime-700 dark:text-lime-300',
    borderClass: 'border-lime-500/30',
    range: '51–100',
    impact: 'Minor breathing discomfort to sensitive people',
  },
  {
    label: 'Moderate',
    color: '#EAB308',
    bgClass: 'bg-amber-500/12 dark:bg-amber-500/20',
    textClass: 'text-amber-700 dark:text-amber-300',
    borderClass: 'border-amber-500/30',
    range: '101–200',
    impact: 'Breathing discomfort to people with lung, asthma, and heart conditions',
  },
  {
    label: 'Poor',
    color: '#F97316',
    bgClass: 'bg-orange-500/12 dark:bg-orange-500/20',
    textClass: 'text-orange-700 dark:text-orange-300',
    borderClass: 'border-orange-500/30',
    range: '201–300',
    impact: 'Breathing discomfort to most people on prolonged exposure',
  },
  {
    label: 'Very Poor',
    color: '#DC2626',
    bgClass: 'bg-red-500/12 dark:bg-red-500/20',
    textClass: 'text-red-700 dark:text-red-300',
    borderClass: 'border-red-500/30',
    range: '301–400',
    impact: 'Respiratory illness on prolonged exposure',
  },
  {
    label: 'Severe',
    color: '#7F1D1D',
    bgClass: 'bg-rose-950/15 dark:bg-rose-900/35',
    textClass: 'text-rose-900 dark:text-rose-200',
    borderClass: 'border-rose-800/40',
    range: '401–500',
    impact: 'Serious respiratory effects even on healthy people',
  },
];

export function getAqiMeta(aqi: number | null | undefined): AQICategoryMeta {
  if (aqi === null || aqi === undefined || Number.isNaN(aqi)) {
    return {
      label: 'AQI unavailable',
      color: '#64748B',
      bgClass: 'bg-slate-500/10 dark:bg-slate-500/20',
      textClass: 'text-slate-600 dark:text-slate-300',
      borderClass: 'border-slate-500/25',
      range: '—',
      impact: 'Insufficient valid pollutant readings to calculate CPCB AQI.',
    };
  }
  if (aqi <= 50) return CPCB_CATEGORIES[0];
  if (aqi <= 100) return CPCB_CATEGORIES[1];
  if (aqi <= 200) return CPCB_CATEGORIES[2];
  if (aqi <= 300) return CPCB_CATEGORIES[3];
  if (aqi <= 400) return CPCB_CATEGORIES[4];
  return CPCB_CATEGORIES[5];
}

export function formatTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatShortDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleDateString([], { month: 'short', day: 'numeric' });
}

export function compassDirection(deg: number | null | undefined): string {
  if (deg === null || deg === undefined || Number.isNaN(deg)) return '—';
  const dirs = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
  return dirs[Math.round(deg / 45) % 8];
}
