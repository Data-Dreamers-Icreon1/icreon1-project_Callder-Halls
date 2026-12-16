// Development only: the words and shapes the gallery draws, taken from the specification's own examples (BUILD-SPEC
// sections 2 and 4). They are never in the built pages: the gallery is not built (import.meta.env.DEV).

import type { Busy, SignedIn, Words } from "../../types/session";
import type { FindAnswer } from "../FindCompany";
import type { WeekMapData } from "../pictures/WeekMap";
import type { TimelinePicture } from "../pictures/Timeline";

export const WORDS: Words = {
  skip_list: "Skip to the list",
  skip_page: "Skip to the page",
  menu: "Pages",
  close: "Close",
  sign_out: "Sign out",
  about: "About the numbers",
  reading_today: "Reading your companies…",
  reading_company: "Reading the company…",
  reading_list: "Reading the list…",
  reading_record: "Reading the record…",
  counting: "Counting…",
  being_built: "The list is being built again.",
  changed_marked: "What changed is marked like this on the page.",
  broken: "This part could not be drawn. Nothing on the list was changed.",
  back_to: { label: "Back to Today", href: "/__gallery" },
  stopped: {
    head: "The prototype is not answering.",
    text: "Start it again: double-click the starter you opened it with, or run bash start.sh in the project folder. Then reload this page and sign in. Nothing that was added is lost.",
  },
  reload: "Reload this page",
  retry: "The page tries again by itself every 5 seconds.",
  as_of: "What you see below is the page as it was at {time}. It does not change until the prototype answers.",
  back: "The prototype is answering again.",
  keys_title: "Keys",
  keys_button: "Keys",
  keys_switch: "Single keys (/, j, k)",
  keys: [
    { keys: ["/"], does: "Find a company" },
    { keys: ["Ctrl", "K"], does: "Find a company" },
    { keys: ["j"], does: "The next company in the list" },
    { keys: ["k"], does: "The company before" },
    { keys: ["?"], does: "This card" },
    { keys: ["Esc"], does: "Close a box, or the open part" },
  ],
};

export const SESSION: SignedIn = {
  signed_in: true,
  firm: { name: "Calder Hollis", line: "AI Assurance and Controls · account intelligence" },
  person: { id: "daniel", name: "Daniel Reyes", first_name: "Daniel", role: "Account leader", initials: "DR" },
  pages: [
    { name: "Today", slug: "today" },
    { name: "Pipeline", slug: "pipeline" },
    { name: "Account", slug: "account" },
    { name: "For the partners", slug: "partners" },
  ],
  back: { label: "Back to Today", slug: "today" },
  may: { write: true, ask: true, add: true, start_again: true, export: false },
  always: "Counts of what happened; the one forecast, on a company's page, says so. Attention points add up written rules to say who to look at first; they are not a probability.",
  always_short: "Counts of what happened; the one forecast, on a company's page, says so.",
  words: WORDS,
  find: { label: "Find a company", key: "/" },
  theme: { default: "dark", to_light: "Switch to the light theme", to_dark: "Switch to the dark theme", light_on: "The light theme is on.", dark_on: "The dark theme is on." },
  copy: { line: "This copy: Calder Hollis (forecast) · November 27, 2026 (2211d7a) · started 7:31 PM" },
};

export const FIND: FindAnswer = {
  matches: [
    { id: "ACC-077", name: "Golden Glen Clinics", need: { kind: "find", word: "Verify" }, line: "Proposal · Follow up on the proposal." },
    { id: "ACC-078", name: "Blue Glen Clinics", need: { kind: "rest", word: "Hold" }, line: "Identified — interested · Keep in the nurture program." },
    { id: "ACC-079", name: "Red Glen Clinics", need: { kind: "rest", word: "Hold" }, line: "Identified — aware · Keep in the nurture program." },
    { id: "ACC-080", name: "Oak Glen Clinics", need: { kind: "rest", word: "Hold" }, line: "Identified — interested · Keep in the nurture program." },
  ],
  foot: "↑ ↓ to choose · Enter opens · Esc closes. 4 of your 30 companies.",
  none: "No company of yours has these letters in its name.",
};

export const BUSY: Busy = {
  busy: true,
  what: "Adding Week 4, December 7, 2026",
  seconds: 12,
  step: "Applying the rules",
  steps: { n: 3, of: 4 },
  dates: { n: 2, of: 7 },
  line: "Step 3 of 4: Applying the rules (review date 2 of 7)",
  seconds_line: "12 seconds so far",
  later: "This computer is busy, so it takes longer than usual. Nothing is lost.",
  names: ["Reading the files", "Matching companies", "Applying the rules", "Putting the new list in place"],
  still: "The list below is still the one of November 30. It changes once, when the new one is ready; nothing needs to be pressed again.",
};

export const MAP: WeekMapData = {
  label: "Your 30 companies on November 30, 2026: where each stands, and what it needs this week.",
  total: "30 companies",
  columns: [
    { stage: "Aware", label: "Aware", n: 5 },
    { stage: "Interested", label: "Interested", n: 7 },
    { stage: "Qualified Lead", label: "Qualified", n: 0 },
    { stage: "Active Conversation", label: "Discovery", n: 2 },
    { stage: "Proposal / RFP", label: "Proposal", n: 3 },
    { stage: "Verbal Commitment", label: "Verbal win", n: 1 },
    { stage: "Signed Agreement", label: "Signed", n: 4 },
    { stage: "Stalled", label: "Stalled", n: 3 },
    { stage: "Lost", label: "Closed lost", n: 5 },
  ],
  rows: [
    { kind: "act", word: "2 to act", cells: [{ stage: "Proposal / RFP", companies: [{ id: "ACC-045", name: "South Line Bank", changed: false }] }, { stage: "Verbal Commitment", companies: [{ id: "ACC-001", name: "ABC Corp", changed: true }] }] },
    { kind: "push", word: "1 to push", cells: [{ stage: "Active Conversation", companies: [{ id: "ACC-021", name: "Nimblepath Software", changed: false }] }] },
    {
      kind: "find",
      word: "4 to verify",
      cells: [
        { stage: "Active Conversation", companies: [{ id: "ACC-030", name: "Drumlin Foods", changed: true }] },
        { stage: "Proposal / RFP", companies: [{ id: "ACC-077", name: "Golden Glen Clinics", changed: false }, { id: "ACC-012", name: "Silver Gate Retail", changed: false }] },
        { stage: "Stalled", companies: [{ id: "ACC-019", name: "Hart & Voss Logistics", changed: false }] },
      ],
    },
    { kind: "last_call", word: "2 to revive", cells: [{ stage: "Stalled", companies: [{ id: "ACC-033", name: "Golden Line Bank", changed: false }, { id: "ACC-034", name: "Ivenbrook Energy", changed: false }] }] },
    {
      kind: "rest",
      word: "21 to hold",
      cells: [
        { stage: "Aware", companies: Array.from({ length: 5 }, (_, i) => ({ id: `A${i}`, name: `Aware company ${i + 1}`, changed: false })) },
        { stage: "Interested", companies: Array.from({ length: 7 }, (_, i) => ({ id: `I${i}`, name: `Interested company ${i + 1}`, changed: false })) },
        { stage: "Signed Agreement", companies: Array.from({ length: 4 }, (_, i) => ({ id: `S${i}`, name: `Signed company ${i + 1}`, changed: false })) },
        { stage: "Lost", n: 18 },
      ],
    },
  ],
  legend: { needs: "needs you this week", rest: "can wait", changed: "stage is different since November 23, 2026 (2)" },
};

export const TIMELINE: TimelinePicture = {
  label: "The record on a time line",
  start: "2024-12-01",
  end: "2026-11-30",
  ticks: [
    { iso: "2025-01-01", label: "Jan 2025" },
    { iso: "2025-04-01", label: "Apr" },
    { iso: "2025-07-01", label: "Jul" },
    { iso: "2025-10-01", label: "Oct" },
    { iso: "2026-01-01", label: "Jan 2026" },
    { iso: "2026-04-01", label: "Apr" },
    { iso: "2026-07-01", label: "Jul" },
    { iso: "2026-11-30", label: "November 30, 2026" },
  ],
  stages: [
    { iso: "2024-12-10", label: "Identified — aware" },
    { iso: "2025-03-14", label: "Identified — interested" },
    { iso: "2025-08-01", label: "Qualified" },
    { iso: "2025-10-20", label: "Discovery" },
    { iso: "2026-06-01", label: "Proposal" },
    { iso: "2026-11-27", label: "Verbal win" },
  ],
  marks: [
    { iso: "2025-03-14", kind: "real", said: "A discovery meeting was held on March 14, 2025." },
    { iso: "2025-08-01", kind: "real", said: "A reply arrived." },
    { iso: "2025-08-01", kind: "fact", said: "Budget was confirmed in a note." },
    { iso: "2025-10-20", kind: "real", said: "A meeting." },
    { iso: "2025-12-01", kind: "real", said: "A meeting." },
    { iso: "2026-02-10", kind: "real", said: "A call." },
    { iso: "2026-06-01", kind: "real", said: "A proposal was sent." },
    { iso: "2026-06-01", kind: "fact", said: "A second quote is required." },
    { iso: "2026-11-25", kind: "real", said: "A meeting with a decision maker." },
    { iso: "2026-11-27", kind: "real", said: "A verbal yes." },
    { iso: "2026-11-27", kind: "real", said: "A verbal yes, from a note." },
    { iso: "2025-01-05", kind: "exposure", said: "An ad." },
    { iso: "2025-02-11", kind: "exposure", said: "A webinar." },
    { iso: "2025-04-20", kind: "exposure", said: "A visit." },
    { iso: "2025-09-15", kind: "exposure", said: "Outreach." },
    { iso: "2026-04-15", kind: "exposure", said: "A CRM claim." },
  ],
  quiet: [
    { from: "2025-03-20", to: "2025-07-31", label: "133 days quiet" },
    { from: "2025-08-19", to: "2025-10-20", label: "62 days quiet" },
  ],
  legend: {
    real: "A real step: a meeting, a proposal, a reply, a verbal yes",
    fact: "A fact from a note or a check",
    exposure: "Outreach, an ad, a visit or a CRM claim: not interest",
    quiet: "Quiet: 45 days or more with no real step",
  },
  lanes: { stage: "Stage", real: "Real steps", exposure: "Not interest" },
};
