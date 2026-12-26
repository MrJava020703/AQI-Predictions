import { motion } from 'framer-motion';
import { getAqiMeta } from '../../utils/aqi';

interface AQIGaugeProps {
  aqi: number | null;
  size?: number;
}

export default function AQIGauge({ aqi, size = 210 }: AQIGaugeProps) {
  const meta = getAqiMeta(aqi);
  const clamped = aqi !== null ? Math.max(0, Math.min(500, aqi)) : 0;
  const pct = clamped / 500;

  // Semi-circular arc (240 degrees sweep from 150° to 390°)
  const cx = 110;
  const cy = 110;
  const r = 84;
  const startAngle = 150;
  const totalSweep = 240;

  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const polar = (angleDeg: number) => ({
    x: cx + r * Math.cos(toRad(angleDeg)),
    y: cy + r * Math.sin(toRad(angleDeg)),
  });

  const arcPath = (fromDeg: number, toDeg: number) => {
    const start = polar(fromDeg);
    const end = polar(toDeg);
    const largeArc = toDeg - fromDeg > 180 ? 1 : 0;
    return `M ${start.x.toFixed(2)} ${start.y.toFixed(2)} A ${r} ${r} 0 ${largeArc} 1 ${end.x.toFixed(2)} ${end.y.toFixed(2)}`;
  };

  const trackPath = arcPath(startAngle, startAngle + totalSweep);
  const valueAngle = startAngle + Math.max(0.015, pct) * totalSweep;
  const valuePath = arcPath(startAngle, valueAngle);

  return (
    <div className="relative flex flex-col items-center justify-center" style={{ width: size, height: size * 0.86 }}>
      <svg viewBox="0 0 220 190" className="w-full h-full overflow-visible" aria-label={`CPCB AQI gauge: ${aqi ?? 'unavailable'}`}>
        <path
          d={trackPath}
          fill="none"
          stroke="currentColor"
          className="text-slate-200 dark:text-slate-800"
          strokeWidth="16"
          strokeLinecap="round"
        />
        {aqi !== null && (
          <motion.path
            d={valuePath}
            fill="none"
            stroke={meta.color}
            strokeWidth="16"
            strokeLinecap="round"
            initial={{ opacity: 0.25 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.65, ease: 'easeOut' }}
          />
        )}
        {/* Scale ticks */}
        <text x="24" y="168" className="fill-slate-400 text-[10px] font-medium">0</text>
        <text x="180" y="168" className="fill-slate-400 text-[10px] font-medium">500</text>
      </svg>
      <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center pt-3">
        <span className="eyebrow">CPCB AQI</span>
        <span className="font-display text-5xl font-extrabold tracking-tight text-slate-900 dark:text-white leading-none mt-1">
          {aqi !== null ? aqi : '—'}
        </span>
        <span
          className="mt-2 rounded-full px-2.5 py-0.5 text-[11px] font-bold"
          style={{ backgroundColor: `${meta.color}20`, color: meta.color }}
        >
          {meta.label}
        </span>
      </div>
    </div>
  );
}
