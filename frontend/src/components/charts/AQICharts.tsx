import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { ForecastPoint, HistoryPoint, PollutantDetail } from '../../types/aqi';
import { formatShortDate, formatTime, getAqiMeta } from '../../utils/aqi';

export function TrendAreaChart({
  points,
  isMultiDay = false,
  height = 270,
}: {
  points: HistoryPoint[];
  isMultiDay?: boolean;
  height?: number;
}) {
  const data = points.map((p) => ({
    label: isMultiDay ? `${formatShortDate(p.observed_at)} ${formatTime(p.observed_at)}` : formatTime(p.observed_at),
    aqi: p.aqi,
    pm25: p.pm25,
    pm10: p.pm10,
  }));

  if (!data.length) {
    return (
      <div className="flex h-52 items-center justify-center text-sm text-slate-400">
        No historical observations available for this window.
      </div>
    );
  }

  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer>
        <AreaChart data={data} margin={{ top: 10, right: 12, left: -16, bottom: 0 }}>
          <defs>
            <linearGradient id="aerosenseAqiGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#0F766E" stopOpacity={0.28} />
              <stop offset="95%" stopColor="#0F766E" stopOpacity={0.01} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
          <XAxis
            dataKey="label"
            tick={{ fontSize: 11, fill: '#64748B' }}
            tickLine={false}
            axisLine={false}
            minTickGap={28}
          />
          <YAxis tick={{ fontSize: 11, fill: '#64748B' }} tickLine={false} axisLine={false} domain={[0, 'auto']} />
          <Tooltip
            contentStyle={{
              borderRadius: 12,
              border: '1px solid rgba(148,163,184,0.25)',
              background: 'rgba(15,29,38,0.94)',
              color: '#f8fafc',
              fontSize: 12,
            }}
          />
          <ReferenceLine y={100} stroke="#84CC16" strokeDasharray="4 4" strokeOpacity={0.6} />
          <ReferenceLine y={200} stroke="#EAB308" strokeDasharray="4 4" strokeOpacity={0.6} />
          <ReferenceLine y={300} stroke="#F97316" strokeDasharray="4 4" strokeOpacity={0.6} />
          <Area
            type="monotone"
            dataKey="aqi"
            name="Observed CPCB AQI"
            stroke="#0F766E"
            strokeWidth={2.4}
            fill="url(#aerosenseAqiGrad)"
            connectNulls
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SubIndexBarChart({ pollutants, height = 260 }: { pollutants: PollutantDetail[]; height?: number }) {
  const data = pollutants
    .filter((p) => p.available && p.sub_index !== null)
    .map((p) => ({
      label: p.label,
      subIndex: p.sub_index ?? 0,
      concentration: p.concentration,
      unit: p.unit,
      color: getAqiMeta(p.sub_index).color,
    }))
    .sort((a, b) => b.subIndex - a.subIndex);

  if (!data.length) {
    return (
      <div className="flex h-52 items-center justify-center text-sm text-slate-400">
        No valid pollutant sub-indices available.
      </div>
    );
  }

  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer>
        <BarChart data={data} layout="vertical" margin={{ top: 6, right: 18, left: 6, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" horizontal={false} />
          <XAxis type="number" tick={{ fontSize: 11, fill: '#64748B' }} tickLine={false} axisLine={false} domain={[0, 500]} />
          <YAxis type="category" dataKey="label" tick={{ fontSize: 12, fontWeight: 600, fill: '#64748B' }} width={52} tickLine={false} axisLine={false} />
          <Tooltip
            formatter={(val: unknown, _name: unknown, props: { payload?: { concentration?: number; unit?: string } }) => [
              `Sub-index ${val} (${props.payload?.concentration ?? '—'} ${props.payload?.unit ?? ''})`,
              'CPCB Sub-Index',
            ]}
            contentStyle={{
              borderRadius: 12,
              border: '1px solid rgba(148,163,184,0.25)',
              background: 'rgba(15,29,38,0.94)',
              color: '#f8fafc',
              fontSize: 12,
            }}
          />
          <Bar dataKey="subIndex" radius={[0, 8, 8, 0]} barSize={22}>
            {data.map((entry, idx) => (
              <Cell key={idx} fill={entry.color} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function ActualVsForecastChart({
  history,
  forecasts,
  height = 330,
}: {
  history: HistoryPoint[];
  forecasts: ForecastPoint[];
  height?: number;
}) {
  const recent = history.slice(-18).map((p) => ({
    label: formatTime(p.observed_at),
    observed: p.aqi,
    forecast: null as number | null,
    range: null as [number, number] | null,
  }));

  const lastObs = recent[recent.length - 1];
  const forecastData = forecasts.map((f) => ({
    label: `+${f.horizon_hours}h`,
    observed: null as number | null,
    forecast: f.predicted_aqi,
    range: f.lower_bound !== null && f.upper_bound !== null ? ([f.lower_bound, f.upper_bound] as [number, number]) : null,
  }));

  // Connect the forecast line seamlessly from the final observed point
  const combined = lastObs
    ? [
        ...recent,
        {
          label: 'Now',
          observed: lastObs.observed,
          forecast: lastObs.observed,
          range: lastObs.observed !== null ? ([lastObs.observed, lastObs.observed] as [number, number]) : null,
        },
        ...forecastData,
      ]
    : forecastData;

  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer>
        <ComposedChart data={combined} margin={{ top: 14, right: 18, left: -12, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
          <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#64748B' }} tickLine={false} axisLine={false} minTickGap={16} />
          <YAxis tick={{ fontSize: 11, fill: '#64748B' }} tickLine={false} axisLine={false} domain={[0, 'auto']} />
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
          <ReferenceLine x="Now" stroke="#94A3B8" strokeDasharray="4 4" />
          <Area
            type="monotone"
            dataKey="range"
            name="80% Calibrated Interval"
            fill="#0F766E"
            fillOpacity={0.14}
            stroke="none"
            connectNulls
          />
          <Line
            type="monotone"
            dataKey="observed"
            name="Observed AQI"
            stroke="#164E63"
            strokeWidth={2.5}
            dot={{ r: 2.5 }}
            connectNulls
          />
          <Line
            type="monotone"
            dataKey="forecast"
            name="ML Forecast AQI"
            stroke="#0F766E"
            strokeWidth={2.6}
            strokeDasharray="6 4"
            dot={{ r: 4, fill: '#0F766E' }}
            connectNulls
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

export function PollutantComparisonChart({ points, height = 270 }: { points: HistoryPoint[]; height?: number }) {
  const data = points.map((p) => ({
    label: formatShortDate(p.observed_at),
    pm25: p.pm25,
    pm10: p.pm10,
    no2: p.no2,
    o3: p.o3,
  }));

  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 10, right: 12, left: -16, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
          <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#64748B' }} tickLine={false} axisLine={false} minTickGap={24} />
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
          <Line type="monotone" dataKey="pm25" name="PM2.5 (µg/m³)" stroke="#0F766E" strokeWidth={2} dot={false} />
          <Line type="monotone" dataKey="pm10" name="PM10 (µg/m³)" stroke="#164E63" strokeWidth={2} dot={false} />
          <Line type="monotone" dataKey="no2" name="NO₂ (µg/m³)" stroke="#F97316" strokeWidth={1.8} dot={false} />
          <Line type="monotone" dataKey="o3" name="O₃ (µg/m³)" stroke="#EAB308" strokeWidth={1.8} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
