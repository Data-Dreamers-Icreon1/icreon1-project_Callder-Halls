import { useRef } from "react";

import { dayOf, useWidth } from "./common";

/** The Time line tab's picture (`time_line.picture`, Package P). */
export interface TimelinePicture {
  label: string;
  start: string;
  end: string;
  ticks: { iso: string; label: string }[];
  stages: { iso: string; label: string }[];
  marks: { iso: string; kind: "real" | "fact" | "exposure"; said: string }[];
  quiet: { from: string; to: string; label: string }[];
  legend: { real: string; fact: string; exposure: string; quiet: string };
  /** the lanes' names, when Python sends them ("Stage", "Real steps", "Not interest") */
  lanes?: { stage: string; real: string; exposure: string };
}

const LEFT = 96;
const RIGHT = 12;
const STAGE_TOP = 22;
const STAGE_H = 86;
const REAL_Y = 140;
const EXPOSURE_Y = 178;
const AXIS_Y = 198;
const HEIGHT = 222;

/** RecordTimeline (Background and proof, Time line): the stage as steps over time, the real steps on one lane (facts
    as small squares under them), the firm's own outreach on another (open: not interest), quiet stretches shaded with
    their days, the review date as a dotted line. The list of records under it is the text equivalent. */
export function RecordTimeline({ picture }: { picture: TimelinePicture }) {
  const box = useRef<HTMLDivElement>(null);
  const width = Math.max(480, useWidth(box, 1000));
  const from = dayOf(picture.start);
  const to = Math.max(dayOf(picture.end), from + 1);
  const x = (iso: string) => LEFT + ((dayOf(iso) - from) / (to - from)) * (width - LEFT - RIGHT);
  // each stage stands at the level of its first showing, so a stage seen again returns to its own line
  const levels = new Map<string, number>();
  picture.stages.forEach((stage) => levels.has(stage.label) || levels.set(stage.label, levels.size));
  const step = levels.size > 1 ? (STAGE_H - 22) / (levels.size - 1) : 0;
  const y = (label: string) => STAGE_TOP + STAGE_H - 10 - (levels.get(label) ?? 0) * step;
  const path = picture.stages
    .map((stage, index) => {
      const next = picture.stages[index + 1];
      const x1 = x(stage.iso);
      const x2 = next ? x(next.iso) : x(picture.end);
      return `${index ? "V" : "M"}${index ? y(stage.label) : `${x1} ${y(stage.label)}`} H${x2}`;
    })
    .join(" ");
  // marks of the same kind on the same day stand one above the other
  const seen = new Map<string, number>();
  const placed = picture.marks.map((mark) => {
    const key = `${mark.kind}:${mark.iso}`;
    const n = seen.get(key) ?? 0;
    seen.set(key, n + 1);
    return { ...mark, n };
  });
  return (
    <figure className="timeline-figure">
      <ul className="timeline-legend quiet">
        <li>
          <svg viewBox="0 0 10 10" aria-hidden="true">
            <circle cx="5" cy="5" r="4" className="real" />
          </svg>
          {picture.legend.real}
        </li>
        <li>
          <svg viewBox="0 0 10 10" aria-hidden="true">
            <rect x="2" y="2" width="6" height="6" className="fact" />
          </svg>
          {picture.legend.fact}
        </li>
        <li>
          <svg viewBox="0 0 10 10" aria-hidden="true">
            <circle cx="5" cy="5" r="3.6" className="exposure" />
          </svg>
          {picture.legend.exposure}
        </li>
        <li>
          <svg viewBox="0 0 16 10" aria-hidden="true">
            <rect x="0" y="2" width="16" height="8" className="quiet-span" />
            <line x1="0" x2="16" y1="2" y2="2" className="quiet-edge" />
          </svg>
          {picture.legend.quiet}
        </li>
      </ul>
      <div className="timeline-box" ref={box}>
        <svg className="timeline-pic" width={width} height={HEIGHT} viewBox={`0 0 ${width} ${HEIGHT}`} aria-hidden="true" focusable="false">
          {picture.quiet.map((span) => (
            <g key={span.from}>
              <rect className="quiet-span" x={x(span.from)} y={REAL_Y - 30} width={Math.max(2, x(span.to) - x(span.from))} height={EXPOSURE_Y - REAL_Y + 42} />
              <line className="quiet-edge" x1={x(span.from)} x2={x(span.to)} y1={REAL_Y - 30} y2={REAL_Y - 30} />
              <text className="quiet-label" x={(x(span.from) + x(span.to)) / 2} y={REAL_Y - 15} textAnchor="middle">
                {span.label}
              </text>
            </g>
          ))}
          {picture.lanes && (
            <g className="lane-names">
              <text className="tick" x={0} y={STAGE_TOP + STAGE_H / 2}>
                {picture.lanes.stage}
              </text>
              <text className="tick" x={0} y={REAL_Y + 4}>
                {picture.lanes.real}
              </text>
              <text className="tick" x={0} y={EXPOSURE_Y + 4}>
                {picture.lanes.exposure}
              </text>
            </g>
          )}
          <line className="lane" x1={LEFT} x2={width - RIGHT} y1={REAL_Y} y2={REAL_Y} />
          <line className="lane" x1={LEFT} x2={width - RIGHT} y1={EXPOSURE_Y} y2={EXPOSURE_Y} />
          {picture.stages.length > 0 && <path className="stage-line" d={path} />}
          {picture.stages.map((stage, index) => (
            <g key={`${stage.iso}-${index}`}>
              <circle cx={x(stage.iso)} cy={y(stage.label)} r={2.6} className="real" />
              <text className="stage-label" x={x(stage.iso) + 5} y={y(stage.label) - 6}>
                {stage.label}
              </text>
            </g>
          ))}
          {placed.map((mark, index) =>
            mark.kind === "real" ? (
              <circle key={index} className="real" cx={x(mark.iso)} cy={REAL_Y - mark.n * 7} r={4}>
                <title>{mark.said}</title>
              </circle>
            ) : mark.kind === "fact" ? (
              <rect key={index} className="fact" x={x(mark.iso) - 2.5} y={REAL_Y + 7 + mark.n * 6} width={5} height={5}>
                <title>{mark.said}</title>
              </rect>
            ) : (
              <circle key={index} className="exposure" cx={x(mark.iso)} cy={EXPOSURE_Y - mark.n * 7} r={3.2}>
                <title>{mark.said}</title>
              </circle>
            ),
          )}
          <line className="now" x1={x(picture.end)} x2={x(picture.end)} y1={4} y2={AXIS_Y - 4} />
          {picture.ticks.map((tick, index) => (
            <text key={tick.iso} className={index === picture.ticks.length - 1 && tick.iso === picture.end ? "tick tick-now" : "tick"} x={x(tick.iso)} y={AXIS_Y + 14} textAnchor={index === picture.ticks.length - 1 && tick.iso === picture.end ? "end" : "middle"}>
              {tick.label}
            </text>
          ))}
        </svg>
      </div>
      <figcaption className="unseen">{picture.label}</figcaption>
    </figure>
  );
}

/** How Daniel works (`way.ticks`, idea-daniel / Package P): a 0 to `max` days axis with a tick every 50 days; the
    leader's middle days as 2 px ink ticks with their labels at 30 degrees, the practice's as 1 px ticks. The table
    of numbers beside it (`way.numbers`) is the text equivalent. */
export function WayTicks({ ticks, legend }: { ticks: { max: number; his: { label: string; day: number }[]; practice: { day: number }[] }; legend?: { his: string; practice: string } }) {
  const box = useRef<HTMLDivElement>(null);
  const width = Math.max(360, useWidth(box, 640));
  const left = 8;
  const right = 24;
  const max = ticks.max || 1;
  const x = (day: number) => left + (Math.max(0, Math.min(max, day)) / max) * (width - left - right);
  const axisY = 96;
  const every = Array.from({ length: Math.floor(max / 50) + 1 }, (_, index) => index * 50);
  return (
    <figure className="way-ticks">
      <div ref={box}>
        <svg className="way-pic" width={width} height={124} viewBox={`0 0 ${width} 124`} aria-hidden="true" focusable="false">
          <line className="axis" x1={left} x2={width - right} y1={axisY} y2={axisY} />
          {every.map((day) => (
            <g key={day}>
              <line className="axis" x1={x(day)} x2={x(day)} y1={axisY} y2={axisY + 5} />
              <text className="tick" x={x(day)} y={axisY + 19} textAnchor="middle">
                {day}
              </text>
            </g>
          ))}
          {ticks.practice.map((tick, index) => (
            <line key={`p${index}`} className="practice" x1={x(tick.day)} x2={x(tick.day)} y1={axisY - 22} y2={axisY} />
          ))}
          {ticks.his.map((tick) => (
            <g key={tick.label}>
              <line className="his" x1={x(tick.day)} x2={x(tick.day)} y1={axisY - 30} y2={axisY} />
              <text className="his-label" x={x(tick.day)} y={axisY - 34} transform={`rotate(-30 ${x(tick.day)} ${axisY - 34})`}>
                {tick.label}
              </text>
            </g>
          ))}
        </svg>
      </div>
      {legend && (
        <figcaption className="way-legend quiet">
          <span>
            <i className="his" aria-hidden="true" />
            {legend.his}
          </span>
          <span>
            <i className="practice" aria-hidden="true" />
            {legend.practice}
          </span>
        </figcaption>
      )}
    </figure>
  );
}
