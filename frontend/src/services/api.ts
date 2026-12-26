import axios from 'axios';
import type {
  AnalyticsSummaryResponse,
  CompareCityItem,
  CurrentAQIResponse,
  ForecastResponse,
  HealthRecommendations,
  HistoryResponse,
  LocationInfo,
  MapMarker,
  ModelMeta,
} from '../types/aqi';

const API_BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api/v1';

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 20000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('aerosense_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export async function searchLocations(query: string): Promise<{ source: string; results: LocationInfo[] }> {
  const { data } = await api.get('/locations/search', { params: { q: query, limit: 8 } });
  return data;
}

export async function fetchDefaultLocations(): Promise<LocationInfo[]> {
  const { data } = await api.get('/locations/defaults');
  return data;
}

export async function fetchCurrentAQI(loc: LocationInfo): Promise<CurrentAQIResponse> {
  const { data } = await api.get('/aqi/current', {
    params: {
      latitude: loc.latitude,
      longitude: loc.longitude,
      name: loc.name,
      state: loc.state || undefined,
      country: loc.country,
    },
  });
  return data;
}

export async function fetchHistory(loc: LocationInfo, days: number): Promise<HistoryResponse> {
  const { data } = await api.get('/aqi/history', {
    params: {
      latitude: loc.latitude,
      longitude: loc.longitude,
      days,
      name: loc.name,
    },
  });
  return data;
}

export async function fetchForecast(loc: LocationInfo, horizon = 48): Promise<ForecastResponse> {
  const { data } = await api.get('/aqi/forecast', {
    params: {
      latitude: loc.latitude,
      longitude: loc.longitude,
      horizon,
      name: loc.name,
    },
  });
  return data;
}

export async function fetchAnalyticsSummary(loc: LocationInfo): Promise<AnalyticsSummaryResponse> {
  const { data } = await api.get('/analytics/summary', {
    params: {
      latitude: loc.latitude,
      longitude: loc.longitude,
      name: loc.name,
    },
  });
  return data;
}

export async function compareCities(locations: LocationInfo[]): Promise<{ standard: string; cities: CompareCityItem[] }> {
  const { data } = await api.post('/cities/compare', {
    locations: locations.map((l) => ({
      name: l.name,
      state: l.state,
      country: l.country,
      latitude: l.latitude,
      longitude: l.longitude,
    })),
  });
  return data;
}

export async function fetchMapCities(): Promise<{ note: string; markers: MapMarker[] }> {
  const { data } = await api.get('/map/cities');
  return data;
}

export async function fetchModelPerformance(): Promise<ModelMeta & { registered_models?: unknown[] }> {
  const { data } = await api.get('/models/performance');
  return data;
}

export async function fetchRecommendations(aqi?: number): Promise<{ categories?: HealthRecommendations[] } & Partial<HealthRecommendations>> {
  const { data } = await api.get('/recommendations', { params: aqi !== undefined ? { aqi } : {} });
  return data;
}
