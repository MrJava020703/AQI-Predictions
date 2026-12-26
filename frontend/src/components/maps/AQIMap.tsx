import { useEffect, useRef } from 'react';
import L from 'leaflet';
import type { MapMarker } from '../../types/aqi';
import { formatDateTime } from '../../utils/aqi';

interface Props {
  markers: MapMarker[];
  center?: [number, number];
  zoom?: number;
  dark?: boolean;
  onSelectCity?: (marker: MapMarker) => void;
}

export default function AQIMap({ markers, center = [22.5, 79.0], zoom = 5, dark = false, onSelectCity }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const tileRef = useRef<L.TileLayer | null>(null);
  const layerRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, {
      center,
      zoom,
      zoomControl: true,
      scrollWheelZoom: true,
    });
    const layerGroup = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerRef.current = layerGroup;

    return () => {
      map.remove();
      mapRef.current = null;
      layerRef.current = null;
      tileRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Use free OpenStreetMap tiles (no API key required)
  useEffect(() => {
    const map = mapRef.current;
    if (!map || tileRef.current) return;
    tileRef.current = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 19,
    }).addTo(map);
  }, []);

  // Pan map when center changes explicitly
  useEffect(() => {
    if (mapRef.current) {
      mapRef.current.setView(center, zoom, { animate: true });
    }
  }, [center[0], center[1], zoom]);

  // Render AQI markers
  useEffect(() => {
    const group = layerRef.current;
    if (!group) return;
    group.clearLayers();

    markers.forEach((m) => {
      const icon = L.divIcon({
        className: 'aerosense-marker',
        html: `<div style="
          display:flex;align-items:center;justify-content:center;
          min-width:42px;height:32px;padding:0 8px;border-radius:9999px;
          background:${m.color};color:#fff;font-weight:700;font-size:12px;
          font-family:Inter,sans-serif;border:2.5px solid rgba(255,255,255,0.92);
          box-shadow:0 4px 12px rgba(15,23,42,0.28);
        ">${m.aqi ?? '—'}</div>`,
        iconSize: [42, 32],
        iconAnchor: [21, 16],
      });

      const marker = L.marker([m.location.latitude, m.location.longitude], { icon });
      marker.bindPopup(`
        <div style="min-width:200px;font-family:Inter,sans-serif;">
          <div style="font-size:14px;font-weight:700;margin-bottom:2px;">${m.location.name}</div>
          <div style="font-size:11px;opacity:0.7;margin-bottom:8px;">${[m.location.state, m.location.country].filter(Boolean).join(', ')}</div>
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
            <span style="background:${m.color};color:#fff;padding:3px 9px;border-radius:999px;font-size:12px;font-weight:700;">AQI ${m.aqi ?? 'N/A'}</span>
            <span style="font-size:12px;font-weight:600;">${m.category}</span>
          </div>
          <div style="font-size:12px;line-height:1.55;">
            <div>PM2.5: <b>${m.pm25 ?? '—'} µg/m³</b></div>
            <div>PM10: <b>${m.pm10 ?? '—'} µg/m³</b></div>
            <div>Dominant: <b>${m.dominant_pollutant_label ?? '—'}</b></div>
            <div>Temp: <b>${m.temperature ?? '—'} °C</b> · Humidity: <b>${m.humidity ?? '—'}%</b></div>
            <div style="font-size:10px;opacity:0.65;margin-top:6px;">Observed ${formatDateTime(m.observed_at)}</div>
          </div>
        </div>
      `);
      marker.on('click', () => {
        if (onSelectCity) onSelectCity(m);
      });
      marker.addTo(group);
    });
  }, [markers, onSelectCity]);

  return (
    <div
      ref={containerRef}
      className="h-[520px] w-full rounded-2xl overflow-hidden border border-slate-200 dark:border-slate-800 z-0"
    />
  );
}
