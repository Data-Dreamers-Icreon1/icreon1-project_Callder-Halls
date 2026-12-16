// "How <leader> works" (dashboard/way.py), drawn as it comes: on the handover page (way.page) and on a company's proof
// tab "Way of working" (way.company). Every sentence, figure, order and label is Python's; each statement carries its
// label (On the record, Inferred, Not known), and an inferred one is framed dashed. Look B: a part of the way is a
// tile of short lines, its counts are figures, its notes stand behind its ⓘ, and a cell that rests on too few sales
// is drawn apart by Python's key (`few`), never by reading its words. Nothing is counted or worded here.
import "./way.css";

import type { ReactNode } from "react";

import type { WayEnded, WayLabels, WayLine, WayOpen, WaySection } from "../../types/handover";
import { InfoTip } from "../../ui/Chips";
import { Figure } from "../../ui/Figure";
import { Fold } from "../../ui/Fold";

/** One statement with its label in front. */
export function Stated({ line, labels }: { line: WayLine; labels: WayLabels }) {
  return (
    <p className="way-line" data-kind={line.kind}>
      <span className="way-kind">{labels[line.kind] ?? line.kind}</span>
      <span>{line.text}</span>
    </p>
  );
}

export function StatedList({ lines, labels }: { lines: WayLine[]; labels: WayLabels }) {
  return (
    <>
      {lines.map((line, index) => (
        <Stated key={`${index}-${line.text}`} line={line} labels={labels} />
      ))}
    </>
  );
}

/** A table of Python's cells under Python's headings; the first column names the row. `few`: for each row, the
    places of its cells that rest on too few sales (Python's key), drawn quieter in a dotted frame. */
function Cells({ head, rows, caption, few }: { head: string[]; rows: ReactNode[][]; caption?: string; few?: number[][] }) {
  return (
    <div className="way-scroll">
      <table className="way-table" data-columns={head.length}>
        {caption && <caption>{caption}</caption>}
        <thead>
          <tr>
            {head.map((name, index) => (index === 0 && !name ? <td key={index} /> : <th key={index} scope="col">{name}</th>))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, at) => (
            <tr key={at}>
              {row.map((cell, index) =>
                index === 0 ? (
                  <th key={index} scope="row">
                    {cell}
                  </th>
                ) : (
                  <td key={index} data-few={few?.[at]?.includes(index) || undefined}>
                    {few?.[at]?.includes(index) ? <span className="way-few">{cell}</span> : cell}
                  </td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** One part of the way of working, as a tile: its title in small capitals with its notes behind an ⓘ; its counts as
    figures (the book), its sentences then standing behind the ⓘ too; its table of short lines; its check against
    chance. */
export function Section({ section, labels }: { section: WaySection; labels: WayLabels }) {
  // the practice's column is drawn only when Python's head names it (a person who sees the practice's figures)
  const columns = (section.head?.length ?? 1) - 1;
  const figures = section.figures ?? [];
  const told = figures.length > 0 ? section.lines ?? [] : [];
  const notes = section.notes ?? [];
  // the places of the cells Python marks as resting on too few sales, row by row
  const place = (keys: string[], few?: string[]) => keys.flatMap((key, index) => (few?.includes(key) ? [index + 1] : []));
  return (
    <section className={figures.length ? "way-section way-section-figures" : "way-section"} data-key={section.key}>
      <h4 className="way-h">{section.title}</h4>
      {(told.length > 0 || notes.length > 0) && (
        <InfoTip label={section.title} align="end">
          {told.length > 0 && <StatedList lines={told} labels={labels} />}
          {notes.map((note) => (
            <span key={note} className="way-tip-line">
              {note}
            </span>
          ))}
        </InfoTip>
      )}
      {figures.length > 0 && (
        <div className="way-figures">
          {figures.map((figure) => (
            <Figure key={figure.key} n={figure.n} short={figure.short} size="m" />
          ))}
        </div>
      )}
      {section.lines && figures.length === 0 && <StatedList lines={section.lines} labels={labels} />}
      {section.head && section.rows && section.rows.length > 0 && (
        <Cells head={section.head} rows={section.rows.map((row) => [row.text, row.own, row.practice].slice(0, columns + 1))} few={section.rows.map((row) => place(["own", "practice"], row.few))} />
      )}
      {section.head &&
        section.groups?.map((group) =>
          group.rows.length > 0 ? (
            <Cells key={group.whose} caption={group.whose} head={section.head ?? []} rows={group.rows.map((row) => [row.text, row.signed, row.lost])} few={group.rows.map((row) => place(["signed", "lost"], row.few))} />
          ) : (
            <p key={group.whose} className="way-empty">
              <b>{group.whose}</b> <span className="way-few">{group.empty}</span>
            </p>
          ),
        )}
      {section.chance && <Stated line={section.chance} labels={labels} />}
    </section>
  );
}

/** One open opportunity against the leader's way: its lines, in Python's order. */
export function OpenLines({ item, labels }: { item: WayOpen; labels: WayLabels }) {
  return <StatedList lines={item.lines} labels={labels} />;
}

/** One finished sale: how it ended, what the forecast said at each look, what that comes to, and the firm's log. */
export function EndedLines({ sale, labels }: { sale: WayEnded; labels: WayLabels }) {
  return (
    <>
      <Stated line={sale.ended} labels={labels} />
      {sale.looks.map((look) => (
        <div key={look.days} className="way-look">
          <p className="way-look-head">{look.head}</p>
          <Stated line={{ kind: look.kind, text: look.text }} labels={labels} />
          {look.moved.length > 0 && (
            <ul className="way-moved">
              {look.moved.map((item) => (
                <li key={item.text}>
                  {item.text} <span className="quiet">({item.effect})</span>
                </li>
              ))}
            </ul>
          )}
          {look.moved_note && <p className="quiet">{look.moved_note}</p>}
        </div>
      ))}
      <Stated line={sale.says} labels={labels} />
      {sale.history && <p className="quiet">{sale.history}</p>}
      {sale.moved && (
        <div className="way-look">
          {sale.moved.title && <p className="way-look-head">{sale.moved.title}</p>}
          {sale.moved.text && <p>{sale.moved.text}</p>}
          {sale.moved.items.length > 0 && (
            <ul className="way-moved">
              {sale.moved.items.map((item) => (
                <li key={item.text}>
                  {item.text} <span className="quiet">({item.effect})</span>
                </li>
              ))}
            </ul>
          )}
          {sale.moved.records_title && <p className="way-look-head">{sale.moved.records_title}</p>}
          {sale.moved.records.length > 0 && (
            <ul className="way-moved">
              {sale.moved.records.map((record, index) => (
                <li key={index}>
                  <span className="quiet">{record.date}</span> {record.summary}
                </li>
              ))}
            </ul>
          )}
          {sale.moved.no_record && <p className="quiet">{sale.moved.no_record}</p>}
        </div>
      )}
      {sale.firm && <StatedList lines={sale.firm} labels={labels} />}
      {sale.path_title && sale.path_head && sale.path && sale.path.length > 0 && (
        <Fold quiet summary={sale.path_title}>
          <Cells head={sale.path_head} rows={sale.path.map((look) => [
              look.date,
              <>
                {look.said} {look.band && <span className="quiet">{look.band}</span>}
              </>,
            ])} />
        </Fold>
      )}
    </>
  );
}
