/** The picture with what the model found drawn over it. */
import { useState } from "react";
import { t } from "../i18n";
import type { Analysis } from "../lib/types";

/** A grey map whose transparency is its shape, filled with one colour. */
const Tint = ({ map, colour, opacity }: { map: string; colour: string; opacity: number }) => (
  <div aria-hidden className="absolute inset-0" style={{ background: colour, opacity, maskImage: `url(${map})`, maskSize: "100% 100%" }} />
);

export function ScanView({ url, result }: { url: string; result: Analysis | null }) {
  const [outline, setOutline] = useState(true);
  const [heat, setHeat] = useState(false);
  const ends = result?.lesion?.ends;
  return (
    <figure className="space-y-2">
      {/* A scan is not mirrored for right-to-left readers: left stays left. */}
      <div dir="ltr" className="relative mx-auto w-fit overflow-hidden rounded-lg bg-black">
        <img src={url} alt={t("The picture you chose")} className="block max-h-[70dvh] max-w-full" />
        {heat && result?.heat && <Tint map={result.heat} colour="#ff7a00" opacity={0.6} />}
        {outline && result?.outline && <Tint map={result.outline} colour="#00d1ff" opacity={0.35} />}
        {outline && ends && result && (
          <svg aria-hidden viewBox={`0 0 ${result.width} ${result.height}`} className="absolute inset-0 size-full" preserveAspectRatio="none">
            <line x1={ends[0]![0]} y1={ends[0]![1]} x2={ends[1]![0]} y2={ends[1]![1]} stroke="#ffffff" strokeWidth={2} strokeDasharray="6 4" vectorEffect="non-scaling-stroke" />
          </svg>
        )}
      </div>
      {result && (result.outline || result.heat) && (
        <figcaption className="flex flex-wrap justify-center gap-x-6">
          {result.outline && (
            <label className="flex min-h-11 items-center gap-2 text-sm">
              <input type="checkbox" className="size-5" checked={outline} onChange={(event) => setOutline(event.target.checked)} />
              {t("Outline and longest diameter")}
            </label>
          )}
          {result.heat && (
            <label className="flex min-h-11 items-center gap-2 text-sm">
              <input type="checkbox" className="size-5" checked={heat} onChange={(event) => setHeat(event.target.checked)} />
              {t("Where the model looked")}
            </label>
          )}
        </figcaption>
      )}
    </figure>
  );
}
