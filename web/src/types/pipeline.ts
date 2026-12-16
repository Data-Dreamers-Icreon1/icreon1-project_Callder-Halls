// The shapes the Python service sends (server/app.py, dashboard/views/). Every word, number, group and order in
// them was decided in Python; the pages only draw them. One file a page (Package F split web/src/types.ts on
// November 27, 2026); each page package owns its own file.

import type { MarkKind } from "../ui";

// ---------------------------------------------------------------- Pipeline (dashboard/views/pipeline.py)

/** a column's key (`column_keys`): look B draws each column by it, never by the words of its heading */
export type PipelineColumn = "company" | "stage" | "need" | "points" | "trend" | "confidence" | "tone" | "quiet" | "fee" | "step" | "owner" | "files" | "attention" | "";

export interface PipelineRow {
  id: string;
  /** Today's need: act, push, find, last_call, rest */
  kind: MarkKind;
  /** the rules' quiet clock has reached its threshold (an open pursuit only) */
  quiet: boolean;
  cells: Record<string, string>;
  stage_colour: string;
  /** the drawing beside a cell's word, by the column's name */
  icons?: Record<string, string>;
  /** how long the bar under the attention points is drawn (0 to 100) */
  share: number;
  trend_look: string;
  attention_look: string;
  need: { kind: MarkKind; word: string };
  stage_key: string;
  trend_glyph: string;
  trend_kind: string;
  /** how many of the three bars the confidence fills (0: insufficient evidence); null with no confidence */
  level: number | null;
  points: number;
  /** days since the last real step; null where the cell says "closed" or "No step yet" */
  quiet_days: number | null;
  quiet_label: string;
  /** the days quiet with their unit ("3d"), Python's words */
  quiet_short?: string;
  pulse?: [number, number, boolean][];
  pulse_name?: string;
  step_short?: string;
  /** the stage it moved from and to since the review date before: in full, short (as the strip names them), and said */
  move?: { from: string; to: string; from_short?: string; to_short?: string; said?: string } | null;
  /** "Open ABC Corp": the accessible name of the line's Open */
  open_name?: string;
}

export interface PipelineView {
  key: string;
  label: string;
  on: boolean;
  n: number;
  short: string;
}

export interface PipelineStage {
  stage: string;
  label: string;
  n: number;
  inside: string;
  colour: string;
  light: boolean;
  ink: string;
  short: string;
  stage_key: string;
  /** pressed in the strip: the table shows this stage's companies */
  on?: boolean;
  /** the button's name: "Show the 3 companies at Proposal" */
  press?: string;
}

export interface PipelinePage {
  empty?: string;
  cover: string[];
  cover_note?: string;
  cover_links?: { label: string; href: string }[];
  review: string;
  date_label: string;
  dates: { review: string; short: string; words: string }[];
  title: string;
  stages: PipelineStage[];
  /** the stage pressed, in words over the table, and the way back to every stage */
  stage_filter?: { words: string; clear: string; key: string } | null;
  search: { label: string; placeholder: string; value: string };
  act_now: { label: string; on: boolean };
  files: { label: string; on: boolean } | null;
  owner: { label: string; options: string[]; chosen: string } | null;
  columns: string[];
  column_keys: PipelineColumn[];
  help: Record<string, string>;
  rows: PipelineRow[];
  shown: string;
  none: string;
  views: PipelineView[];
  figure: { key: string; n: number; short: string };
  review_short: string;
  pulse_labels: { quiet: string; quiet_info: string; from: string; to: string; days: number };
  labels: { before: string; after: string; open: string };
  newer?: string;
}
