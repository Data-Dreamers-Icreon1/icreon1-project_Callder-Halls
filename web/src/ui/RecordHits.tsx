import { Link } from "react-router";

import { Icon, IconOf, type MarkKind } from "./Icons";
import { MarkWord, Tag } from "./Mark";

/** GET /api/search?q=&review= (dashboard/views/search.py): the records of the person's own companies that hold the
    words asked for, grouped by company, newest first, at most fifty, with Python's sentences. Nothing is counted,
    ordered or worded here. */
export interface RecordHit {
  /** a record's number, or the id of a person's own note */
  id: number | string;
  company_id: string;
  company: string;
  date: string;
  /** look B: the day in a few words ("Nov 19, 2026") and the record's drawing by Python's name (`icon`) */
  date_short?: string;
  icon?: string;
  iso: string;
  kind: string;
  from: string;
  fact: string;
  who: string;
  /** a note's own words in Python's sentence, or "": a note written here, or the person's own note */
  words: string;
  deal: string;
  /** the line under the fact: the person, the deal and the file the record is from */
  under: string;
  tags: string[];
  /** where a press goes: the record in the company's page when it has an address there, or else the company */
  href: string;
  company_href: string;
  record_href: string | null;
  record_label: string;
  /** the link's name for a screen reader: the label, then which record it opens */
  record_name: string;
}

export interface RecordGroup {
  id: string;
  name: string;
  href: string;
  open: string;
  count: string;
  /** look B: what the company needs this week, Today's word with its key */
  need?: { kind: MarkKind; word: string };
  results: RecordHit[];
}

export interface SearchAnswer {
  review: string;
  review_words: string;
  query: string;
  title: string;
  page_title: string;
  field: string;
  button: string;
  scope: string;
  hint: string;
  looked: string;
  count: string;
  none: string;
  note: string;
  groups: RecordGroup[];
  /** the first few lines, for Find a company */
  top: RecordHit[];
  all: { label: string; href: string } | null;
}

/** The address of the search for these words on this review date. */
export function searchApi(words: string, review?: string | null): string {
  const query = new URLSearchParams({ q: words });
  if (review) query.set("review", review);
  return `/api/search?${query}`;
}

/** One record for a list box (Find a company): the company and the day, then the kind and the fact, then Python's
    line under it: the person, the deal with its fee and the kind of contract, and the file it is from. */
export function RecordOption({ hit }: { hit: RecordHit }) {
  return (
    <>
      <b>{hit.company}</b>
      <span className="quiet hit-day">{hit.date}</span>
      <span className="hit-say">
        <Tag>{hit.kind}</Tag> {hit.fact}{" "}
        {hit.tags.map((tag) => (
          <Tag key={tag} inferred>
            {tag}
          </Tag>
        ))}
      </span>
      {hit.words && <span className="hit-words">{hit.words}</span>}
      {hit.under && <span className="quiet hit-under">{hit.under}</span>}
    </>
  );
}

/** One company's records on the search page: its name opens the company; each line is a record with its day, its
    kind, the rules' sentence, the person, the deal, and the way to it in the company's page. */
export function RecordGroupList({ group }: { group: RecordGroup }) {
  return (
    <section className="hits" aria-label={group.name} data-kind={group.need?.kind}>
      <header className="hits-head">
        <h2>
          <Link to={group.href} aria-label={group.open}>
            {group.name}
          </Link>
        </h2>
        {group.need && <MarkWord kind={group.need.kind}>{group.need.word}</MarkWord>}
        <p className="quiet">{group.count}</p>
      </header>
      <ol className="hits-list">
        {group.results.map((hit) => (
          <li key={hit.id} className="hit">
            <IconOf name={hit.icon} className="hit-icon" />
            <time className="hit-day" dateTime={hit.iso} title={hit.date_short ? hit.date : undefined}>
              {hit.date_short ?? hit.date}
            </time>
            <span className="hit-kind">
              <Tag>{hit.kind}</Tag>
            </span>
            <div className="hit-body">
              <p className="hit-fact">
                {hit.fact}{" "}
                {hit.tags.map((tag) => (
                  <Tag key={tag} inferred>
                    {tag}
                  </Tag>
                ))}
              </p>
              {hit.words && <p className="hit-words">{hit.words}</p>}
              <p className="quiet">{hit.under}</p>
            </div>
            {hit.record_href && (
              <Link className="hit-open" to={hit.record_href} aria-label={hit.record_name}>
                <span className="hit-open-word">{hit.record_label}</span>
                <Icon name="chev-right" />
              </Link>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}
