import type { CSSProperties } from "react";

import { useFillOnce } from "./common";

/** Tenths (the Forecast tab): "about 7 in 10" as ten marks in two fives, the filled ones together on the left. Ink,
    never a pencil, never a percentage. The words are Python's line above it and its `both` under it. */
export function Tenths({ chance, small }: { chance: { n: number; of: number }; small?: boolean }) {
  const first = useFillOnce("tenths");
  const of = chance.of || 10;
  return (
    <span className={["tenths", small && "tenths-s", first && "fill-once"].filter(Boolean).join(" ")} aria-hidden="true">
      {Array.from({ length: of }, (_, index) => (
        <span key={index} className={index < chance.n ? "tenth is-on" : "tenth"} style={{ "--i": index } as CSSProperties} />
      ))}
    </span>
  );
}

/** ThirtySquares (For the partners, the answer): one square per company: signed (filled), said yes, not yet signed
    (dashed), the other companies (open); the legend under it, in Python's words. The answer is Python's headline. */
export function ThirtySquares({ squares }: { squares: { signed: number; yes: number; other: number; legend: string[] } }) {
  const first = useFillOnce("thirty");
  const kinds = [...Array(squares.signed).fill("is-signed"), ...Array(squares.yes).fill("is-yes"), ...Array(squares.other).fill("")] as string[];
  return (
    <div className="thirty-wrap">
      <div className={first ? "thirty fill-once" : "thirty"} aria-hidden="true">
        {kinds.map((kind, index) => (
          <i key={index} className={kind || undefined} style={{ "--i": index } as CSSProperties} />
        ))}
      </div>
      {squares.legend.length === 3 && (
        <p className="thirty-legend quiet">
          <span>
            <i className="is-signed" aria-hidden="true" />
            {squares.legend[0]}
          </span>
          <span>
            <i className="is-yes" aria-hidden="true" />
            {squares.legend[1]}
          </span>
          <span>
            <i aria-hidden="true" />
            {squares.legend[2]}
          </span>
        </p>
      )}
    </div>
  );
}

/** StageBars (For the partners, the stage table): a 6 px ink bar in its own cell, its length Python's `share` (0 to
    100, of the largest count). The count is in the same row. */
export function StageBar({ share }: { share: number }) {
  const width = Math.max(0, Math.min(100, share));
  return (
    <span className="stage-bar" aria-hidden="true">
      <i style={{ width: `${width}%` }} />
    </span>
  );
}

/** StageHistory (Overview): a small horizontal ink bar before each count of the stage table, earlier dates in the
    rule's grey, the newest in ink. `height` is Python's 0 to 100. The count is written beside it. */
export function HistoryBar({ height, newest }: { height: number; newest?: boolean }) {
  const width = Math.max(0, Math.min(100, height));
  return (
    <span className={newest ? "history-bar is-newest" : "history-bar"} aria-hidden="true">
      <i style={{ width: `${width}%` }} />
    </span>
  );
}

/** PaceLine (the handover page, each open company): a 0 to `max` days line, the leader's middle days as small ticks,
    this sale as an 8 px ink dot at `at`. The words are Python's line beside it. */
export function PaceLine({ pace }: { pace: { max: number; ticks: number[]; at: number } }) {
  const x = (day: number) => `${(Math.max(0, Math.min(pace.max, day)) / (pace.max || 1)) * 100}%`;
  return (
    <span className="pace-line" aria-hidden="true">
      <i className="pace-axis" />
      {pace.ticks.map((day) => (
        <i key={day} className="pace-tick" style={{ left: x(day) }} />
      ))}
      <i className="pace-at" style={{ left: x(pace.at) }} />
    </span>
  );
}
