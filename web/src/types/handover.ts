// The shapes the Python service sends (server/app.py, dashboard/views/). Every word, number, group and order in
// them was decided in Python; the pages only draw them. One file a page.
//
// The handover page, /handover/:leader (GET /api/handover/{leader}?review=, dashboard/views/handover_page.py), and
// "How <leader> works" (dashboard/way.py: way.page on the handover page, way.company on a company's proof tab).

/** One statement with its label: Known, Inferred or Unknown (rule 2). The word shown is `labels[kind]`. */
export interface WayLine {
  kind: "Known" | "Inferred" | "Unknown";
  text: string;
}

export type WayLabels = Record<string, string>;

/** A number with its short word under it (look B's figure), Python's `{key, n, short}`. */
export interface WayFigure {
  key: string;
  n: number;
  short: string;
  info?: string;
}

/** One part of the way of working: sentences, a table of the leader beside the practice, or signed beside lost. */
export interface WaySection {
  key: string;
  title: string;
  kind: string;
  lines?: WayLine[];
  /** look B: the book's counts as figures (companies, opportunities, open, signed, lost) */
  figures?: WayFigure[];
  /** the table's headings: the row's name, then the leader, then the practice (when this person sees it) */
  head?: string[];
  /** `few`: the keys of the cells that rest on too few sales to give a figure ("Too few to say"), Python's */
  rows?: { text: string; own: string; practice: string; few?: string[] }[];
  /** signed beside lost, once for the leader and once for the practice */
  groups?: { whose: string; empty: string; rows: { text: string; signed: string; lost: string; few?: string[] }[] }[];
  notes?: string[];
  chance?: WayLine | null;
}

/** One open opportunity against the leader's own way. */
export interface WayOpen {
  id: string;
  opportunity: string;
  name: string;
  lines: WayLine[];
}

export interface WayMoved {
  title: string;
  text: string;
  items: { text: string; effect: string }[];
  records_title: string;
  records: { date: string; summary: string }[];
  no_record?: string;
}

/** One finished sale: what the forecast said on earlier dates, learning only from what was on the record then. */
export interface WayEnded {
  id: string;
  opportunity: string;
  name: string;
  outcome: string;
  ended: WayLine;
  looks: { days: number; head: string; kind: WayLine["kind"]; text: string; moved: { text: string; effect: string }[]; moved_note: string; state: string }[];
  path_title?: string;
  path_head?: string[];
  path?: { date: string; said: string; band: string }[];
  moved: WayMoved | null;
  history: string;
  verdict: string;
  says: WayLine;
  firm?: WayLine[];
}

/** way.page(): everything "How <leader> works" says. */
export interface WayPage {
  name: string;
  title: string;
  leader: string;
  review: string;
  basis: WayLine;
  labels: WayLabels;
  way: { title: string; sections: WaySection[]; chance_note: string };
  open: { title: string; lede: string; note: string; count: string; companies: WayOpen[]; empty: string };
  ended: { title: string; lede: string; low: string; tally_title: string; tally: WayLine[]; sales: WayEnded[]; empty: string };
  unknown: { title: string; lines: WayLine[] };
  how: { title: string; lines: string[] };
  not: string;
}

/** way.company(): the proof tab "Way of working" on one company's page. */
export interface WayCompany {
  name: string;
  title: string;
  labels: WayLabels;
  empty: string;
  open_title: string;
  open: WayOpen[];
  ended_title: string;
  ended_lede: string;
  ended: WayEnded[];
  not: string;
}

export type HandoverKind = "act" | "push" | "find" | "last_call" | "rest";

export interface HandoverSummaryLine {
  kind: HandoverKind;
  word: string;
  count: string;
  names: string[];
  /** each name with the way down to its own part of this page ("#handover-co-1") */
  companies: { name: string; href: string }[];
  /** the count as a number (look B's figure beside the need's word) */
  n?: number;
}

/** Look B's marks of one company on the page, by its id (handover_page.marks), as Today and its own page say them. */
export interface HandoverMarks {
  need: { kind: HandoverKind; word: string };
  stage: string;
  stage_key: string;
  stage_strip: { stage: string; short: string; full: string; state: "done" | "now" | "next" }[];
  step_short: string;
  reason_short: string;
  role: string;
  initials: string;
  quiet: number | null;
  quiet_label: string;
  pulse: [number, number, boolean][] | null;
  pulse_name: string;
}

/** One open company as the sheet holds it (dashboard/handover.py, company). */
export interface HandoverCompany {
  id: string;
  name: string;
  labels: string[];
  tone_shown: boolean;
  newer: string;
  step: string;
  who: string;
  channel: string;
  why: string;
  questions: string[];
  more_questions: number;
  more_questions_words: string;
  people: { name: string; role: string; tags: string }[];
  more_people: number;
  more_people_words: string;
  as_of: string;
  messages: { when: string; tone: string; probable: string; body: string }[];
  no_message: string;
  note: { head: string; body: string } | null;
  no_note: string;
}

export interface HandoverGroup {
  kind: HandoverKind;
  heading: string;
  word: string;
  colour: string;
  count: string;
  line: string;
  companies: HandoverCompany[];
}

export interface HandoverPage {
  title: string;
  leader: string;
  leader_id: string;
  review: string;
  dates: { review: string; short: string; words: string }[];
  as_of: string;
  as_of_label: string;
  firm: string;
  leader_label: string;
  for: string;
  note: string;
  back: { label: string; href: string };
  /** the cover bar's words, for a colleague who covers this leader on this date (empty for everyone else) */
  cover: string[];
  cover_note: string;
  cover_links: { label: string; href: string }[];
  download: { label: string; href: string };
  print: string;
  state: string;
  on_record: string;
  left_out: string;
  summary: HandoverSummaryLine[];
  /** way.page()'s answer, drawn in its own order; null when Python sends none */
  way: WayPage | null;
  groups: HandoverGroup[];
  labels: {
    step: string;
    who: string;
    why: string;
    no_why: string;
    questions: string;
    no_questions: string;
    people: string;
    no_people: string;
    messages: string;
    tone_caveat: string;
    note: string;
    open: string;
    /** the fold under a company's card that holds its questions, people and last messages */
    more?: string;
  };
  /** look B: each company's marks by its id */
  marks?: Record<string, HandoverMarks>;
  /** look B: the heartbeat line's words ("Quiet", what it shows, "26 weeks", "now") and how many days it spans */
  pulse_labels?: { quiet: string; quiet_info: string; from: string; to: string; days: number };
  /** look B: the review date in a few words ("Nov 30, 2026") */
  review_short?: string;
  /** look B: the open companies and those left off the sheet, as figures (their sentences are the info) */
  figures?: WayFigure[];
  /** look B: the review date's stepper (its name, and its two arrows' names) */
  date_labels?: { date: string; before: string; after: string };
  /** the id of each open company's part on the page, by the company's id; the names at the top lead to them */
  anchors: Record<string, string>;
  /** the way to each company named on the page: its own page on this date, and the link's full name */
  links: Record<string, { href: string; name: string }>;
  count: string;
  foot: string;
}
