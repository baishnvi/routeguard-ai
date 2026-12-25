export type RiskName = 'LOW' | 'MODERATE' | 'HIGH' | 'SEVERE' | 'NO_TRAVEL';
export type RiskOrUnknown = RiskName | 'UNAVAILABLE';
export type SafetyStatus = 'clear' | 'uncertain' | 'caution' | 'severe' | 'no_travel';
export type Interval = 10 | 25 | 50;

export interface Place {
  label: string;
  latitude: number;
  longitude: number;
  timezone: string;
}

export interface Checkpoint {
  id: string;
  route_id: string;
  index: number;
  latitude: number;
  longitude: number;
  distance_miles: number;
  eta_utc: string;
  eta_local: string;
  timezone: string;
  forecast_time_utc: string | null;
  forecast_time_local: string | null;
  forecast_offset_minutes: number | null;
  forecast_status: 'ok' | 'stale' | 'partial' | 'unavailable';
  wind_mph: number | null;
  rain_in_hr: number | null;
  snow_in_hr: number | null;
  wind_risk: RiskOrUnknown;
  rain_risk: RiskOrUnknown;
  snow_risk: RiskOrUnknown;
  weather_risk: RiskOrUnknown;
  load_adjusted_risk: RiskOrUnknown;
  load_rule: string | null;
}

export interface TruckRoute {
  id: string;
  label: string;
  summary: string;
  via: string | null;
  source: 'provider_alternative' | 'corridor_search';
  time_profile: 'provider_segments' | 'distance_proportional';
  distance_miles: number;
  duration_seconds: number;
  arrival: { eta_utc: string; eta_local: string; timezone: string };
  geometry: [number, number][];
  geometry_miles: number[];
  checkpoint_count: number;
  checkpoints: Checkpoint[];
  risk_miles: Record<RiskName, number>;
  unavailable_miles: number;
  average_risk: number | null;
  worst_risk: RiskOrUnknown;
  safety_status: SafetyStatus;
  forecast_complete: boolean;
  forecast_stale: boolean;
  rank: number;
  is_recommended: boolean;
  ranking_reason: string;
}

export interface TripPlan {
  origin: Place;
  destination: Place;
  departure: { utc: string; local: string; timezone: string };
  load_weight_lb: number;
  sampling_interval_miles: Interval;
  routes: TruckRoute[];
  recommendation: {
    status: 'recommended' | 'no_safe_route' | 'insufficient_forecast';
    route_id: string | null;
    headline: string;
    explanation: string;
  };
  notices: string[];
  providers: { routing: string; geocoding: string; weather: string };
}

/** Arrays inside an hour are parallel to `points`. Risk is 1 (LOW) to 5 (NO_TRAVEL). */
export interface ForecastHour {
  offset: number;
  target_utc: string;
  forecast_time_utc: string;
  available: number;
  risk: (number | null)[];
  shade: (number | null)[];
  wind_mph: (number | null)[];
  rain_in_hr: (number | null)[];
  snow_in_hr: (number | null)[];
}

export interface CorridorForecast {
  route_id: string;
  points: { distance_miles: number; latitude: number; longitude: number }[];
  hours: ForecastHour[];
}

export interface PlanInput {
  origin: string | Place;
  destination: string | Place;
  departure_datetime: string;
  load_weight_lb: number;
  sampling_interval_miles: Interval;
}

export interface Health {
  status: 'ok' | 'misconfigured';
  problems: string[];
}
