/** Share of patients over the ten years after diagnosis: one line per measure, read at any month. */
import { type PointerEvent, useState } from "react";
import { t } from "../i18n";
import { percent, whole } from "../lib/format";
import type { Outlook } from "../lib/types";

export interface Line {
  name: string;
  color: string;
  dashed?: boolean;
  outlook: Outlook;
}

const MONTHS = 120;
const x = (month: number) => (month / MONTHS) * 100;
const y = (share: number) => (1 - share) * 100;

export function SurvivalChart({ lines }: { lines: Line[] }) {
  const [month, setMonth] = useState(60);
  const point = (event: PointerEvent<HTMLDivElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    setMonth(Math.round(Math.max(0, Math.min(1, (event.clientX - box.left) / box.width)) * MONTHS));
  };

  return (
    <figure>
      <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
        {lines.map((line) => (
          <li key={line.name} className="flex items-center gap-2">
            <span aria-hidden className="inline-block w-6 border-t-2" style={{ borderColor: line.color, borderStyle: line.dashed ? "dashed" : "solid" }} />
            {line.name}
          </li>
        ))}
      </ul>
      {/* Time runs left to right in every language. */}
      <div dir="ltr" className="mt-3 grid grid-cols-[auto_1fr] gap-x-2">
        <div aria-hidden className="relative w-10 text-end text-xs text-ink-soft">
          {[1, 0.75, 0.5, 0.25, 0].map((share) => (
            <span key={share} className="absolute end-0 -translate-y-1/2" style={{ top: `${y(share)}%` }}>
              {percent(share)}
            </span>
          ))}
        </div>
        <div className="relative h-56 touch-none sm:h-72" onPointerMove={point} onPointerDown={point}>
          <svg aria-hidden viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 size-full overflow-visible">
            {[0, 25, 50, 75, 100].map((at) => (
              <line key={at} x1="0" x2="100" y1={at} y2={at} stroke="var(--line)" vectorEffect="non-scaling-stroke" />
            ))}
            <line x1={x(month)} x2={x(month)} y1="0" y2="100" stroke="var(--ink-soft)" strokeDasharray="3 3" vectorEffect="non-scaling-stroke" />
            {lines.map((line, number) => (
              <g key={line.name} stroke={line.color} strokeWidth="2" fill="none">
                <polyline points={line.outlook.curve.map((share, at) => `${x(at)},${y(share)}`).join(" ")} strokeDasharray={line.dashed ? "6 4" : undefined} vectorEffect="non-scaling-stroke" />
                {/* The range at 1, 3 and 5 years, the two lines' marks side by side. */}
                {line.outlook.years.map((year, at) => (
                  <line key={year} x1={x(year * 12 + number - 0.5)} x2={x(year * 12 + number - 0.5)} y1={y(line.outlook.high[at]!)} y2={y(line.outlook.low[at]!)} strokeWidth="4" opacity="0.45" vectorEffect="non-scaling-stroke" />
                ))}
              </g>
            ))}
          </svg>
        </div>
        <span />
        <div aria-hidden className="relative h-6 text-xs text-ink-soft">
          {[0, 2, 4, 6, 8, 10].map((year) => (
            <span key={year} className="absolute top-1 -translate-x-1/2" style={{ left: `${year * 10}%` }}>
              {whole(year)}
            </span>
          ))}
        </div>
      </div>
      <p className="text-center text-xs text-ink-soft">{t("Years after diagnosis")}</p>
      <label className="mt-3 block text-sm font-medium">
        {t("Read the chart at month {month}", { month: whole(month) })}
        <input type="range" min="0" max={MONTHS} value={month} onChange={(event) => setMonth(Number(event.target.value))} className="mt-1 block min-h-11 w-full" />
      </label>
      <div role="status" className="text-sm">
        {lines.map((line) => (
          <span key={line.name} className="me-4 inline-block">
            {line.name}: <strong className="tabular">{percent(line.outlook.curve[month]!)}</strong>
          </span>
        ))}
      </div>
    </figure>
  );
}
