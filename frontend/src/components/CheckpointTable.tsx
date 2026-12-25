import type { TruckRoute } from '../types/api';
import { localTime, measure } from '../utils/format';
import { RiskBadge } from './RiskBadge';

interface Props {
  route: TruckRoute;
  selectedIndex: number | null;
  onSelect: (index: number) => void;
}

/** Every checkpoint as text: the same data as the map markers, usable without the map. */
export function CheckpointTable({ route, selectedIndex, onSelect }: Props) {
  return (
    <details className="shrink-0 rounded-md bg-white">
      <summary className="px-4 py-3 font-semibold">
        All {route.checkpoint_count} checkpoints on {route.label}
      </summary>
      <div className="max-h-96 overflow-auto border-t border-line">
        <table className="w-full min-w-[640px] text-left">
          <thead className="sticky top-0 bg-white">
            <tr className="border-b border-line text-sm text-muted">
              {['Mile', 'Arrival (local)', 'Wind', 'Rain', 'Snow', 'Risk with load'].map((name) => (
                <th key={name} scope="col" className="px-4 py-2 font-normal">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {route.checkpoints.map((checkpoint) => (
              <tr
                key={checkpoint.id}
                className={`border-b border-line ${checkpoint.index === selectedIndex ? 'bg-canvas' : ''}`}
              >
                <td className="px-4 py-1.5">
                  <button
                    type="button"
                    className="font-semibold text-link underline underline-offset-2"
                    onClick={() => onSelect(checkpoint.index)}
                  >
                    {checkpoint.distance_miles}
                  </button>
                </td>
                <td className="px-4 py-1.5">{localTime(checkpoint.eta_local)}</td>
                <td className="px-4 py-1.5">{measure(checkpoint.wind_mph, 1, 'mph')}</td>
                <td className="px-4 py-1.5">{measure(checkpoint.rain_in_hr, 3, 'in/hr')}</td>
                <td className="px-4 py-1.5">{measure(checkpoint.snow_in_hr, 3, 'in/hr')}</td>
                <td className="px-4 py-1.5">
                  <RiskBadge risk={checkpoint.load_adjusted_risk} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
