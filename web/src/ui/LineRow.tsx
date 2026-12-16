import { type ReactNode, useId, useRef, useState } from "react";
import { Link, useLocation } from "react-router";

import { Avatar, ChannelIcon, MoveChip } from "./Chips";
import { Icon, type IconName, type MarkKind } from "./Icons";
import { Mark } from "./Mark";
import { Pulse, type PulsePoint } from "./Pulse";
import { remember, useCameBack } from "./Row";

/** A company as one line, in Python's words (Today's `companies[]`, a company's `next`). */
export interface LineCompany {
  id: string;
  name: string;
  /** Today's word for what it needs (its mark leads the line) */
  kind?: MarkKind;
  step: string;
  /** the step in a few words ("Get the signature"), drawn when the page asks for `short` */
  step_short?: string;
  /** the reason in full, under the short one when the line is opened */
  why?: string;
  /** the reason in a few words ("Verbal yes · Nov 27, 2026 · no warning since") */
  reason_short?: string;
  who?: string;
  role?: string;
  initials?: string;
  channel?: string;
  /** the drawing that stands for the channel, by Python's name (`channel_icon`) */
  channel_icon?: string;
  /** the stage moved since the review date before: {from, to} */
  move?: { from: string; to: string } | null;
  /** whose company it is when seen through a cover: "(Daniel Reyes)" */
  owner?: string;
  /** days since the last record that restarts the quiet clock: the figure at the end of the heartbeat line */
  quiet?: number | null;
  /** the same with its unit, as the line shows it ("3d"), Python's words */
  quiet_short?: string;
  /** the heartbeat line: [[days before the review date, records that day, restarts the quiet clock], …] */
  pulse?: PulsePoint[] | null;
}

/** Every part a line can draw beside the name and the step: pass it as `parts` for a line as look B draws Today. */
export const LINE_PARTS = { move: true, who: true, channel: true, pulse: true, quiet: true } as const;

export interface LineRowProps {
  company: LineCompany;
  /** the company's page, on the review date shown */
  href: string;
  /** the visible word of the line's one link: "Open" (labels.open) or "Open ABC Corp" (open_label) */
  openLabel: string;
  /** its accessible name: "Open ABC Corp" (open_name) */
  openName: string;
  /** the Open drawn as its word in a button (default), or as a chevron alone (the word is then its accessible name);
      the lead's Open is always a button */
  openAs?: "button" | "chevron";
  /** the reason button's accessible name, Python's word; until Python sends one, the button is named by the step */
  whyLabel?: string;
  /** the reason button's drawing: a chevron that turns (default), or the ⓘ */
  whyIcon?: Extract<IconName, "chev-down" | "info">;
  /** draw `step_short` in place of the step (the full step is then in the opened reason) */
  short?: boolean;
  /** which of the line's extra parts to draw: the stage moved (default), the person (and, with `role`, their role
      after the name), the channel, the heartbeat line, the days quiet (LINE_PARTS is what look B's Today draws). A
      part Python sent nothing for leaves its column empty, so the columns still line up down the lane */
  parts?: { move?: boolean; who?: boolean; role?: boolean; channel?: boolean; pulse?: boolean; quiet?: boolean };
  /** what the days-quiet figure is, for a screen reader and when it is pointed at: Python's word ("Quiet") */
  quietLabel?: string;
  /** Python named it as changed by the person's last action: the step carries the violet wash */
  changed?: boolean;
  /** the first company of the work, set larger, its Open the one solid button */
  lead?: boolean;
  /** anything else the page draws at the end of the line, before the reason button (a figure, a picture) */
  aside?: ReactNode;
  /** anything else the page draws in the opened reason, after it (the person with <Who>, the records) */
  more?: ReactNode;
  /** the reason drawn open at first (the gallery's open state; a page leaves it closed) */
  defaultOpen?: boolean;
}

/** One line per company (look B): its name (and the stage it moved from, in violet), the next step, the person and
    the channel, the heartbeat line, the days quiet, and the Open link at the right edge, in six columns that line up
    down a lane. The reason is folded until its button is pressed (the short reason, then the full one). The whole
    line opens the company (a stretched link); the reason button, and any control the page puts in `aside`, are their
    own targets above it. j / k walk the lines' Open (data-row-open); Back to the list puts the focus on the line that
    was opened. Put the lines in <Lines>: the line fits the width of its list (a container query), not of the window. */
export function LineRow({ company, href, openLabel, openName, openAs = "button", whyLabel, whyIcon = "chev-down", short, parts = { move: true }, quietLabel, changed, lead, aside, more, defaultOpen = false }: LineRowProps) {
  const [open, setOpen] = useState(defaultOpen);
  const base = useId();
  const link = useRef<HTMLAnchorElement>(null);
  const { pathname } = useLocation();
  const back = useCameBack(company.id, link);
  const step = short && company.step_short ? company.step_short : company.step;
  const reason = Boolean(company.reason_short || company.why || more);
  const chevron = openAs === "chevron" && !lead;
  const who = Boolean(parts.who && company.who);
  const channel = Boolean(parts.channel && company.channel);
  const meta = who || channel || Boolean(aside);
  const pulse = Boolean(parts.pulse && company.pulse);
  const quiet = parts.quiet && company.quiet !== null && company.quiet !== undefined;
  const classes = ["line", lead && "line-lead", open && "is-open"].filter(Boolean).join(" ");
  const openClass = lead ? "btn btn-primary line-open" : chevron ? "line-open line-open-chevron" : "btn btn-s line-open";
  return (
    <li className={classes} data-kind={company.kind}>
      <div className={back ? "line-row is-back" : "line-row"}>
        {company.kind && <Mark kind={company.kind} className="line-mark" />}
        <div className="line-head">
          <p className="line-name">
            <b>{company.name}</b>
            {company.owner && <span className="owner"> {company.owner}</span>}
          </p>
          {parts.move && company.move && <MoveChip move={company.move} />}
        </div>
        <div className="line-step-cell">
          <p className="line-step" id={`${base}-step`}>
            {changed ? <span className="is-changed">{step}</span> : step}
          </p>
          {reason && (
            <button
              type="button"
              className={whyIcon === "info" ? "line-why line-why-info" : "line-why"}
              aria-expanded={open}
              aria-controls={`${base}-why`}
              aria-label={whyLabel}
              aria-labelledby={whyLabel ? undefined : `${base}-step`}
              onClick={() => setOpen((now) => !now)}
            >
              <Icon name={whyIcon} />
            </button>
          )}
        </div>
        {meta && (
          <div className="line-meta">
            {who && (
              <p className="line-who">
                <Avatar initials={company.initials} size="s" />
                <span className="line-who-name">{company.who}</span>
                {parts.role && company.role && <span className="line-role">{company.role}</span>}
              </p>
            )}
            {channel && <ChannelIcon channel={company.channel ?? ""} icon={company.channel_icon} wordless />}
            {aside}
          </div>
        )}
        {pulse && (
          <span className="line-pulse">
            <Pulse points={company.pulse} quiet={company.quiet} />
          </span>
        )}
        {quiet && (
          <p className="line-quiet" title={quietLabel}>
            {/* "3d" seen; "3 days quiet" heard */}
            <span aria-hidden="true">{company.quiet_short || company.quiet}</span>
            <span className="unseen">
              {company.quiet}
              {quietLabel && ` ${quietLabel}`}
            </span>
          </p>
        )}
        <div className="line-end">
          <Link ref={link} className={openClass} to={href} state={{ from: company.id }} aria-label={openName} data-row-open="" onClick={() => remember(pathname, company.id)}>
            {chevron ? (
              <>
                <span className="unseen">{openLabel}</span>
                <Icon name="chev-right" />
              </>
            ) : (
              <>
                {openLabel}
                {lead && <Icon name="chev-right" />}
              </>
            )}
          </Link>
        </div>
      </div>
      {reason && (
        <div className="line-reason" id={`${base}-why`} hidden={!open}>
          {company.reason_short && <p className="line-reason-short">{company.reason_short}</p>}
          {short && company.step_short && company.step_short !== company.step && <p className="line-reason-step">{company.step}</p>}
          {company.why && <p className="line-reason-full">{company.why}</p>}
          {more}
        </div>
      )}
    </li>
  );
}

/** The lines of a lane, a hairline between them. `marked`: each line shows its own need's mark at its left edge (a
    list that is not inside a lane, where nothing else says the need). */
export function Lines({ children, label, marked }: { children: ReactNode; label?: string; marked?: boolean }) {
  return (
    <ul className={marked ? "lines lines-marked" : "lines"} aria-label={label}>
      {children}
    </ul>
  );
}
