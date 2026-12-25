import type { TruckRoute } from '../types/api';
import { miles } from '../utils/format';
import { RISK_STYLE } from '../utils/risk';

/** The route drawn as a straight road. Each segment has the risk of the checkpoint it starts at. */
export function RiskStrip({ route }: { route: TruckRoute }) {
  const segments = route.checkpoints.slice(0, -1).map((checkpoint, index) => ({
    id: checkpoint.id,
    risk: checkpoint.load_adjusted_risk,
    from: checkpoint.distance_miles,
    to: route.checkpoints[index + 1].distance_miles,
  }));
  return (
    <div
      role="img"
      aria-label={`Weather risk along ${route.label}, from origin to destination`}
      className="flex h-3 w-full gap-px overflow-hidden rounded-sm"
    >
      {segments.map(({ id, risk, from, to }) => (
        <span
          key={id}
          title={`Mile ${Math.round(from)} to ${Math.round(to)}: ${RISK_STYLE[risk].label} (${miles(to - from)})`}
          className={risk === 'UNAVAILABLE' ? 'unknown-weather' : ''}
          style={{
            flex: `${Math.max(to - from, 0.1)} 0 0`,
            ...(risk !== 'UNAVAILABLE' && { background: RISK_STYLE[risk].color }),
          }}
        />
      ))}
    </div>
  );
}
