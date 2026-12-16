// Development only: what look B's parts draw in the gallery that the saved answers of round2.fixtures.ts do not hold
// yet (the fields b-python adds): each company's heartbeat (`pulse`), the day's new records, ABC Corp's call sheet
// and forecast in their short words. The values are the ones the owner's chosen mocks drew
// (the design direction's sample and the mocks' HTML): synthetic, from the demonstration list after
// Week 3 (review date November 30, 2026). Never in the built pages.
import type { MarkKind } from "../Icons";
import type { PulsePoint } from "../Pulse";

/** [[days before the review date, records that day, restarts the quiet clock], …] for the last 182 days */
export const PULSE: Record<string, PulsePoint[]> = {
  "ACC-001": [[3, 2, true], [5, 1, true], [41, 3, true], [68, 1, true], [103, 2, true], [144, 2, true]],
  "ACC-045": [[11, 1, true], [31, 2, true]],
  "ACC-021": [[18, 3, true], [31, 1, true], [37, 1, true], [145, 1, true], [166, 3, true]],
  "ACC-061": [[12, 1, true], [31, 2, true]],
  "ACC-077": [[31, 2, true]],
  "ACC-013": [[6, 1, true], [168, 1, true]],
  // a message 34 days ago did not restart the quiet clock (the conflict check is still open): a dot on the line
  "ACC-005": [[34, 1, false], [62, 2, true], [79, 2, true], [121, 2, true], [153, 1, true], [154, 1, true], [158, 4, true], [179, 1, true]],
  "ACC-073": [],
  "ACC-069": [],
};

export const B_LABELS = {
  quiet: "Quiet",
  quiet_info: "Days since the last step forward. The line shows the last 26 weeks: each spike is a record, flat is quiet.",
  quiet_label: "days quiet",
  axis: ["26 weeks", "now"] as [string, string],
  review_short: "Nov 30, 2026",
  package_short: "Add Week 4",
  records_title: "New records",
  records_sub: "Nov 30 · 3 companies",
  earlier: "3 earlier days",
  where: "Where this comes from",
  record: "Record",
  start_again: "Start again",
  back: "Today",
  proof: "Background and proof",
  proof_count: 11,
  call_sheet: "Call sheet",
  download: "Download the call sheet",
  print: "Print",
  prepared: "Prepared for",
  as_of: "As of November 30, 2026",
  to_confirm: "To confirm",
  the_records: "The records",
  deciders: "Decision makers",
  messages: "Last messages",
  rules_short: "Written rules, not AI. It decides nothing.",
  forecast_tag: "Forecast · may be wrong",
  forecast_words: "About 7 in 10",
  forecast_by: ["sign by", "May 29, 2027"] as [string, string],
  raised_by: "Raised by",
  how_made: "How it was made",
};

export const DAY_FIGURES = { changed: { n: 2, short: "changed" }, records: { n: 6, short: "new records" }, need: { n: 9, of: 30, short: "need you" } };

/** The day's new records, a company a tile (Today's drawer "New records"). */
export const NEW_RECORDS: { id: string; name: string; kind: MarkKind; word: string; rows: { icon: string; when: string; what: string; role: string }[] }[] = [
  {
    id: "ACC-001",
    name: "ABC Corp",
    kind: "act",
    word: "Act",
    rows: [
      { icon: "meeting", when: "Nov 25", what: "Meeting", role: "General Counsel" },
      { icon: "verbal-yes", when: "Nov 27", what: "Verbal yes", role: "CFO" },
      { icon: "write-back", when: "Nov 27", what: "Verbal yes · note", role: "CFO" },
      { icon: "mail", when: "Nov 27", what: "Message", role: "CFO" },
    ],
  },
  { id: "ACC-013", name: "Drumlin Foods", kind: "find", word: "Verify", rows: [{ icon: "meeting", when: "Nov 24", what: "Meeting", role: "CFO" }] },
  { id: "ACC-045", name: "South Line Bank", kind: "act", word: "Act", rows: [{ icon: "mail", when: "Nov 24", what: "Message", role: "CFO" }] },
];

export const CALL_SHEET = {
  questions: ["Who else is in the process?", "When will this be signed?"],
  note: { n: 1, word: "note", line: "Reporting lines inside this company are not on the file. They are not estimated." },
  records: [
    { when: "November 27, 2026 · Verbal yes", source: "Seller’s note", quote: "They gave a verbal yes." },
    { when: "November 27, 2026 · Verbal yes", source: "CRM activity", quote: "The CFO said they will go ahead." },
  ],
  deciders: [
    { name: "Elena Voss", role: "CFO", initials: "EV" },
    { name: "Farah Eze", role: "Controller", initials: "FE" },
    { name: "Ingrid Greene", role: "Chief Accounting Officer", initials: "IG" },
    { name: "Jamal Haddad", role: "CEO", initials: "JH" },
    { name: "Jordan Hale", role: "General Counsel", initials: "JH" },
    { name: "Keiko Ito", role: "Chair, Audit Committee", initials: "KI" },
    { name: "Owen Fischer", role: "VP Finance", initials: "OF" },
  ],
  messages: [
    { when: "November 27", who: "Elena Voss, CFO", tone: "Positive", key: "positive", parts: [["We are ", ""], ["happy", "pos"], [" to ", ""], ["go ahead", "pos"], [". Please send the engagement letter.", ""]] },
    { when: "November 20", who: "Jordan Hale, General Counsel", tone: "Neutral", key: "neutral", parts: [["Wednesday at ten works for the walkthrough. Our CFO will join.", ""]] },
  ] as { when: string; who: string; tone: string; key: string; parts: [string, string][] }[],
};

export const RAISED = ["Last step forward: 3 days", "Verbal yes", "Discovery meeting", "Client active: 3 days"];

export const PROOF_TABS: { key: string; name: string; icon: string }[] = [
  { key: "time_line", name: "Time line", icon: "calendar" },
  { key: "people", name: "People", icon: "people" },
  { key: "tone", name: "Tone", icon: "tone" },
  { key: "priority", name: "Priority and profile", icon: "confidence-3" },
  { key: "how", name: "How we got here", icon: "changed" },
  { key: "history", name: "Full history", icon: "record" },
  { key: "deals", name: "Deals", icon: "proposal" },
  { key: "facts", name: "Facts", icon: "check" },
  { key: "team", name: "For the team", icon: "note" },
  { key: "spend", name: "Marketing spend", icon: "money" },
  { key: "forecast", name: "Forecast", icon: "forecast" },
];
