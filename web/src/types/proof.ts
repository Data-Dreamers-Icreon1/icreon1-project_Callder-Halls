// The shapes the Python service sends (server/app.py, dashboard/views/). Every word, number, group and order in
// them was decided in Python; the pages only draw them. One file a page (Package F split web/src/types.ts on
// November 27, 2026); each page package owns its own file.

// ---------------------------------------------------------------- Background and proof (dashboard/views/proof.py)

export interface ToneLine {
  when: string;
  tone: string;
  probable: string;
  parts: [string, string][];
}

export interface Fact {
  text: string;
  times: string;
}

/** One record that names a deal, in the Deals tab: it opens to its row as it is in the file. */
export interface DealRecord {
  date: string;
  kind: string;
  /** the drawing for the kind of record; the kind's word is its name and tooltip */
  icon?: string;
  said: string;
  tags: string[];
  source: string;
  fields: [string, string][];
}

export interface ProofData {
  title: string;
  fresh: string[];
  tabs: string[];
  /** the drawing beside each tab's name, in the tabs' order */
  tab_icons?: string[];
  /** each tab's key, in the same order (dashboard/views/proof.py, KEYS) */
  keys?: string[];
  /** the twelfth tab, "Way of working" (dashboard/way.py, way.company); absent when the person may not read it */
  way?: import("./handover").WayCompany;
  time_line: { title: string; empty: string; stages?: { date: string; stage: string }[]; events?: { date: string; summary: string; note: string; icon?: string }[] };
  people: { empty?: string; deciders_title?: string; deciders?: { name: string; role: string; tags: string }[]; deciders_empty?: string; others_title?: string; others?: { name: string; role: string; tags: string }[] };
  tone: { empty?: string; title?: string; summary?: string; lines?: ToneLine[]; caveat?: string; all_title?: string; all?: ToneLine[] };
  priority: {
    title: string;
    score: string;
    band: string;
    components: { points: string; text: string; minus: boolean; share: number }[];
    profile_title: string;
    activity_title: string;
    activity: string[];
    details_title: string;
    icp_text: string;
    profile: string[];
    keep: string;
  };
  how: {
    draft: { title: string; label: string; summary: string; reasons: string[] } | null;
    rejected: string;
    title: string;
    lede: string;
    parts: { title: string; rule: string; records: { when: string; label: string; quote: string; basis: string; tags: string[] }[]; empty: string; more: string; alone: string; sources_title: string; sources: string[] }[];
    none: string;
  };
  history: { opps_title: string; opps: string[]; opps_empty: string; title: string; events: { date: string; record_id?: number | null; summary: string; tags: string[]; icon?: string }[]; empty: string };
  deals: {
    title: string;
    lede: string;
    crm_note: string;
    deals: {
      id: string;
      name: string;
      facts: { label: string; value: string }[];
      crm: { label: string; stage: string; when: string; source: string; fields: [string, string][] };
      records_title: string;
      records: DealRecord[];
      records_empty: string;
    }[];
    empty: string;
    others_title: string;
    others_note: string;
    others: { id: string; line: string; records: DealRecord[] }[];
  };
  facts: { known_title: string; known: Fact[]; caveat: string; inferred_title: string; inferred: Fact[]; none: string };
  team: { lines: string[]; facts: Fact[] };
  spend: { title: string; tag: string; line: string; head: string[]; rows: { id: string; name: string; budget: string; reached: number; share: string }[]; total: string; notes: string[]; empty: string };
}

/** The Forecast, an action at the top of a company's page (GET /api/accounts/{id}/forecast; dashboard/views/proof.py,
    forecast_tab). It decides nothing. */
export interface ForecastData {
  title: string;
  tag: string;
  line: string;
  empty: string;
  which: string;
  moved_title: string;
  moved: { text: string; effect: string; short?: string; kind?: "raises" | "lowers"; glyph?: string }[];
  moved_note: string;
  unseen: string[];
  totals_title: string;
  totals: string[];
  not: string;
  forward: string;
  how_title: string;
  how: string[];
  /** look B: the chance as ten cubes and a figure ("About 7 in 10"), the day it names, the tag and the title over the
      lines in a few words, and which way each line moved it */
  n?: number | null;
  of?: number | null;
  figure_label?: string;
  by?: string;
  tag_short?: string;
  moved_title_short?: string;
  both?: string;
}
