import type { ReactNode } from "react";

/** The record a number stands for, in Python's words (Ask's `cited`). */
export interface CitedRecord {
  n: number;
  date: string;
  line: string;
  summary: string;
  fields: [string, string][];
}

/** The number beside a sentence of an answer: a 28x28 button named by its number only. Open: its record is drawn
    (by the page, with <Cited>, beside the answer or under the sentence). Opened once: dashed, so it reads as seen. */
export function Cite({ n, open, seen, onToggle, controls, title }: { n: number; open: boolean; seen?: boolean; onToggle: () => void; controls: string; title?: string }) {
  return (
    <button type="button" className="cite" aria-expanded={open} aria-controls={controls} data-seen={seen && !open ? "true" : undefined} title={title} onClick={onToggle}>
      {n}
    </button>
  );
}

/** A cited record: its date and line, its summary, and the fields of its row as the file holds them. */
export function Cited({ id, record, head }: { id: string; record: CitedRecord; head?: ReactNode }) {
  return (
    <div className="cited" id={id}>
      {head}
      <p>
        <b>{record.date}</b> {record.line}
      </p>
      {record.summary && <p className="second">{record.summary}</p>}
      {record.fields.length > 0 && (
        <dl className="record-row-fields">
          {record.fields.map(([name, value]) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}

/** A small statement of figures: label (and its line) left, the figure right in the serif. */
export function Figures({ items, label }: { items: { label: string; line?: string; value: ReactNode }[]; label?: string }) {
  return (
    <dl className="figures" aria-label={label}>
      {items.map((item) => (
        <div key={item.label}>
          <dt>
            {item.label}
            {item.line && <small>{item.line}</small>}
          </dt>
          <dd>{item.value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** A thing that lies on the paper (the handover sheet on its page, a record opened beside an answer): white, a
    hairline, the one sheet shadow, square corners, its head over a double rule. It prints alone. */
export function Sheet({ id, title, aside, children, className }: { id: string; title: ReactNode; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={className ? `paper-sheet ${className}` : "paper-sheet"} aria-labelledby={`${id}-title`} id={id}>
      <header className="paper-sheet-head">
        <h2 id={`${id}-title`}>{title}</h2>
        {aside && <div className="paper-sheet-aside">{aside}</div>}
      </header>
      {children}
    </section>
  );
}
