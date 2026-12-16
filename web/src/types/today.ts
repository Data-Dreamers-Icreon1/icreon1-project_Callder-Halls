// The shapes the Python service sends (server/app.py, dashboard/views/). Every word, number, group and order in
// them was decided in Python; the pages only draw them. One file a page (Package F split web/src/types.ts on
// November 27, 2026); each page package owns its own file.

// ---------------------------------------------------------------- Today (dashboard/views/monday.py)

export type Kind = "act" | "push" | "find" | "last_call" | "rest";

export interface Chip {
  text: string;
  dot?: string;
  colour?: string;
  /** the drawing that stands for the label (dashboard/views/icons.py), and the label's own word beside it */
  icon?: string;
  short?: string;
  /** which label it is (look B): "stage", "trend", "confidence", "need", "owner" */
  part?: string;
  /** the need's key, on the need's chip */
  kind?: Kind;
}

export interface Company {
  id: string;
  name: string;
  kind: Kind;
  line: string;
  stage: string;
  chips: Chip[];
  step: string;
  who: string;
  channel: string;
  /** the drawing that stands for the channel; the word is its name and tooltip */
  channel_icon?: string;
  why: string;
  /** Look B (b-python): the words of the line's one link, the step in a few words, the reason in a few words */
  open_label?: string;
  open_name?: string;
  step_short?: string;
  reason_short?: string;
  role?: string;
  initials?: string;
  /** the stage moved since the review date before */
  move?: { from: string; to: string } | null;
  /** days since the last record that restarts the quiet clock, its words, and the heartbeat line (26 weeks) */
  quiet?: number | null;
  quiet_label?: string;
  /** the days quiet with their unit ("3d"), Python's words */
  quiet_short?: string;
  pulse?: [number, number, boolean?][] | null;
  pulse_name?: string;
  stage_key?: string;
}

/** Read the new notes with AI (dashboard/views/read_ai.py): how many added notes the rules could not read, and
    the button with the cost when a key is on this computer. */
export interface ReadAi {
  label: string;
  model: string;
  ready: boolean;
  count: number;
  line: string;
  why: string;
  button: string;
  cost: string;
  confirm: string;
  yes: string;
  no: string;
  hint: string;
  more: string;
}

export interface Tile {
  label: string;
  value: number | string;
  line: string;
  /** Need you this week: one chip for each heading that has companies, its count and word, in its colour */
  parts?: { text: string; colour: string }[];
  /** Open pursuits: one dot for each stage they are at, and how many of them need the person this week */
  stages?: { text: string; n: number; dot: string }[];
  both?: string;
}

export interface Section {
  kind: Kind;
  number: number;
  heading: string;
  count: number;
  line: string;
  ids: string[];
}

export interface Changed {
  kind?: "changed";
  number: number;
  heading: string;
  count: number;
  line: string;
  items: { id: string; name: string; text: string }[];
  cooling: string;
  empty: string;
}

export interface Hold {
  /** look B: the need's key, its one word and how many */
  kind?: Kind;
  heading?: string;
  n?: number;
  summary: string;
  /** the summary without the heading's word, drawn beside the heading ("21 companies need nothing this week") */
  short?: string;
  groups: { step: string; companies: { id: string; name: string }[] }[];
}

interface WeekBase {
  review: string;
  short: string;
  review_words: string;
  older: boolean;
}

export interface DayRecord {
  id: string;
  company: string;
  said: string;
  source: string;
  fields: [string, string][];
  /** the drawing for the record's kind, and the kind in a few words (its tooltip) */
  icon?: string;
  short?: string;
  date_short?: string;
  kind?: string;
  role?: string;
  person?: string;
}

export interface Day {
  day: string;
  head: string;
  count: string;
  open: boolean;
  records: DayRecord[];
  more: string;
  /** look B: how many records, the figure's short label ("new records"), and the drawer's line ("Nov 30 · 3 companies") */
  n?: number;
  short?: string;
  day_short?: string;
  sub?: string;
}

export interface Days {
  title: string;
  /** look B: the drawer's title ("New records") */
  title_short?: string;
  note: string;
  empty: string;
  days: Day[];
  earlier: string;
}

/** A number as look B draws it: the figure and the short label under it (`info`: the tile's own words, behind an ⓘ). */
export interface Figure {
  key: string;
  n: number | null;
  of?: number;
  short: string;
  info?: string;
}

export interface WeekShown extends WeekBase {
  sentence: string;
  /** "Covering for Daniel Reyes until December 14, 2026", while the person covers for a leader on this date. */
  cover: string[];
  cover_note?: string;
  cover_links?: { label: string; href: string }[];
  /** the handover line for this review date (the page's own `handover` has no date in its addresses) */
  handover?: HandoverLine | null;
  strip: { label: string; groups: { kind: Kind; word: string; ids: string[]; n?: number; heading?: string }[]; moved?: string[] };
  tiles: Tile[];
  /** look B: the review date in a few words ("Nov 30, 2026") and the deck's figures (need, changed, records, signed) */
  review_short?: string;
  numbers?: Figure[];
  sections: Section[];
  calm: string;
  changed: Changed | null;
  hold: Hold | null;
  companies: Company[];
  days: Days;
  where: string;
  proof: { title: string; lines: string[] } | null;
}

export interface WeekEmpty extends WeekBase {
  empty: string;
  review_short?: string;
}

export type Week = WeekShown | WeekEmpty;

export interface Today {
  package: { label: string; name: string; words: string; button: string; busy?: string; short?: string } | null;
  all_added: string;
  /** Add new data: the words of the box (dashboard/views/add_data.py) */
  add: { title: string; choose: string; formats: string; types: string[]; busy: { reading: string; asking: string; adding: string } } | null;
  start_again: { label: string; text: string; button: string; confirm: string; yes: string; no: string } | null;
  moved: string;
}

/** What the model proposes for one table the rules do not know: which heading is which column. */
export interface Proposal {
  head: string;
  from: string;
  pairs: { heading: string; label: string }[];
  unused: string;
  result: string;
  lines: string[];
  use: string;
  /** sent back as it came when the person says yes; null when there is nothing to use */
  given: { kind: string; columns: [string, string][]; seal: string } | null;
}

export interface ScreenTable {
  name: string;
  state: "read" | "part" | "not_read";
  word: string;
  head: string;
  lines: string[];
  /** How many of the lines, from the top, say what to read first (Python decides which). */
  first?: number;
  ai: Proposal | null;
}

/** What the tool can read in the chosen files, before anything is added. */
export interface Screen {
  title: string;
  /** One sentence above the files: what to read first. Empty when no line needs it. */
  check?: string;
  tables: ScreenTable[];
  ask: { button: string; note: string; cost: string } | null;
  no_ai: string;
  problem: string;
  add: { button: string; cancel: string; ready: boolean; why: string };
}

export interface Said {
  label: string;
  after: string;
  hint: string;
  lines_title: string;
  lines: string[];
  /** what the press changed on Today (dashboard/views/today.py, marks): the companies are drawn in the violet of a change */
  marks?: { companies?: string[] };
}

export interface WentBack {
  title: string;
  text: string;
  items: { name: string; text: string }[];
  more: string;
  left: string;
}

/** The record of what was done (dashboard/views/record.py): one folded line at the foot of Today. */
export interface RecordBox {
  label: string;
  /** look B: the foot's short word ("Record") */
  short?: string;
  note: string;
  count: string;
  kept: string;
  csv: { label: string; href: string };
  xlsx: { label: string; href: string };
  problem: string;
}

export interface MondayPage {
  today: Today | null;
  read_ai: ReadAi | null;
  record: RecordBox | null;
  greeting: string;
  headings: Record<Kind | "changed", string>;
  colours: Record<Kind | "changed", string>;
  labels: {
    next: string;
    path: string;
    before: string;
    after: string;
    close: string;
    earlier: string;
    /** look B (b-python): the line's word to open a company, the review date's name, the changed dot's words, the
        days-quiet column's name and its ⓘ, the two ends of the heartbeat line */
    open?: string;
    date?: string;
    moved?: string;
    quiet?: string;
    quiet_info?: string;
    pulse_from?: string;
    pulse_to?: string;
  };
  pulse_days?: number;
  weeks: Week[];
  /** The handover sheet at the foot of the page (dashboard/handover.py); null for anyone but an account leader. */
  handover: HandoverLine | null;
}

export const shown = (week: Week): week is WeekShown => !("empty" in week);

/** Today's foot: the way to the person's handover page (href) and its sheet to download (dashboard/views/monday.py, handover). */
export interface HandoverLine {
  label: string;
  note: string;
  href: string;
  download: string;
  download_href: string;
}
