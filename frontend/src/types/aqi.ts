export interface LocationInfo {
  id?: number;
  name: string;
  state?: string | null;
  country: string;
  country_code?: string | null;
  latitude: number;
  longitude: number;
  timezone?: string | null;
  population?: number | null;
}

export interface PollutantDetail {
  code: string;
  label: string;
  full_name: string;
  concentration: number | null;
  unit: string;
  averaging_period: string;
  sub_index: number | null;
  available: boolean;
}

export interface WeatherSnapshot {
  temperature: number | null;
  humidity: number | null;
  pressure: number | null;
  wind_speed: number | null;
  wind_direction: number | null;
}

export interface HealthRecommendations {
  aqi: number | null;
  category: string;
  color: string;
  health_impact: string;
  summary: string;
  actions: string[];
  groups: {
    general: string;
    children: string;
    elderly: string;
    asthma: string;
    heart: string;
  };
  disclaimer: string;
}

export interface CurrentAQIResponse {
  location: LocationInfo;
  aqi: number | null;
  category: string;
  color: string;
  health_impact: string;
  is_valid_aqi: boolean;
  validity_reason?: string | null;
  dominant_pollutant: string | null;
  dominant_pollutant_label: string | null;
  valid_pollutant_count: number;
  standard: string;
  data_kind: string;
  source: string;
  observed_at: string;
  fetched_at: string;
  is_cached: boolean;
  is_stale: boolean;
  warnings: string[];
  pollutants: PollutantDetail[];
  weather: WeatherSnapshot;
  recommendations: HealthRecommendations;
}

export interface HistoryPoint {
  observed_at: string;
  aqi: number | null;
  category: string;
  color: string;
  dominant_pollutant: string | null;
  pm25: number | null;
  pm10: number | null;
  no2: number | null;
  so2: number | null;
  co: number | null;
  o3: number | null;
  temperature: number | null;
  humidity: number | null;
  wind_speed: number | null;
  source: string;
  data_kind: string;
}

export interface HistorySummary {
  sample_count: number;
  valid_aqi_count: number;
  avg_aqi: number | null;
  min_aqi: number | null;
  max_aqi: number | null;
  avg_pm25: number | null;
  avg_pm10: number | null;
  dominant_pollutant: string | null;
}

export interface HistoryResponse {
  location: LocationInfo;
  range_label: string;
  source: string;
  standard: string;
  available_count: number;
  summary: HistorySummary;
  points: HistoryPoint[];
}

export interface ForecastPoint {
  horizon_hours: number;
  predicted_for: string;
  predicted_aqi: number;
  category: string;
  color: string;
  lower_bound: number | null;
  upper_bound: number | null;
  data_kind: string;
}

export interface HorizonMetric {
  horizon_hours: number;
  algorithm: string;
  model_file: string;
  mae: number;
  rmse: number;
  r2: number;
  baseline_mae: number;
  baseline_rmse: number;
  improvement_vs_baseline_pct: number;
  residual_q10: number;
  residual_q90: number;
  training_records: number;
  test_records: number;
}

export interface CandidateComparison {
  horizon_hours: number;
  algorithm: string;
  val_mae: number;
  val_rmse: number;
  test_rmse: number;
  test_r2: number;
}

export interface ModelMeta {
  model_name: string;
  algorithm: string | null;
  model_version: string;
  is_trained: boolean;
  mae: number | null;
  rmse: number | null;
  r2: number | null;
  training_records: number;
  dataset_source: string | null;
  trained_at: string | null;
  evaluation_method: string | null;
  limitation_note: string | null;
  horizon_metrics: Record<string, HorizonMetric> | null;
  candidates_comparison: CandidateComparison[] | null;
}

export interface ForecastResponse {
  location: LocationInfo;
  observed_aqi: number | null;
  observed_category: string;
  observed_at: string;
  standard: string;
  model: ModelMeta;
  forecasts: ForecastPoint[];
  trend: string;
  generated_at: string;
}

export interface AnalyticsSummaryResponse {
  location: LocationInfo;
  standard: string;
  source: string;
  window_24h: HistorySummary;
  window_7d: HistorySummary;
  window_30d: HistorySummary;
  monthly_averages: Array<{ month: string } & HistorySummary>;
  category_distribution_30d: Record<string, number>;
  stored_readings_count: number;
}

export interface CompareCityItem extends CurrentAQIResponse {
  trend_24h?: Array<{ observed_at: string; aqi: number | null; pm25: number | null; pm10: number | null }>;
  error?: string;
}

export interface MapMarker {
  location: LocationInfo;
  aqi: number | null;
  category: string;
  color: string;
  dominant_pollutant_label: string | null;
  pm25: number | null;
  pm10: number | null;
  temperature: number | null;
  humidity: number | null;
  observed_at: string;
  source: string;
}
