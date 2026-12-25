import type { TruckRoute } from '../types/api';
import { duration, localTime, miles, riskMiles, zoneAbbreviation } from '../utils/format';
import { routeColor, SAFETY } from '../utils/risk';
import { RiskBadge } from './RiskBadge';
import { RiskStrip } from './RiskStrip';

interface Props {
  route: TruckRoute;
  selected: boolean;
  onSelect: (id: string) => void;
}

export function RouteCard({ route, selected, onSelect }: Props) {
  const safety = SAFETY[route.safety_status];
  const arrivalZone = zoneAbbreviation(route.arrival.timezone, new Date(route.arrival.eta_utc));
  const facts: [string, string][] = [
    ['Severe', riskMiles(route.risk_miles.SEVERE)],
    ['High risk', riskMiles(route.risk_miles.HIGH)],
    ['Average risk', route.average_risk === null ? 'Unknown' : route.average_risk.toFixed(2)],
  ];
  if (route.risk_miles.NO_TRAVEL > 0) {
    facts.unshift(['No travel', riskMiles(route.risk_miles.NO_TRAVEL)]);
  }
  if (route.unavailable_miles > 0) {
    facts.push(['No forecast', riskMiles(route.unavailable_miles)]);
  }

  return (
    <article
      aria-label={route.label}
      className={`rounded-md border-2 bg-white p-4 ${selected ? 'border-ink' : 'border-transparent'}`}
    >
      <div className="mb-1 flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
        <h3 className="flex items-center gap-2 text-lg font-bold whitespace-nowrap">
          <span
            aria-hidden
            className="h-1.5 w-6 rounded-full"
            style={{ background: routeColor(route.label) }}
          />
          {route.label}
          {route.is_recommended && (
            <span className="rounded bg-sign px-2 pt-0.5 text-sm font-semibold text-white">
              Recommended
            </span>
          )}
        </h3>
        <RiskBadge risk={safety.risk} label={safety.label} />
      </div>
      <p className="text-muted">
        {route.summary}
        {route.via && ` via ${route.via}`}
      </p>

      <p className="mt-2 text-lg font-semibold">
        {duration(route.duration_seconds)}, {miles(route.distance_miles)}
      </p>
      <p className="text-muted">
        Arrives {localTime(route.arrival.eta_local)} {arrivalZone}
      </p>

      <div className="my-3">
        <RiskStrip route={route} />
      </div>

      <dl className="flex flex-wrap gap-x-5 gap-y-1">
        {facts.map(([label, value]) => (
          <div key={label}>
            <dt className="text-sm text-muted">{label}</dt>
            <dd className="font-semibold">{value}</dd>
          </div>
        ))}
      </dl>
      {!route.is_recommended && <p className="mt-2 text-sm">{route.ranking_reason}</p>}

      <button
        type="button"
        aria-pressed={selected}
        onClick={() => onSelect(route.id)}
        className={`mt-3 w-full rounded border px-3 py-2 font-semibold ${
          selected ? 'border-ink bg-ink text-white' : 'border-[#8a96a3] hover:bg-canvas'
        }`}
      >
        {selected ? 'Shown on map' : `Show ${route.label}`}
      </button>
    </article>
  );
}
