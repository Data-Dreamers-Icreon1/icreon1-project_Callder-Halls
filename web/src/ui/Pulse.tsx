import { useRef } from "react";

import type { MarkKind } from "./Icons";
import { useWidth } from "./pictures/common";

/** One day of a company's records, as Python sends it: how many days before the review date, how many records that
    day, and whether they restart the quiet clock (a record that does not is drawn as a dot on the line). */
export type PulsePoint = [daysBefore: number, records: number, restarts?: boolean];

export interface PulseProps {
  /** Python's `pulse`: the days with records in the window, in any order. An empty list is a flat line (quiet all
      the way); null or undefined draws nothing (the field has not come: the rest of the line still reads) */
  points?: PulsePoint[] | null;
  /** Python's `quiet`: days since the last record that restarts the quiet clock. The stretch from there to today is
      drawn in the need's colour; with no number there is no such stretch */
  quiet?: number | null;
  /** the days the line spans (26 weeks unless Python says another window) */
  days?: number;
  /** s: 130 x 30, in a line of a list. l: as wide as its place and 58 px tall (the company's rail) */
  size?: "s" | "l";
  /** the need whose colour the quiet stretch takes; left out, it is the colour of the lane or card it stands in */
  kind?: MarkKind;
  /** under the long line: the words at its two ends, Python's ("26 weeks", "now") */
  axis?: [string, string];
  /** when the line stands alone, its name for a screen reader (Python's words); else it is decoration: the days
      quiet are printed beside it as a figure */
  label?: string;
}

interface Shape {
  w: number;
  h: number;
  base: number;
  left: number;
  right: number;
  /** a spike: its x offsets from its own left edge (start, up, down, end) and its heights for 1, 2, 3 or more records */
  spike: [number, number, number, number];
  amps: [number, number, number];
  dip: number;
  dot: number;
  now: number;
}

const SMALL: Shape = { w: 130, h: 30, base: 21, left: 1, right: 5, spike: [0, 1.8, 4, 5.6], amps: [8, 12, 15], dip: 0.35, dot: 2, now: 3 };
const LARGE: Omit<Shape, "w"> = { h: 58, base: 44, left: 2, right: 8, spike: [0, 3, 6.5, 9], amps: [14, 22, 30], dip: 0.32, dot: 3, now: 5 };

const round = (value: number) => Math.round(value * 10) / 10;

/** The line's path and its dots. The window is cut into places one spike wide, so two records a day apart are one
    spike (the taller) and the line never turns back on itself. */
function draw(points: PulsePoint[], quiet: number | null | undefined, days: number, shape: Shape) {
  const end = shape.w - shape.right;
  const span = end - shape.left;
  const x = (before: number) => shape.left + ((days - Math.max(0, Math.min(days, before))) / days) * span;
  const width = shape.spike[3];
  const places = Math.max(1, Math.floor(span / width));
  const spikes = new Map<number, number>();
  const dots = new Set<number>();
  for (const [before, records, restarts] of points) {
    if (!(before >= 0 && before <= days) || !(records > 0)) continue;
    const place = Math.min(places - 1, Math.floor(((x(before) - shape.left) / span) * places));
    if (restarts === false) dots.add(place);
    else spikes.set(place, Math.max(spikes.get(place) ?? 0, records));
  }
  const at = (place: number) => shape.left + (place / places) * span;
  let path = `M${shape.left} ${shape.base}`;
  for (const place of [...spikes.keys()].sort((a, b) => a - b)) {
    const records = spikes.get(place) ?? 1;
    const amp = shape.amps[Math.min(3, records) - 1];
    const from = at(place);
    path += ` L${round(from)} ${shape.base} L${round(from + shape.spike[1])} ${round(shape.base - amp)} L${round(from + shape.spike[2])} ${round(shape.base + amp * shape.dip)} L${round(from + shape.spike[3])} ${shape.base}`;
  }
  path += ` L${round(end)} ${shape.base}`;
  const tail = quiet === null || quiet === undefined ? null : `M${round(Math.min(end, x(quiet)))} ${shape.base} L${round(end)} ${shape.base}`;
  return { path, tail, end, dots: [...dots].filter((place) => !spikes.has(place)).map((place) => round(at(place) + width / 2)) };
}

/** The heartbeat line of a company (look B): each record a spike, each quiet day flat; the quiet stretch at the end
    in the need's colour, ending in a dot at today. Flat means quiet: a Revive company is one coral line. It counts
    nothing itself: Python sends the days (`pulse`) and the days quiet (`quiet`), and the page prints the days quiet
    beside it as a figure. Nothing moves. */
export function Pulse({ points, quiet, days = 182, size = "s", kind, axis, label }: PulseProps) {
  const box = useRef<HTMLSpanElement>(null);
  const measured = useWidth(box, 640);
  if (points === null || points === undefined) return null;
  const shape: Shape = size === "l" ? { ...LARGE, w: Math.max(120, measured) } : SMALL;
  const { path, tail, end, dots } = draw(points, quiet, Math.max(1, days), shape);
  const picture = (
    <svg className={size === "l" ? "pulse pulse-l" : "pulse"} width={shape.w} height={shape.h} viewBox={`0 0 ${shape.w} ${shape.h}`} data-kind={kind} focusable="false" {...(label ? { role: "img", "aria-label": label } : { "aria-hidden": true })}>
      <path className="pulse-line" d={path} />
      {tail && <path className="pulse-quiet" d={tail} />}
      {dots.map((cx) => (
        <circle key={cx} className="pulse-dot" cx={cx} cy={shape.base} r={shape.dot} />
      ))}
      <circle className="pulse-now" cx={round(end)} cy={shape.base} r={shape.now} />
    </svg>
  );
  if (size !== "l") return picture;
  return (
    <span className="pulse-rail" ref={box} data-kind={kind}>
      {picture}
      {axis && (
        <span className="pulse-axis" aria-hidden={label ? undefined : true}>
          <span>{axis[0]}</span>
          <span>{axis[1]}</span>
        </span>
      )}
    </span>
  );
}
