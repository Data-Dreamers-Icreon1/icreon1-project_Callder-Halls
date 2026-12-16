import type { ElementType, ReactNode } from "react";

import { Avatar } from "./Chips";
import { Icon, type MarkKind } from "./Icons";
import { Mark } from "./Mark";

// Look B, "Command deck" (November 30, 2026): the panels every page stands on. A pane lies on the canvas; the deck is
// the hero pane of a list page (the date, the hero figure, the cubes, two figures); the step card is the hero pane of
// a company's page. Tiles and pills are what a pane or a drawer holds. Every word is Python's: these parts only
// arrange what the page gives them.

/** A pane: a panel with a hairline and a soft shadow. With `kind` it is washed with that need's colour from the left
    and carries its glowing band on its left edge (a lane that is not a list of lines). `pad`: its own padding (a
    pane that holds a table, a tab row or a list brings its own). `as`: the element it is ("section" with a `label`
    or `labelledBy`, "div" by default). */
export function Pane({ kind, pad = true, as: Tag = "div", label, labelledBy, id, className, children }: { kind?: MarkKind; pad?: boolean; as?: ElementType; label?: string; labelledBy?: string; id?: string; className?: string; children: ReactNode }) {
  return (
    <Tag className={["pane", pad && "pane-pad", className].filter(Boolean).join(" ")} data-kind={kind} id={id} aria-label={label} aria-labelledby={labelledBy}>
      {children}
    </Tag>
  );
}

/** The deck: the hero pane at the top of a list page, with a faint dot grid and (on the dark deck) a blue glow from
    below. `top`: its first line (the review date's stepper at the left; what the page puts in `end` at the right:
    "Add Week 4"). `hero`: the hero figure ("9/30 need you"). `children`: the picture (the cubes). `figures`: the
    figures at its right ("2 changed", "6 new records"), each a <Figure> (or a button or link that holds one). */
export function Deck({ label, top, end, hero, figures, children }: { label: string; top?: ReactNode; end?: ReactNode; hero?: ReactNode; figures?: ReactNode; children?: ReactNode }) {
  return (
    <section className="deck" aria-label={label}>
      {(top || end) && (
        <div className="deck-top">
          {top}
          {end && <div className="deck-end">{end}</div>}
        </div>
      )}
      <div className="deck-body">
        {hero && <div className="deck-hero">{hero}</div>}
        <div className="deck-main">{children}</div>
        {figures && <div className="deck-figures">{figures}</div>}
      </div>
    </section>
  );
}

export interface DateArrow {
  /** the arrow's accessible name and tooltip, Python's words ("The review date before") */
  name: string;
  onPress?: () => void;
  /** there is no date that way: the arrow is dimmed, keeps the focus if it had it, and ignores the press */
  disabled?: boolean;
}

/** The review date in one small box: ‹ Nov 30, 2026 ›. `date` is Python's short date ("Nov 30, 2026"); its year is
    drawn quieter. The arrows are buttons named by Python; no key but Enter and Space presses them (a clicker's
    arrow keys do nothing). `at` and `of`: which of the list's review dates this is (the third of four), drawn as
    small dashes beside the box; decoration, never a row of earlier weeks. */
export function DateStep({ label, date, before, after, at, of }: { label: string; date: string; before: DateArrow; after: DateArrow; at?: number; of?: number }) {
  const cut = date.lastIndexOf(" ");
  const arrow = (which: DateArrow, icon: "back" | "fwd") => (
    <button
      type="button"
      className="date-step-arrow"
      aria-label={which.name}
      title={which.name}
      aria-disabled={which.disabled || undefined}
      onClick={() => {
        if (!which.disabled) which.onPress?.();
      }}
    >
      <Icon name={icon} />
    </button>
  );
  return (
    <>
      <div className="date-step" role="group" aria-label={label}>
        {arrow(before, "back")}
        <b className="date-step-date">
          {cut > 0 ? date.slice(0, cut) : date}
          {cut > 0 && <span>{date.slice(cut + 1)}</span>}
        </b>
        {arrow(after, "fwd")}
      </div>
      {of !== undefined && of > 1 && at !== undefined && (
        <span className="date-marks" aria-hidden="true">
          {Array.from({ length: of }, (_, index) => (
            <i key={index} className={index === at ? "is-on" : undefined} />
          ))}
        </span>
      )}
    </>
  );
}

/** The company's next step as the hero pane of its page: the need's mark and word, the step (the largest line of the
    page), one reason line, the person; beside them the actions; under them the rail (the long heartbeat line
    and two figures). `under`: what an action opened, inside the card, when the page draws it there. */
export function StepCard({
  kind,
  word,
  step,
  stepId,
  reason,
  who,
  actions,
  rail,
  under,
  label,
}: {
  kind: MarkKind;
  /** the need's word, Python's ("Act") */
  word: string;
  /** the next step, Python's sentence */
  step: ReactNode;
  /** an id for the step's line (a button elsewhere may be named by it) */
  stepId?: string;
  /** the one reason line (Python's `reason_short`); a <b> in it is drawn strong */
  reason?: ReactNode;
  /** the person the step names: <Who … size="m" />, and what the page offers beside them (Email …) */
  who?: ReactNode;
  /** <Actions … /> */
  actions?: ReactNode;
  /** <Pulse size="l" … /> and the figures, in one row under a hairline */
  rail?: ReactNode;
  under?: ReactNode;
  /** the card's name for a screen reader (Python's label for the next step) */
  label?: string;
}) {
  return (
    <section className="step-card" data-kind={kind} aria-label={label}>
      {/* the card measures itself (a container), so its columns are an element inside it: a narrow card, on a phone
          or beside something, puts the actions under the step */}
      <div className="step-card-in">
        <div className="step-card-main">
          <p className="step-card-mark">
            <Mark kind={kind} />
            {word}
          </p>
          <p className="step-card-step" id={stepId}>
            {step}
          </p>
          {reason && <p className="step-card-why">{reason}</p>}
          {who && <div className="step-card-who">{who}</div>}
        </div>
        {actions && <div className="step-card-acts">{actions}</div>}
        {rail && <div className="step-card-rail">{rail}</div>}
        {under && <div className="step-card-under">{under}</div>}
      </div>
    </section>
  );
}

/** A tile: a small raised card inside a pane or a drawer (a company's new records, a record with its source, a thing
    that raised the forecast). `head`: its first line, strong; `aside`: at the right of the head (a need's word with
    its mark: pass `kind` and the head carries the need's bar). `pad`: padding for a tile of plain words. */
export function Tile({ kind, head, aside, pad, className, children }: { kind?: MarkKind; head?: ReactNode; aside?: ReactNode; pad?: boolean; className?: string; children?: ReactNode }) {
  return (
    <div className={["tile", pad && "tile-pad", className].filter(Boolean).join(" ")} data-kind={kind}>
      {head && (
        <div className="tile-head">
          <span>{head}</span>
          {aside && (
            <span className="tile-aside">
              {kind && <Mark kind={kind} />}
              {aside}
            </span>
          )}
        </div>
      )}
      {children}
    </div>
  );
}

/** A person in a row of people (the decision makers): their round mark, name and role. Put pills in <ul class="pills">. */
export function Pill({ name, role, initials, children }: { name: string; role?: string; initials?: string; children?: ReactNode }) {
  return (
    <li className="pill">
      <Avatar initials={initials} size="s" />
      <b>{name}</b>
      {role && <i>{role}</i>}
      {children}
    </li>
  );
}

/** A kicker: the small capitals over a part of a pane or a drawer ("To confirm", "The records", "Raised by"), with
    its drawing and, when the page gives one, its count. `as`: a heading when the part needs one (h2, h3). */
export function Kick({ icon, n, as: Tag = "p", id, children }: { icon?: ReactNode; n?: ReactNode; as?: ElementType; id?: string; children: ReactNode }) {
  return (
    <Tag className="kick" id={id}>
      {icon}
      {children}
      {n !== undefined && n !== null && n !== "" && <span className="kick-n">{n}</span>}
    </Tag>
  );
}
