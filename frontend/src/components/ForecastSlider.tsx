import { useEffect, useMemo, useState } from 'react';

import type { ForecastState } from '../hooks/useTripPlan';
import type { CorridorForecast, ForecastHour, TruckRoute } from '../types/api';
import { timeInZone } from '../utils/format';
import { RISK_STYLE, riskFromScore } from '../utils/risk';

const PLAY_STEP_MS = 350;
export const LAST_HOUR = 48;

interface Props {
  forecast: ForecastState;
  route: TruckRoute;
  timezone: string;
  hour: number;
  onChange: (hour: number) => void;
  onRetry: () => void;
}

export function ForecastSlider({ forecast, route, timezone, hour, onChange, onRetry }: Props) {
  const [playing, setPlaying] = useState(false);
  const corridor = forecast.status === 'ready' ? forecast.byRoute[route.id] : undefined;

  useEffect(() => {
    if (!playing) return;
    if (hour >= LAST_HOUR) {
      setPlaying(false);
      return;
    }
    const timer = setTimeout(() => onChange(hour + 1), PLAY_STEP_MS);
    return () => clearTimeout(timer);
  }, [playing, hour, onChange]);

  const worstByHour = useMemo(() => corridor?.hours.map(worstRisk), [corridor]);
  const current = corridor?.hours[hour];

  return (
    <section aria-label="Corridor forecast" className="shrink-0 rounded-md bg-white px-4 py-3">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6">
        <h2 className="text-lg font-bold">
          Weather on the corridor{' '}
          <output className="whitespace-nowrap">
            {hour === 0 ? 'at departure' : `${hour} h after departure`}
          </output>
        </h2>
        {current && (
          <p className="font-semibold">{timeInZone(current.forecast_time_utc, timezone)}</p>
        )}
      </div>

      {forecast.status === 'error' ? (
        <p role="alert" className="py-2">
          The corridor forecast did not load. {forecast.message}{' '}
          <button type="button" className="font-semibold text-link underline" onClick={onRetry}>
            Load again
          </button>
        </p>
      ) : (
        <div className="mt-2 flex items-start gap-3">
          <button
            type="button"
            disabled={!corridor}
            onClick={() => {
              if (!playing && hour >= LAST_HOUR) onChange(0);
              setPlaying(!playing);
            }}
            className="w-16 shrink-0 rounded border border-[#8a96a3] py-1.5 font-semibold hover:bg-canvas disabled:opacity-40"
          >
            {playing ? 'Pause' : 'Play'}
          </button>
          <div className="min-w-0 flex-1">
            {/* Inset by half a slider thumb so that each bar sits above its own hour. */}
            <div className="mx-[3px] flex h-2.5 gap-px" aria-hidden>
              {(worstByHour ?? Array(LAST_HOUR + 1).fill(null)).map((risk, index) => (
                <span
                  key={index}
                  className={`flex-1 ${risk === null ? 'unknown-weather' : ''}`}
                  style={risk === null ? undefined : { background: RISK_STYLE[riskFromScore(risk)].color }}
                />
              ))}
            </div>
            <input
              type="range"
              className="hour-slider"
              min={0}
              max={LAST_HOUR}
              step={1}
              value={hour}
              disabled={!corridor}
              aria-label="Forecast hour after departure"
              aria-valuetext={`${hour} hours after departure`}
              onChange={(event) => {
                setPlaying(false);
                onChange(Number(event.target.value));
              }}
            />
            <div className="flex justify-between text-sm text-muted" aria-hidden>
              {[0, 12, 24, 36, 48].map((tick) => (
                <span key={tick}>{tick} h</span>
              ))}
            </div>
          </div>
        </div>
      )}

      <p className="mt-2 text-sm text-muted" aria-live="polite">
        {forecast.status === 'loading' && 'Loading the 48-hour forecast…'}
        {corridor && current && !playing && describe(route.label, corridor, current)}
      </p>
      <p className="text-sm text-muted">
        The glow shows the whole corridor at this one hour. Checkpoint dots and route scores use the
        hour the truck reaches each point, so they do not change with the slider.
      </p>
    </section>
  );
}

const max = (values: (number | null)[]) =>
  values.reduce<number | null>((top, v) => (v === null ? top : Math.max(top ?? v, v)), null);

const worstRisk = (hour: ForecastHour) => max(hour.risk);

function describe(label: string, corridor: CorridorForecast, hour: ForecastHour): string {
  const total = corridor.points.length;
  if (hour.available === 0) return `${label}: no forecast is available for this hour.`;
  const parts = [
    `${label}: worst risk is ${RISK_STYLE[riskFromScore(worstRisk(hour))].label.toLowerCase()}`,
    `wind up to ${max(hour.wind_mph)?.toFixed(0) ?? 'unknown'} mph`,
    `rain up to ${max(hour.rain_in_hr)?.toFixed(2) ?? 'unknown'} in/hr`,
    `snow up to ${max(hour.snow_in_hr)?.toFixed(2) ?? 'unknown'} in/hr`,
  ];
  const missing = total - hour.available;
  if (missing) parts.push(`forecast missing at ${missing} of ${total} points`);
  return `${parts.join(', ')}.`;
}
