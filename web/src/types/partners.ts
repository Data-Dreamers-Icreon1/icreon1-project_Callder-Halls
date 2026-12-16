// The shapes the Python service sends (server/app.py, dashboard/views/). Every word, number, group and order in
// them was decided in Python; the pages only draw them. One file a page (Package F split web/src/types.ts on
// November 27, 2026); each page package owns its own file.

// ---------------------------------------------------------------- For the partners (dashboard/views/partners_page.py)

/** the two stages of a line's own sentence, with their keys; `from` is "" for a company new in the period */
export interface PartnerMove {
  from: string;
  to: string;
  from_key: string;
  to_key: string;
}

export interface PartnerLine {
  id: string;
  name: string;
  text: string;
  move?: PartnerMove;
  /** a box's line: the company's next step */
  step?: string;
}

export interface PartnerLines {
  shown: PartnerLine[];
  more: PartnerLine[];
  more_label: string;
}

export interface PartnerFigure {
  key: string;
  n: number;
  short: string;
  of?: number;
}

/** a type, not an interface: the shared Statement takes it as a row */
export type PartnerStage = {
  stage: string;
  label: string;
  n: number;
  change: string;
  /** how long the stage's bar is drawn, of the largest count (0 to 100) */
  share: number;
  stage_key: string;
  change_kind: "up" | "down" | "same";
};

export interface StageBox {
  stage: string;
  /** the accessible name of the stage's button: "Proposal · 3" */
  button: string;
  title: string;
  items: PartnerLine[];
  short: string;
  n: number;
  stage_key: string;
}

export interface PartnersPage {
  title: string;
  review: string;
  dates: { review: string; short: string; words: string }[];
  period: string;
  periods: { key: string; label: string }[];
  period_label: string;
  date_label: string;
  labels: { before: string; after: string };
  cover: string[];
  cover_note?: string;
  cover_links?: { label: string; href: string }[];
  empty?: string;
  head: {
    label: string;
    headline: string;
    more: string;
    aside: string;
    squares: { signed: number; yes: number; other: number; legend: string[] };
    figures: PartnerFigure[];
  };
  review_short: string;
  moved: string;
  period_note: string;
  stages_title: string;
  stages_head: string[];
  change_help: string;
  stages: PartnerStage[];
  stage_press: string;
  stage_boxes: StageBox[];
  signed: { title: string; empty: string } & PartnerLines;
  changed_title: string;
  changed: ({ title: string; empty: string } & PartnerLines)[];
  programs: {
    title: string;
    head: string[];
    rows: { id: string; name: string; budget: string; touched: number | null; moved: number | null; verdict: string; verdict_kind: string }[];
    note: string;
    press: string;
  } | null;
  spend: {
    title: string;
    tag: string;
    line: string;
    head: string[];
    rows: { id: string; name: string; label: string; programs: number; share: string; stage_key: string }[];
    notes: string[];
  } | null;
  unknown_title: string;
  unknown: string[];
  download: string;
  download_help: string;
  foot: string;
  none_of_yours: string;
  newer?: string;
}

export interface ProgramBox {
  title: string;
  said: string;
  items: PartnerLine[];
}
