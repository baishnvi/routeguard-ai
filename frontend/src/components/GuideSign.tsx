import type { TripPlan } from '../types/api';
import { duration, localTime, miles, riskMiles, zoneAbbreviation } from '../utils/format';
import { SAFETY } from '../utils/risk';

const SIGN_COLOR = {
  recommended: 'bg-sign',
  insufficient_forecast: 'bg-[#4a5663]',
  no_safe_route: 'bg-alarm',
};

/** The answer to "which way?", set like the overhead sign a driver would follow. */
export function GuideSign({ plan }: { plan: TripPlan }) {
  const { recommendation } = plan;
  const route = plan.routes.find((item) => item.id === recommendation.route_id);
  return (
    <section
      aria-label="Recommendation"
      className={`sign shrink-0 ${SIGN_COLOR[recommendation.status]}`}
    >
      <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-3 px-5 pt-4 pb-3">
        <div className="max-w-xl">
          <h2 className="text-3xl leading-9 font-bold">{recommendation.headline}</h2>
          {route && (
            <p className="text-xl font-semibold">
              {route.summary}
              {route.via && ` via ${route.via}`}
            </p>
          )}
          <p className="mt-1">
            {route && <strong>{SAFETY[route.safety_status].label}. </strong>}
            {recommendation.explanation}
            {route?.forecast_stale && ' Some values come from an older saved forecast.'}
          </p>
        </div>
        {route && (
          <dl className="grid grid-cols-3 gap-x-6 gap-y-2 sm:grid-cols-6 xl:grid-cols-3">
            <Stat label="Drive time" value={duration(route.duration_seconds)} />
            <Stat label="Distance" value={miles(route.distance_miles)} />
            <Stat
              label="Arrive"
              value={localTime(route.arrival.eta_local, false)}
              title={`${localTime(route.arrival.eta_local)} ${zoneAbbreviation(route.arrival.timezone, new Date(route.arrival.eta_utc))}`}
            />
            <Stat label="Severe" value={riskMiles(route.risk_miles.SEVERE)} />
            <Stat label="High risk" value={riskMiles(route.risk_miles.HIGH)} />
            <Stat
              label="Average risk"
              value={route.average_risk === null ? 'Unknown' : `${route.average_risk.toFixed(2)} / 5`}
            />
          </dl>
        )}
      </div>
    </section>
  );
}

function Stat({ label, value, title }: { label: string; value: string; title?: string }) {
  return (
    <div title={title}>
      <dt className="text-sm">{label}</dt>
      <dd className="text-lg leading-6 font-bold whitespace-nowrap">{value}</dd>
    </div>
  );
}
