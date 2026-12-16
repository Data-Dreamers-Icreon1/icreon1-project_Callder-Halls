import { useRef } from "react";
import { useNavigate } from "react-router";

import type { MarkKind } from "../Icons";
import { useWidth } from "./common";

/** Pipeline's `map` (Package P): a line for each of Today's five words, a column for each stage. */
export interface WeekMapData {
  label: string;
  columns: { stage: string; label: string; n: number }[];
  rows: {
    kind: MarkKind;
    word: string;
    cells: { stage: string; n?: number; companies?: { id: string; name: string; changed: boolean }[] }[];
  }[];
  legend: { needs: string; rest: string; changed: string };
  /** the words at the left of the counts' line ("30 companies"), when Python sends them */
  total?: string;
}

const NAME_W = 124; // the rows' words
const HEAD_H = 46; // the stages' names, the axis and its arrow
const ROW_H = 32;
const REST_H = 48; // Hold's line holds more marks
const FOOT_H = 30; // the counts
const DOT = 12;
const GAP = 5;
const PER_LINE = 5;

/** The week map (Pipeline, top): one 12 px mark per company in its cell (filled in its pencil; Hold open), up to 5 a
    line; a cell of more than 15 companies shows Python's number instead. A 2 px ring of the Changed pencil around a
    company whose stage is different since the review date before. Each mark is a link out of the Tab order (the table
    under it is the keyboard's way). The caption is Python's label; the legend is Python's words. */
export function WeekMap({ map, href }: { map: WeekMapData; href: (id: string) => string }) {
  const box = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();
  const width = Math.max(560, useWidth(box, 1100));
  const columns = map.columns.length || 1;
  const colW = (width - NAME_W) / columns;
  const heights = map.rows.map((row) => (row.kind === "rest" ? REST_H : ROW_H));
  const tops = heights.map((_, index) => HEAD_H + heights.slice(0, index).reduce((sum, h) => sum + h, 0));
  const bodyH = heights.reduce((sum, h) => sum + h, 0);
  const height = HEAD_H + bodyH + FOOT_H;
  const colX = (index: number) => NAME_W + index * colW;
  const at = (stage: string) => map.columns.findIndex((column) => column.stage === stage);
  return (
    <figure className="week-map-figure">
      <div className="week-map-scroll" ref={box}>
        <svg className="week-map" width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden="true" focusable="false">
          {map.columns.map((column, index) => (
            <g key={column.stage}>
              <text className="col-name" x={colX(index) + 4} y={18}>
                {column.label}
              </text>
              <line className="axis" x1={colX(index) + 4} x2={colX(index) + 4} y1={28} y2={34} />
              <text className="n" x={colX(index) + 4} y={HEAD_H + bodyH + 20}>
                {column.n}
              </text>
            </g>
          ))}
          <line className="axis" x1={NAME_W} x2={width - 6} y1={31} y2={31} />
          <path className="axis" d={`M${width - 12} 26 L${width - 4} 31 L${width - 12} 36`} fill="none" />
          {map.total && (
            <text className="n" x={0} y={HEAD_H + bodyH + 20}>
              {map.total}
            </text>
          )}
          {map.rows.map((row, r) => (
            <g key={row.kind} data-kind={row.kind}>
              <line className="grid" x1={0} x2={width} y1={tops[r] + heights[r]} y2={tops[r] + heights[r]} />
              <text className="row-name" x={0} y={tops[r] + 20}>
                {row.word}
              </text>
              {row.cells.map((cell) => {
                const c = at(cell.stage);
                if (c < 0) return null;
                const x0 = colX(c) + 4;
                if (!cell.companies) {
                  return cell.n ? (
                    <text key={cell.stage} className="n cell-n" x={x0} y={tops[r] + 20}>
                      {cell.n}
                    </text>
                  ) : null;
                }
                return cell.companies.map((company, i) => {
                  const cx = x0 + DOT / 2 + (i % PER_LINE) * (DOT + GAP);
                  const cy = tops[r] + 4 + DOT / 2 + Math.floor(i / PER_LINE) * (DOT + GAP) + (row.kind === "rest" ? 0 : 4);
                  return (
                    <a
                      key={company.id}
                      href={href(company.id)}
                      tabIndex={-1}
                      onClick={(event) => {
                        event.preventDefault();
                        navigate(href(company.id), { state: { from: company.id } });
                      }}
                    >
                      <title>{company.name}</title>
                      {company.changed && <circle className="ring" cx={cx} cy={cy} r={DOT / 2 + 3} />}
                      <circle className={row.kind === "rest" ? "dot dot-rest" : "dot"} cx={cx} cy={cy} r={DOT / 2 - (row.kind === "rest" ? 0.75 : 0)} />
                    </a>
                  );
                });
              })}
            </g>
          ))}
        </svg>
      </div>
      <figcaption className="week-map-legend">
        <span className="week-map-label">{map.label}</span>
        <span>
          <svg className="legend-dot" viewBox="0 0 12 12" aria-hidden="true">
            <circle cx="6" cy="6" r="5" className="dot" />
          </svg>
          {map.legend.needs}
        </span>
        <span>
          <svg className="legend-dot" viewBox="0 0 12 12" aria-hidden="true">
            <circle cx="6" cy="6" r="4.6" className="dot-rest" />
          </svg>
          {map.legend.rest}
        </span>
        <span>
          <svg className="legend-dot" viewBox="0 0 18 18" aria-hidden="true">
            <circle cx="9" cy="9" r="8" className="ring" />
            <circle cx="9" cy="9" r="5" className="dot" />
          </svg>
          {map.legend.changed}
        </span>
      </figcaption>
    </figure>
  );
}
