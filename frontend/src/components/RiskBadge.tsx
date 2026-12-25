import type { RiskOrUnknown } from '../types/api';
import { RISK_STYLE } from '../utils/risk';

export function RiskBadge({ risk, label }: { risk: RiskOrUnknown; label?: string }) {
  const style = RISK_STYLE[risk];
  return (
    <span
      className="inline-block rounded px-2 pt-0.5 text-sm font-semibold whitespace-nowrap"
      style={{ background: style.color, color: style.ink }}
    >
      {label ?? style.label}
    </span>
  );
}
