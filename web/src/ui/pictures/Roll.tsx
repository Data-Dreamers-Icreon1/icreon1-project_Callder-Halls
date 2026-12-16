import { Fragment, useLayoutEffect, useRef } from "react";

import type { MarkKind } from "../Icons";
import { lessMovement } from "./common";

export interface RollGroup {
  kind: MarkKind;
  /** the group's words, Python's: "2 to act" */
  word: string;
  /** the companies in the group, in Python's order */
  ids: string[];
}

const MOST_TRAVEL = 12; // at most this many marks travel when the review date changes
const APART_MS = 14;

/** The roll (Today, under the brief): every company as a mark in its group, each group followed by its words as one
    link to its band (#band-<kind>). The marks are drawn, not pressed; each has the company's name and step as its
    title. When the review date changes, a mark whose group changed travels to its new place (none with less
    movement). The words are the text equivalent. */
export function Roll({ label, groups, titles }: { label: string; groups: RollGroup[]; titles?: Record<string, string> }) {
  const root = useRef<HTMLDivElement>(null);
  const before = useRef<Map<string, { kind: string; x: number; y: number }>>(new Map());
  const signature = groups.map((group) => `${group.kind}:${group.ids.join(",")}`).join("|");

  useLayoutEffect(() => {
    const el = root.current;
    if (!el) return;
    const now = new Map<string, { kind: string; x: number; y: number }>();
    el.querySelectorAll<SVGElement>("[data-id]").forEach((mark) => {
      const box = mark.getBoundingClientRect();
      now.set(mark.dataset.id ?? "", { kind: mark.dataset.kind ?? "", x: box.left, y: box.top });
    });
    const was = before.current;
    before.current = now;
    if (!was.size || lessMovement() || typeof Element.prototype.animate !== "function") return;
    let moved = 0;
    el.querySelectorAll<SVGElement>("[data-id]").forEach((mark) => {
      const id = mark.dataset.id ?? "";
      const old = was.get(id);
      const here = now.get(id);
      if (!old || !here || old.kind === here.kind || moved >= MOST_TRAVEL) return;
      const delay = moved * APART_MS;
      moved += 1;
      mark.animate([{ transform: `translate(${old.x - here.x}px, ${old.y - here.y}px)` }, { transform: "translate(0, 0)" }], {
        duration: 360,
        delay,
        easing: "cubic-bezier(0.2, 0, 0, 1)",
        fill: "backwards",
      });
    });
  }, [signature]);

  return (
    <div className="roll" role="group" aria-label={label} ref={root}>
      {groups.map((group) => (
        <div className="roll-group" data-kind={group.kind} key={group.kind}>
          <span className="roll-marks" aria-hidden="true">
            {group.ids.map((id) => (
              <svg className="mark" data-kind={group.kind} data-id={id} key={id} focusable="false">
                {titles?.[id] && <title>{titles[id]}</title>}
                <use href={`#n-${group.kind}`} />
              </svg>
            ))}
          </span>
          <a className="roll-word" href={`#band-${group.kind}`}>
            {group.word}
          </a>
        </div>
      ))}
    </div>
  );
}

/** StageHistory (Overview): the stage table itself, with a small ink bar before each count (earlier dates in grey,
    the newest in ink), the newest date's column on the green wash, the total under a double rule. Every number is
    written; `heights` (0 to 100, of the largest count) is Python's. `at`: the column of the review date the page
    shows, lit in place of the newest (b-mgmt, November 30, 2026). */
export function StageHistory({ caption, head, rows, total, at }: { caption?: string; head: string[]; rows: { label: string; counts: number[]; heights?: number[] }[]; total?: { label: string; counts: number[] }; at?: number }) {
  const last = at ?? head.length - 2; // the first heading names the stage column; the newest date is the last
  return (
    <table className="statement stage-history">
      {caption && <caption>{caption}</caption>}
      <thead>
        <tr>
          {head.map((name, index) => (
            <th key={`${index}-${name}`} scope="col" className={index ? (index - 1 === last ? "num is-newest" : "num") : undefined}>
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.label}>
            <th scope="row">{row.label}</th>
            {row.counts.map((count, index) => (
              <td key={index} className={index === last ? "num is-newest" : "num"}>
                {row.heights && (
                  <span className={index === last ? "history-bar is-newest" : "history-bar"} aria-hidden="true">
                    <i style={{ width: `${Math.max(0, Math.min(100, row.heights[index] ?? 0))}%` }} />
                  </span>
                )}
                <span className={count ? undefined : "zero"}>{count}</span>
              </td>
            ))}
          </tr>
        ))}
        {total && (
          <tr className="total">
            <th scope="row">{total.label}</th>
            {total.counts.map((count, index) => (
              <Fragment key={index}>
                <td className={index === last ? "num is-newest" : "num"}>{count}</td>
              </Fragment>
            ))}
          </tr>
        )}
      </tbody>
    </table>
  );
}
