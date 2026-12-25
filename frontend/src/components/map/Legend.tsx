import { RISK_STYLE, RISKS } from '../../utils/risk';

interface Props {
  showHeat: boolean;
  onToggleHeat: (show: boolean) => void;
}

export function Legend({ showHeat, onToggleHeat }: Props) {
  return (
    <div
      role="group"
      aria-label="Map legend"
      className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 bg-white px-4 py-2 text-sm"
    >
      <ul className="flex flex-wrap gap-x-4 gap-y-0.5">
        {[...RISKS, 'UNAVAILABLE' as const].map((risk) => (
          <li key={risk} className="flex items-center gap-1.5">
            <span
              aria-hidden
              className="size-3 rounded-full"
              style={{ background: RISK_STYLE[risk].color }}
            />
            {RISK_STYLE[risk].label}
          </li>
        ))}
      </ul>
      <label className="flex cursor-pointer items-center gap-2">
        <input
          type="checkbox"
          className="size-4 accent-ink"
          checked={showHeat}
          onChange={(event) => onToggleHeat(event.target.checked)}
        />
        Show corridor forecast glow
      </label>
    </div>
  );
}
