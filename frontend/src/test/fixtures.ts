import type { Checkpoint, CorridorForecast, RiskName, TripPlan, TruckRoute } from '../types/api';

export function checkpoint(routeId: string, index: number, changes: Partial<Checkpoint> = {}): Checkpoint {
  return {
    id: `${routeId}:${index}`,
    route_id: routeId,
    index,
    latitude: 40,
    longitude: -90 + index,
    distance_miles: index * 25,
    eta_utc: `2026-12-26T${14 + index}:20:00Z`,
    eta_local: `2026-12-26T${String(8 + index).padStart(2, "0")}:20-06:00`,
    timezone: 'America/Chicago',
    forecast_time_utc: `2026-12-26T${14 + index}:00:00Z`,
    forecast_time_local: `2026-12-26T${String(8 + index).padStart(2, "0")}:00-06:00`,
    forecast_offset_minutes: -20,
    forecast_status: 'ok',
    wind_mph: 12.5,
    rain_in_hr: 0,
    snow_in_hr: 0,
    wind_risk: 'LOW',
    rain_risk: 'LOW',
    snow_risk: 'LOW',
    weather_risk: 'LOW',
    load_adjusted_risk: 'LOW',
    load_rule: null,
    ...changes,
  };
}

export function truckRoute(letter: string, changes: Partial<TruckRoute> = {}): TruckRoute {
  const id = `route-${letter.toLowerCase()}`;
  const checkpoints = changes.checkpoints ?? [0, 1, 2].map((index) => checkpoint(id, index));
  const riskMiles: Record<RiskName, number> = {
    LOW: 50, MODERATE: 0, HIGH: 0, SEVERE: 0, NO_TRAVEL: 0,
  };
  return {
    id,
    label: `Route ${letter}`,
    summary: 'I 55, I 44',
    via: null,
    source: 'provider_alternative',
    time_profile: 'provider_segments',
    distance_miles: 50,
    duration_seconds: 7200,
    arrival: {
      eta_utc: '2026-12-26T16:20:00Z',
      eta_local: '2026-12-26T10:20-06:00',
      timezone: 'America/Chicago',
    },
    geometry: [[40, -90], [40, -88]],
    geometry_miles: [0, 50],
    checkpoint_count: checkpoints.length,
    checkpoints,
    risk_miles: riskMiles,
    unavailable_miles: 0,
    average_risk: 1,
    worst_risk: 'LOW',
    safety_status: 'clear',
    forecast_complete: true,
    forecast_stale: false,
    rank: 1,
    is_recommended: false,
    ranking_reason: '',
    ...changes,
  };
}

const place = (label: string, longitude: number) => ({
  label, latitude: 40, longitude, timezone: 'America/Chicago',
});

export const PLAN: TripPlan = {
  origin: place('Chicago, Illinois, United States', -87.65),
  destination: place('Dallas, Texas, United States', -96.8),
  departure: {
    utc: '2026-12-26T14:20:00Z', local: '2026-12-26T08:20-06:00', timezone: 'America/Chicago',
  },
  load_weight_lb: 42000,
  sampling_interval_miles: 25,
  routes: [
    truckRoute('A', { is_recommended: true }),
    truckRoute('B', {
      rank: 2,
      risk_miles: { LOW: 25, MODERATE: 0, HIGH: 0, SEVERE: 25, NO_TRAVEL: 0 },
      average_risk: 2.5,
      worst_risk: 'SEVERE',
      safety_status: 'severe',
      ranking_reason: 'More Severe miles than Route A: 25.0 against 0.0.',
      checkpoints: [
        checkpoint('route-b', 0),
        checkpoint('route-b', 1, {
          wind_mph: 41.2,
          wind_risk: 'HIGH',
          weather_risk: 'HIGH',
          load_adjusted_risk: 'SEVERE',
          load_rule: 'Wind of 35-44 mph with more than 40,000 lb: severe',
        }),
        checkpoint('route-b', 2),
      ],
    }),
  ],
  recommendation: {
    status: 'recommended',
    route_id: 'route-a',
    headline: 'Take Route A',
    explanation: 'It has the fewest Severe miles (0).',
  },
  notices: ['Only 2 routes are available for this trip.'],
  providers: { routing: 'OSRM', geocoding: 'GeoNames', weather: 'Open-Meteo' },
};

/** Low risk everywhere, except that hour 12 is severe and hour 48 has no forecast. */
export function corridorForecast(routeId: string): CorridorForecast {
  const values = (hour: number, normal: number, severe: number) =>
    [0, 1, 2].map(() => (hour === 48 ? null : hour === 12 ? severe : normal));
  return {
    route_id: routeId,
    points: [0, 25, 50].map((mile) => ({ distance_miles: mile, latitude: 40, longitude: -90 })),
    hours: Array.from({ length: 49 }, (_, offset) => {
      const time = new Date(Date.UTC(2026, 11, 26, 14 + offset)).toISOString();
      return {
        offset,
        target_utc: time,
        forecast_time_utc: time,
        available: offset === 48 ? 0 : 3,
        risk: values(offset, 1, 4),
        shade: values(offset, 0.2, 0.2),
        wind_mph: values(offset, 10, 47),
        rain_in_hr: values(offset, 0, 0),
        snow_in_hr: values(offset, 0, 0),
      };
    }),
  };
}
