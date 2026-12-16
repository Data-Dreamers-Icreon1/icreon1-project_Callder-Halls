import type { ReactNode } from "react";

import { IconOf } from "./Icons";
import { type MarkKind, MarkWord } from "./Mark";

/** One part of a page under its kicker: its name in small capitals (the part's heading, an h2), its content after it. */
export function Band({ id, name, count, kind, children, className }: { id: string; name: ReactNode; count?: ReactNode; kind?: MarkKind; children: ReactNode; className?: string }) {
  const head = `${id}-name`;
  return (
    <section className={className ? `band ${className}` : "band"} id={id} aria-labelledby={head}>
      <h2 className="band-name" id={head}>
        {kind ? <MarkWord kind={kind}>{name}</MarkWord> : name}
        {count !== undefined && count !== null && count !== "" && <span className="n">{count}</span>}
      </h2>
      <div className="band-body">{children}</div>
    </section>
  );
}

export interface StateItem {
  text: string;
  /** an attention word: drawn with its mark */
  kind?: MarkKind;
  /** a reading (tone): underlined dashed, opens nothing; files: the records come from the person's own files */
  look?: "reading" | "files";
  /** the drawing that stands for the label, by Python's name (dashboard/views/icons.py: "trend-up", "confidence-3") */
  icon?: string;
  /** the drawing's colour when Python gives the label a tone: good (green), warn (amber), bad (coral) */
  tone?: "good" | "warn" | "bad";
  /** Python's line shown when the label is pointed at ("A reading of the words, not evidence") */
  title?: string;
}

/** A company's labels as a row of chips, from Python: stage, trend (with its drawing), confidence (with its bars), need
    (with its mark), tone, files, fee. */
export function StateLine({ items }: { items: StateItem[] }) {
  if (!items.length) return null;
  return (
    <p className="state">
      {items.map((item, index) => (
        <span key={`${index}-${item.text}`} data-tone={item.tone} title={item.title}>
          {!item.kind && <IconOf name={item.icon} />}
          {item.kind ? <MarkWord kind={item.kind}>{item.text}</MarkWord> : item.look === "reading" ? <span className="reading">{item.text}</span> : item.text}
        </span>
      ))}
    </p>
  );
}
