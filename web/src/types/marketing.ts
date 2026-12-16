// The shapes the Python service sends for Marketing (GET /api/marketing and /api/marketing/programs/<id>,
// dashboard/views/marketing.py). Every word, number, group and order in them was decided in Python; the page only
// draws them (web/src/pages/marketing/). Look B (November 30, 2026): the keys b-python added are here too
// (`kind_key`, `verdict_kind`, `review_short`, `stage_key`).

export interface MarketingTile {
  key: string;
  label: string;
  /** the number the tile leads with ("" when the tile is a sentence only) */
  big: string;
  value: string;
  /** Known, Inferred or Unknown, Python's word (rule 2) */
  kind: string;
  /** what the number is not: two lines shown, the whole of it a press away (N11) */
  detail: string;
  /** the key of `kind`: "known", "inferred", "unknown" */
  kind_key: string;
}

export interface MarketingWindow {
  days: number;
  title: string;
  tiles: MarketingTile[];
  empty: string;
}

export type ProgramRow = {
  id: string;
  name: string;
  budget: string;
  verdict: string;
  /** the verdict's key: "increase", "continue", "reduce", "stop", "insufficient" */
  verdict_kind: string;
  d30: number | null;
  d330: number | null;
  cost: string;
  signed: string;
};

export type ProgramEvidence = {
  id: string;
  name: string;
  budget: string;
  level: string;
  verdict: string;
  verdict_kind: string;
  text: string;
};

export interface MarketingPage {
  title: string;
  review: string;
  review_short?: string;
  dates: { review: string; words: string }[];
  date_label: string;
  moved: string;
  /** the sentence that the figures are associations: always on the page (rule 4) */
  association: string;
  /** whose companies the page counts (the whole practice), in Python's words */
  scope?: string;
  measures: { tiles: MarketingTile[]; note: string; windows_title: string; windows: MarketingWindow[]; windows_note: string } | null;
  no_measures: string;
  programs: {
    title: string;
    head: { name: string; help: string }[];
    rows: ProgramRow[];
    evidence_title: string;
    evidence: ProgramEvidence[];
    credit: string;
    touched_title: string;
    touched_press: string;
    choices: { id: string; name: string }[];
  } | null;
  no_programs: string;
}

export interface TouchedPeriod {
  key: string;
  label: string;
  rows: { name: string; stage: string; stage_key?: string; first: string; last: string; touches: number }[];
  empty: string;
  said: string;
}

export interface TouchedBox {
  title: string;
  head: string[];
  periods_label: string;
  period: string;
  periods: TouchedPeriod[];
}
