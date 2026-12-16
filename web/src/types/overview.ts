// The shapes the Python service sends for Overview (GET /api/overview, dashboard/views/overview.py). Every word,
// number, group and order in them was decided in Python; the page only draws them (web/src/pages/overview/).
// Look B (November 30, 2026): the keys and short words b-python added are here too (`figure`, `short`, `kind`,
// `stage_key`, `change_kind`, `head_keys`, `verdict_kind`, `href`). The earlier fields stay: the Streamlit backup and
// the tests read them.

export interface OverviewFigure {
  key: string;
  n: number;
  short: string;
}

export interface OverviewTile {
  key: string;
  /** the tile's own label ("Signed companies"): the ⓘ's name */
  label: string;
  value: string;
  /** what the number is, Python's sentence: behind the ⓘ */
  help: string;
  /** the number alone ("240" of "240 days") */
  figure: string;
  /** its short label under it ("days, median pursuit") */
  short: string;
  /** a need's key where the number counts one (Act now is "act"), else "" */
  kind: string;
}

export interface StagePart {
  stage: string;
  label: string;
  n: number;
  colour: string;
  light: boolean;
  ink: string;
  inside: string;
  said: string;
  stage_key: string;
  short: string;
}

export interface StageBar {
  review: string;
  label: string;
  total: number;
  total_words: string;
  review_short: string;
  width: number;
  parts: StagePart[];
  said: string;
}

export interface StageTableRow {
  stage: string;
  /** the rules' own label of the stage ("Identified — target") */
  label: string;
  colour: string;
  counts: number[];
  /** each count as a bar, of the largest count in the table (0 to 100) */
  heights: number[];
  stage_key: string;
  short: string;
}

export type ThenNowRow = {
  stage: string;
  label: string;
  colour: string;
  then: number;
  now: number;
  change: string;
  then_width: number;
  now_width: number;
  stage_key: string;
  short: string;
  /** which way the count went: "up", "down" or "same" (the sign of `change`) */
  change_kind: "up" | "down" | "same";
};

export interface ThenNowTable {
  earlier: string;
  head: string[];
  rows: ThenNowRow[];
}

export interface AttentionRow {
  /** the rules' own label (Act now, Push, Find out, Nurture, Reduce spend, Won), kept as the rules count it */
  label: string;
  n: number;
  width: number;
  line: string;
  /** the key of Today's heading the label stands under (act, push, find), else "rest": a colour, never a mark */
  kind: string;
}

export type LeaderRow = {
  owner: string;
  cells: (string | number)[];
  /** the leader's handover page (management only); null for "No owner named" */
  href: string | null;
};

export type OverviewProgram = {
  id: string;
  name: string;
  budget: string;
  verdict: string;
  verdict_kind: string;
};

export interface OverviewPage {
  title: string;
  review: string;
  dates: { review: string; words: string; label: string }[];
  date_label: string;
  heading: string;
  goal: string;
  moved: string;
  empty?: string;
  companies: number;
  figure: OverviewFigure;
  review_short: string;
  tiles: OverviewTile[];
  stages: {
    title: string;
    bars: StageBar[];
    table: { head: string[]; rows: StageTableRow[]; total: { label: string; counts: number[] } };
  };
  then_now: { title: string; choose: string; chosen: string; options: { review: string; label: string }[]; tables: ThenNowTable[]; none: string };
  attention: { title: string; rows: AttentionRow[] };
  leaders: { title: string; head: string[]; head_keys: string[]; rows: LeaderRow[]; note: string; pipeline: boolean };
  programs: { title: string; head: string[]; rows: OverviewProgram[]; note: string };
  words: { title: string; lines: string[] };
}
