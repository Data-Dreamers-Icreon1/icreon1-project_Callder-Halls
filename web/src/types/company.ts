// The shapes the Python service sends (server/app.py, dashboard/views/). Every word, number, group and order in
// them was decided in Python; the pages only draw them. One file a page (Package F split web/src/types.ts on
// November 27, 2026); each page package owns its own file.

// ---------------------------------------------------------------- A company (dashboard/views/account.py)

import type { VoiceWords } from "../ui/VoiceNote";

export interface Label {
  text: string;
  dot?: string;
  look?: string;
  glyph?: string;
  title?: string;
  /** what the company needs, as Today's kind (the shape of its mark) */
  kind?: string;
  /** the drawing that stands for the label (dashboard/views/icons.py), and the label's own word beside it */
  icon?: string;
  short?: string;
  /** which label it is: "stage", "trend", "confidence", "need" (the top's four), then "tone", "off_list", "files", "fee",
      "owner" (folded under Background and proof) */
  part?: string;
  /** keys to draw by (dashboard/views/deck.py), never a word read */
  stage_key?: string;
  trend_kind?: string;
  level?: number;
}

export interface WriteBackPart {
  form: {
    /** "Write back what happened": the form's own heading */
    title?: string;
    /** "This note goes on the company's record. The rules read it, and it can change the next step." */
    about?: string;
    label: string;
    placeholder: string;
    max_chars: number;
    day_label: string;
    day: string;
    first_day: string;
    last_day: string;
    outcome_label: string;
    outcomes: string[];
    outcome_help: string;
    note: string;
    button: string;
    /** "Saving your note and building the list again…" */
    busy?: string;
    again: string;
  } | null;
  /** "Speak the note" beside the note box: its words (dashboard/views/voice.py), or null when it is switched off */
  voice?: VoiceWords | null;
  /** the notes file cannot be read as the page writes it: one sentence (rule 22); "" when it can */
  problem?: string;
  elsewhere: string;
  last: string;
  /** "Open it on November 30, 2026": the link beside `elsewhere` */
  open_on?: string;
  notes_title: string;
  notes: { id: string; head: string; body: string; read_as: string; mine: boolean }[];
  delete: string;
  /** "Taking the note back…" */
  delete_busy?: string;
}

export interface Written {
  head: string;
  count: string;
  items: { what: string; text: string; same: string; changed: boolean }[];
  same_title: string;
  extra: { title: string; text: string }[];
}

export interface AccountPage {
  id: string;
  name: string;
  review: string;
  review_words: string;
  /** "Nov 30, 2026": the review date in the date's small box */
  review_short?: string;
  dates: { review: string; short: string; words: string }[];
  chips: Label[];
  cover: string[];
  cover_note?: string;
  cover_links?: { label: string; href: string }[];
  notes: string[];
  newer: { title: string; text: string } | null;
  next: {
    label: string;
    step: string;
    who: string;
    channel: string;
    channel_icon?: string;
    why: string;
    /** look B: the one reason line ("Verbal yes · Nov 27, 2026 · no warning since"), the person's role and initials */
    reason_short?: string;
    step_short?: string;
    role?: string;
    /** the role as drawn beside the name: "" when the name already says it */
    role_shown?: string;
    initials?: string;
  };
  actions: { key: "call" | "ask" | "write" | "notes" | "forecast" | "trained"; label: string; short?: string; icon?: string }[];
  questions: {
    title: string;
    shown: string[];
    more: string[];
    more_label: string;
    also_title?: string;
    also?: string[];
    /** "To confirm"; how many sentences stand under also, and its chip's words ("1 note") */
    short?: string;
    notes?: number;
    notes_label?: string;
  } | null;
  call: {
    note: string;
    download: string;
    note_label?: string;
    /** look B: the drawer's title and its two buttons in a word each; where the sheet is read as data; the sheet that
        prints, and its file */
    short?: string;
    download_short?: string;
    print_short?: string;
    sheet?: string;
    href?: string;
    download_href?: string;
  };
  write: WriteBackPart | null;
  info_moved: string;
  /** look B: what the company needs, the stage as chevrons, the heartbeat line with its two figures */
  need?: { kind: string; word: string };
  stage_key?: string;
  stage_strip?: { stage: string; short: string; full: string; state: "done" | "now" | "next" }[];
  quiet?: number | null;
  quiet_label?: string;
  pulse?: [number, number, boolean][] | null;
  pulse_name?: string;
  pulse_labels?: { quiet: string; quiet_info: string; from: string; to: string; days: number };
  figures?: { key: string; n: number | null; short: string; info?: string }[];
  labels?: { back: string; date: string; before?: string; after?: string; close: string; questions: string; next: string; proof: string };
  proof_label?: string;
  proof_count?: number;
}

// ---------------------------------------------------------------- The call sheet as data (dashboard/views/sheet.py)

export interface SheetData {
  title: string;
  short: string;
  company: string;
  need: { kind: string; word: string };
  firm: string;
  /** "Prepared for Daniel Reyes", "As of November 30, 2026" */
  prepared: string;
  cover: string[];
  as_of: string;
  as_of_short: string;
  print: { label: string; short: string };
  download: { label: string; short: string; href: string };
  href: string;
  step: { label: string; step: string; who: string; channel: string; channel_icon?: string; why: string; step_short?: string; reason_short?: string; role?: string; initials?: string };
  own: { title: string; line: string; notes: { id: string; text: string; date: string; tag: string }[] } | null;
  records: {
    title: string;
    short: string;
    items: { when: string; when_short: string; what: string; quote: string; basis: string; basis_short: string; line: string; icon?: string }[];
    more: string;
    empty: string;
  };
  questions: { title: string; short: string; items: string[]; empty: string; also_title: string; also: string[]; notes: number; notes_label: string };
  people: { title: string; short: string; items: { name: string; role: string; tags: string[]; initials?: string }[]; more: string; empty: string };
  messages: {
    title: string;
    short: string;
    items: { when: string; when_short: string; by: string; who: string; tone: string; tone_kind: string; body: string; line: string }[];
    empty: string;
    summary: string;
    caveat: string;
  };
  foot: string;
  /** "It was put together by written rules, not by AI, and it decides nothing." (the demo's line) */
  rules: string;
  rules_short: string;
}

export interface AccountChoice {
  companies: { id: string; name: string }[];
  first: string | null;
}

// ---------------------------------------------------------------- Ask AI (dashboard/views/ask_ai.py)

export interface AskBox {
  intro: string;
  ready: boolean;
  agree: string;
  agree_help: string;
  saved_only: string;
  placeholder: string;
  label: string;
  button: string;
  max_chars: number;
  offered: string[];
  next_label: string;
  cost: string;
}

export interface Cited {
  n: number;
  date: string;
  line: string;
  summary: string;
  fields: [string, string][];
}

export interface AskAnswer {
  status: "answered" | "cannot" | "failed" | "unavailable";
  question: string;
  head: string;
  next: string[];
  why?: string;
  hint?: string;
  send?: string;
  cannot?: string;
  sentences?: { text: string; cites: number[] }[];
  cited?: Cited[];
  tag?: string;
  sources_title?: string;
  made?: string;
  traced?: string;
  open_hint?: string;
}
