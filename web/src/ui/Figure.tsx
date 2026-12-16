import type { ReactNode } from "react";

import { InfoTip } from "./Chips";
import { Icon, type MarkKind } from "./Icons";
import { Mark } from "./Mark";

// Look B (November 30, 2026): a number as a big thin figure with a short label under it; the stage as a strip of
// chevrons; a lane with a glowing band for each attention mark. Every word and count is Python's.

/** A number set large and thin with its short label under it: "94" over "attention points", "9/30" over "need you".
    From Python's `{n, of?, short}` (Today's `numbers`, the company's `priority.score` and `priority.short`). Nothing
    is drawn when `n` is null (Python says there is no such number yet, as `changed` on the list's first date).
    Sizes: s 32px, m 46px (a rail), l 52px, xl 88px (the hero, lit from above on the deck). `tone`: the number in a
    need's own colour ("2 changed" in violet). `icon`: a drawing before the label; `after`: one after it (a chevron,
    when the figure opens something); `info`: an ⓘ beside the label. Drawn in spans, so a page may put a figure
    inside a link or a button (then without `info`: a button cannot hold another). */
export function Figure({
  n,
  of,
  short,
  size = "l",
  tone,
  info,
  infoLabel,
  icon,
  after,
}: {
  n: number | string | null | undefined;
  of?: number | null;
  short: string;
  size?: "s" | "m" | "l" | "xl";
  tone?: MarkKind;
  info?: ReactNode;
  infoLabel?: string;
  icon?: ReactNode;
  after?: ReactNode;
}) {
  if (n === null || n === undefined || n === "") return null;
  return (
    <span className={`big-figure big-figure-${size}`} data-kind={tone}>
      <span className="big-n">
        <span className="big-num">{n}</span>
        {of !== null && of !== undefined && <span className="big-of">/{of}</span>}
      </span>
      <span className="big-short">
        {icon}
        {short}
        {after && <span className="big-after">{after}</span>}
        {info && infoLabel && <InfoTip label={infoLabel}>{info}</InfoTip>}
      </span>
    </span>
  );
}

/** Python's own words with their number set as the figure: "About 7 in 10" drawn as About **7** in 10 (the Forecast
    tab). `text` is Python's sentence and `n` the number in it; the words are drawn as they are, in their order. When
    the number is not in the words, the words are drawn alone. */
export function OddsLine({ text, n }: { text: string; n: number | string | null | undefined }) {
  const number = n === null || n === undefined ? "" : String(n);
  // the number as a whole number of the sentence: "7" is not found inside "17"
  const found = number ? new RegExp(`(^|[^0-9])${number.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![0-9])`).exec(text) : null;
  if (!found) return <p className="odds-line">{text}</p>;
  const at = found.index + found[1].length;
  const before = text.slice(0, at).trim();
  const rest = text.slice(at + number.length).trim();
  return (
    <p className="odds-line">
      {before && <span>{before} </span>}
      <b>{number}</b>
      {rest && <span className="odds-rest"> {rest}</span>}
    </p>
  );
}

export interface StageStep {
  /** the stage's own name (Python's internal one, a key) */
  stage: string;
  /** its short label, always drawn */
  short: string;
  /** its full label, said to a screen reader and shown when pointed at, when it differs */
  full: string;
  state: "done" | "now" | "next";
}

/** The stage as a strip of chevrons (Python's `stage_strip`): the stages reached (ticked, on a blue wash), the stage
    now (filled, glowing on the deck), the stages it can still reach (outlined). The words are always drawn; the stage
    now is aria-current. Python's own stage name is on each chevron as data-stage: "Stalled" and "Lost" as the stage
    now are drawn in plain ink, not in the Act blue. */
export function StageStrip({ stages, label }: { stages: StageStep[]; label?: string }) {
  if (!stages.length) return null;
  return (
    <ol className="stage-strip" aria-label={label}>
      {stages.map((step) => (
        <li key={step.stage} className="stage-step" data-state={step.state} data-stage={step.stage} aria-current={step.state === "now" ? "step" : undefined} title={step.full !== step.short ? step.full : undefined}>
          <span className="stage-shape">
            {step.state === "done" && <Icon name="done-ring" />}
            <span aria-hidden={step.full !== step.short || undefined}>{step.short}</span>
            {step.full !== step.short && <span className="unseen">{step.full}</span>}
          </span>
        </li>
      ))}
    </ol>
  );
}

/** A lane for one attention mark (Act, Push, Verify, Revive, Hold): a panel washed with the need's colour, a glowing
    band down its left edge, and in its head the need's mark and word (and its count, when the page gives one); the
    rows stand under it. The word is Python's heading; the lane's heading level is h2 (the walk finds a company's Open
    under it). `info`: the mark's one line (Python's `sections[].line`), behind an ⓘ and said when the heading is
    pointed at (RULES.md rule 13), never repeated on the page. `aside`: what stands at the right end of the head (the
    name of a column of the lines under it, "Quiet", with its own ⓘ). `fold`: the lane's rows are folded behind these
    words (Hold: "21 companies need nothing this week"); the whole head then opens it, and holds no ⓘ (a summary
    holds words only). */
export function NeedBand({
  kind,
  word,
  count,
  id,
  info,
  infoLabel,
  fold,
  aside,
  defaultOpen,
  children,
}: {
  kind: MarkKind;
  word: string;
  count?: number | string | null;
  id?: string;
  info?: ReactNode;
  infoLabel?: string;
  fold?: string;
  aside?: ReactNode;
  /** a folded lane drawn open at first (the gallery's open state) */
  defaultOpen?: boolean;
  children: ReactNode;
}) {
  const band = id ?? `band-${kind}`;
  const name = (
    <h2 className="need-name" id={`${band}-name`} title={typeof info === "string" ? info : undefined}>
      <Mark kind={kind} />
      <span className="need-word">{word}</span>
      {count !== null && count !== undefined && count !== "" && <span className="need-count">{count}</span>}
    </h2>
  );
  return (
    <section className="need-band" data-kind={kind} id={band} aria-labelledby={`${band}-name`}>
      {fold ? (
        <details className="need-fold" open={defaultOpen || undefined}>
          <summary className="need-head">
            {name}
            <span className="need-fold-words">{fold}</span>
            <Icon name="chev-down" className="need-fold-mark" />
          </summary>
          <div className="need-body">{children}</div>
        </details>
      ) : (
        <>
          <header className="need-head">
            {name}
            {info && <InfoTip label={infoLabel ?? word}>{info}</InfoTip>}
            {aside && <span className="need-aside">{aside}</span>}
          </header>
          <div className="need-body">{children}</div>
        </>
      )}
    </section>
  );
}
