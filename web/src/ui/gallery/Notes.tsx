// Development only: My notes (a person's own notes on a company) and the record hits of the search, in look B. The
// boxes are the service's own answers (GET /api/accounts/ACC-001/my-notes and GET /api/search?q=abc proposal as
// Daniel Reyes, November 30, 2026); the two notes are sample words a person might type. A press here asks the
// service, which answers that nobody is signed in: the box then shows that sentence, as it shows any problem.
import { useState } from "react";

import { type MyNotesBox, MyNotesPart } from "../MyNotes";
import { type RecordGroup, RecordGroupList } from "../RecordHits";
import { Section, State, States } from "./parts";

const EMPTY: MyNotesBox = {
  title: "My notes",
  private: "Only you see these. They count for nothing: no rule reads them.",
  problem: "",
  notes: [],
  empty: "No note on this company yet.",
  form: { label: "Add a note", placeholder: "CFO prefers calls in the morning", button: "Add", busy: "Saving…", max_chars: 500 },
  edit: { button: "Edit", label: "Your note", save: "Save", cancel: "Cancel" },
  delete: { button: "Delete", yes: "Yes, delete it", no: "Keep it" },
  said: { add: "Your note was added.", save: "Your note was saved.", delete: "Your note was deleted." },
  ai: null,
  ai_line: "",
};

const TWO: MyNotesBox = {
  ...EMPTY,
  notes: [
    { id: "g-note-2", text: "Elena wants the engagement letter before the board meets on December 3.", date: "November 30, 2026", tag: "" },
    { id: "g-note-1", text: "The CFO prefers calls in the morning. Legal answers by email only.", date: "November 28, 2026 · edited November 30, 2026", tag: "Tidied with AI" },
  ],
  // config/my_notes.yaml, tidy > page (the model's name is written by Python; left general here)
  ai: { button: "Tidy with AI (about $0.003)", busy: "Tidying…", help: "Sends only these notes to the model, with the names on file replaced. Nothing is sent before you press." },
};

const UNREAD: MyNotesBox = {
  ...EMPTY,
  problem: "Your own notes are not shown and none is saved, because the file my-notes/daniel.json cannot be read (it is not a file of notes as this page writes it); nothing in it was changed.",
  form: null,
};

const HITS: RecordGroup = {
  id: "ACC-001",
  name: "ABC Corp",
  href: "/__gallery",
  open: "Open ABC Corp",
  count: "2 records",
  results: [
    {
      id: 3493,
      company_id: "ACC-001",
      company: "ABC Corp",
      date: "September 23, 2026",
      iso: "2026-09-23",
      kind: "Proposal",
      from: "From a proposal step",
      fact: "A second quote was received on September 23, 2026.",
      who: "",
      words: "",
      deal: "AI assurance review · $360,000 · Engagement letter",
      under: "AI assurance review · $360,000 · Engagement letter · From a proposal step",
      tags: [],
      href: "/__gallery",
      company_href: "/__gallery",
      record_href: "/__gallery",
      record_label: "Open it in the company's full history",
      record_name: "Open it in the company's full history: Proposal, ABC Corp, September 23, 2026, from a proposal step. A second quote was received on September 23, 2026.",
    },
    {
      id: 3492,
      company_id: "ACC-001",
      company: "ABC Corp",
      date: "June 1, 2026",
      iso: "2026-06-01",
      kind: "Proposal",
      from: "From a proposal step",
      fact: "A second quote is required. That was recorded on June 1, 2026.",
      who: "",
      words: "",
      deal: "AI assurance review · $360,000 · Engagement letter",
      under: "AI assurance review · $360,000 · Engagement letter · From a proposal step",
      tags: [],
      href: "/__gallery",
      company_href: "/__gallery",
      record_href: "/__gallery",
      record_label: "Open it in the company's full history",
      record_name: "Open it in the company's full history: Proposal, ABC Corp, June 1, 2026, from a proposal step. A second quote is required. That was recorded on June 1, 2026.",
    },
  ],
};

function Notes({ first }: { first: MyNotesBox }) {
  const [box, setBox] = useState(first);
  return <MyNotesPart id="ACC-001" review="2026-11-30" box={box} onChange={setBox} level={3} />;
}

export function NotesParts() {
  return (
    <Section id="notes" name="MyNotes (a person's own notes on a company) and RecordGroupList (the search's records)">
      <States>
        <State name="MyNotes: no note yet (the service's own answer)">
          <Notes first={EMPTY} />
        </State>
        <State name="MyNotes: two notes, one edited and tidied; Tidy with AI where a key is">
          <Notes first={TWO} />
        </State>
        <State name="MyNotes: the file cannot be read: one sentence, and nothing can be added">
          <Notes first={UNREAD} />
        </State>
        <State full name="RecordGroupList: a company's records that hold the words asked for (the page /search)">
          <RecordGroupList group={HITS} />
        </State>
      </States>
    </Section>
  );
}
