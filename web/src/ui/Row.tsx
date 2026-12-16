import { type ReactNode, type RefObject, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigationType } from "react-router";

import { MarkWord } from "./Mark";

/** A company as a row or the lead shows it. Every field is Python's words; the page maps its answer onto these. */
export interface RowCompany {
  /** the company's id (the row remembers it was opened, so Back puts the focus on it again) */
  id: string;
  /** the company's name, set first and strong */
  name: string;
  /** what follows the name on the first line: " · Proposal · Medium confidence" */
  line?: string;
  /** whose company it is when seen through a cover: "(Daniel Reyes)", in the Push pencil */
  owner?: string;
  step: string;
  who?: string;
  channel?: string;
  why?: string;
}

// The row of each list that was opened last, by the list's address: when the person comes back to that list with
// Back, the focus goes to that row's Open, with a ring for 1.2 s (BUILD-SPEC 2.6, rule 4).
const opened = new Map<string, string>();
const BACK_RING_MS = 1200;

/** Whether this row is the one the person came back from (Back to the list), and the ring's time while it shows. */
export function useCameBack(id: string, open: RefObject<HTMLElement>): boolean {
  const { pathname } = useLocation();
  const how = useNavigationType();
  const [ring, setRing] = useState(false);
  useEffect(() => {
    if (how !== "POP" || opened.get(pathname) !== id || !open.current) return;
    opened.delete(pathname);
    // the place in the list is the router's (ScrollRestoration): the focus must not scroll it
    open.current.focus({ preventScroll: true });
    setRing(true);
    const done = window.setTimeout(() => setRing(false), BACK_RING_MS);
    return () => window.clearTimeout(done);
  }, [how, pathname, id, open]);
  return ring;
}

export function remember(pathname: string, id: string) {
  opened.set(pathname, id);
}

/** The quiet line under a step: what changed (the Changed pencil), how long the step has stood, the person's note. */
function Notes({ news, notes }: { news?: string; notes?: string[] }) {
  const quiet = (notes ?? []).filter(Boolean);
  if (!news && !quiet.length) return null;
  return (
    <p className="row-note">
      {news && <MarkWord kind="changed">{news}</MarkWord>}
      {quiet.map((note) => (
        <span key={note}>{note}</span>
      ))}
    </p>
  );
}

export interface RowProps {
  company: RowCompany;
  /** the company's page, on the review date shown */
  href: string;
  /** the visible word of the row's one control: "Open" (Python's labels.open) */
  openLabel: string;
  /** its accessible name: "Open Hart & Voss Logistics" (Python's open_name) */
  openName: string;
  /** "Moved from Proposal to Verbal win", when Python says the company is in Changed */
  news?: string;
  /** "On this step since November 23", "Your note of November 24" */
  note?: string[];
  /** Python named it as changed by the person's last action: the step carries the violet wash */
  changed?: boolean;
}

/** A company that needs something: name and state, its step, the quiet notes; who on the right; the one control,
    "Open", at the right edge. Its hit area covers the whole row (a stretched link): nothing else in a row is pressed. */
export function Row({ company, href, openLabel, openName, news, note, changed }: RowProps) {
  const open = useRef<HTMLAnchorElement>(null);
  const { pathname } = useLocation();
  const back = useCameBack(company.id, open);
  return (
    <li>
      <div className={back ? "row is-back" : "row"}>
        <div className="row-main">
          <p className="row-line">
            <b>{company.name}</b>
            {company.owner && <span className="owner"> {company.owner}</span>}
            {company.line}
          </p>
          <p className="row-step">{changed ? <span className="is-changed">{company.step}</span> : company.step}</p>
          <Notes news={news} notes={note} />
        </div>
        {(company.who || company.channel) && (
          <p className="row-who">
            {company.who && <b>{company.who}</b>}
            {company.channel}
          </p>
        )}
        <Link ref={open} className="btn btn-s row-open" to={href} state={{ from: company.id }} aria-label={openName} data-row-open="" onClick={() => remember(pathname, company.id)}>
          {openLabel}
        </Link>
      </div>
    </li>
  );
}

/** The list a page's rows stand in, ruled between them. */
export function Rows({ children, label }: { children: ReactNode; label?: string }) {
  return (
    <ul className="rows" aria-label={label}>
      {children}
    </ul>
  );
}

export interface LeadProps {
  company: RowCompany;
  /** the company's page; absent on the company's own page, where the lead is its next step */
  href?: string;
  /** the one solid button's words: "Open ABC Corp" (Python's open_label) */
  openLabel?: string;
  news?: string;
  note?: string[];
  changed?: boolean;
  /** what stands under the lead on the company's page (its three actions) */
  children?: ReactNode;
}

/** The next thing to do, set large: the first company under Act on Today, or the next step on a company's page.
    The step is the part's first sentence; the button, when there is one, is a link at the end, on its left edge. */
export function Lead({ company, href, openLabel, news, note, changed, children }: LeadProps) {
  const open = useRef<HTMLAnchorElement>(null);
  const { pathname } = useLocation();
  const back = useCameBack(company.id, open);
  return (
    <div className="lead">
      {company.name && (
        <p className="lead-line">
          <b>{company.name}</b>
          {company.owner && <span className="owner"> {company.owner}</span>}
          {company.line}
        </p>
      )}
      <p className="lead-step">{changed ? <span className="is-changed">{company.step}</span> : company.step}</p>
      <Notes news={news} notes={note} />
      {(company.who || company.channel) && (
        <p className="lead-who">
          {company.who && <b>{company.who}</b>}
          {company.who && company.channel && " · "}
          {company.channel}
        </p>
      )}
      {company.why && <p className="lead-why">{company.why}</p>}
      {href && openLabel && (
        <div className="btn-row">
          <Link ref={open} className={back ? "btn btn-primary btn-l is-back" : "btn btn-primary btn-l"} to={href} state={{ from: company.id }} data-row-open="" onClick={() => remember(pathname, company.id)}>
            {openLabel}
          </Link>
        </div>
      )}
      {children}
    </div>
  );
}
