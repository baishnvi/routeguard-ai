import type { Checkpoint, RiskOrUnknown } from '../types/api';
import { localTime, measure, zoneAbbreviation } from '../utils/format';
import { RiskBadge } from './RiskBadge';

interface Props {
  checkpoint: Checkpoint;
  total: number;
  onStep: (index: number) => void;
  onClose: () => void;
}

export function CheckpointDetails({ checkpoint, total, onStep, onClose }: Props) {
  const { index } = checkpoint;
  const zone = zoneAbbreviation(checkpoint.timezone, new Date(checkpoint.eta_utc));
  const title =
    index === 0 ? 'Origin' : index === total - 1 ? 'Destination' : `Checkpoint ${index} of ${total - 1}`;
  const rows: [string, string, RiskOrUnknown][] = [
    ['Wind', measure(checkpoint.wind_mph, 1, 'mph'), checkpoint.wind_risk],
    ['Rain', measure(checkpoint.rain_in_hr, 3, 'in/hr'), checkpoint.rain_risk],
    ['Snow', measure(checkpoint.snow_in_hr, 3, 'in/hr'), checkpoint.snow_risk],
  ];

  return (
    <section aria-label="Checkpoint details" className="rounded-md bg-white p-4 shadow-lg">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h3 className="text-lg font-bold">{title}</h3>
          <p>
            Mile {checkpoint.distance_miles.toLocaleString('en-US')}
            <span className="text-muted">
              {' '}
              ({checkpoint.latitude.toFixed(3)}, {checkpoint.longitude.toFixed(3)})
            </span>
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close checkpoint details"
          className="-mt-1 -mr-1 rounded px-2 pt-1 text-xl leading-6 hover:bg-canvas"
        >
          ×
        </button>
      </div>

      <p className="mt-2 font-semibold">
        Arrive {localTime(checkpoint.eta_local)} {zone}
      </p>
      <p className="text-sm text-muted">{forecastNote(checkpoint, zone)}</p>

      <table className="mt-3 w-full">
        <tbody>
          {rows.map(([label, value, risk]) => (
            <tr key={label} className="border-t border-line">
              <th scope="row" className="py-1.5 text-left font-normal">
                {label}
              </th>
              <td className="py-1.5 font-semibold">{value}</td>
              <td className="py-1.5 text-right">
                <RiskBadge risk={risk} />
              </td>
            </tr>
          ))}
          <tr className="border-t border-line">
            <th scope="row" colSpan={2} className="py-1.5 text-left font-normal">
              Overall weather
            </th>
            <td className="py-1.5 text-right">
              <RiskBadge risk={checkpoint.weather_risk} />
            </td>
          </tr>
          <tr className="border-t border-line">
            <th scope="row" colSpan={2} className="py-1.5 text-left font-bold">
              With your load
            </th>
            <td className="py-1.5 text-right">
              <RiskBadge risk={checkpoint.load_adjusted_risk} />
            </td>
          </tr>
        </tbody>
      </table>
      {checkpoint.load_rule && <p className="mt-1 text-sm">{checkpoint.load_rule}.</p>}

      <div className="mt-3 grid grid-cols-2 gap-2">
        {(['Previous', 'Next'] as const).map((label) => {
          const target = index + (label === 'Next' ? 1 : -1);
          return (
            <button
              key={label}
              type="button"
              disabled={target < 0 || target >= total}
              onClick={() => onStep(target)}
              className="rounded border border-[#8a96a3] py-1.5 font-semibold hover:bg-canvas disabled:opacity-40"
            >
              {label}
            </button>
          );
        })}
      </div>
    </section>
  );
}

function forecastNote(checkpoint: Checkpoint, zone: string): string {
  if (checkpoint.forecast_status === 'unavailable' || !checkpoint.forecast_time_local) {
    return 'No forecast for this time. The risk here is unknown, not low.';
  }
  const offset = checkpoint.forecast_offset_minutes ?? 0;
  const gap = offset === 0 ? '' : `, ${Math.abs(offset)} min ${offset < 0 ? 'before' : 'after'} arrival`;
  const base = `Forecast for ${localTime(checkpoint.forecast_time_local, false)} ${zone}${gap}.`;
  if (checkpoint.forecast_status === 'stale') return `${base} Saved earlier; could not refresh.`;
  if (checkpoint.forecast_status === 'partial') return `${base} Some values are missing.`;
  return base;
}
