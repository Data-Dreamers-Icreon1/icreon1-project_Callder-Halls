// Development only (npm run dev, then /__gallery): every shared component in every state of BUILD-SPEC 2.7, and
// every data picture of 2.11, with the specification's own example words. A state that a person makes with the mouse
// or the keyboard (hover, focus, pressed) is drawn here with the g-* classes of gallery.css, which copy the real rules.
// Not in the built pages.
import "./gallery.css";

import { useEffect, useState } from "react";
import { useSearchParams } from "react-router";

import { Actions, Part } from "../Actions";
import { Band, StateLine } from "../Band";
import { BusyLine, CopyLine, StoppedAsOf, StoppedBar, UpdatedBar } from "../Bars";
import { Box } from "../Box";
import { Broken } from "../Broken";
import { Button, LinkButton } from "../Button";
import { Cite, Cited, Figures, Sheet } from "../Cite";
import { CoverBar } from "../CoverBar";
import { Check, Field, PersonChoice } from "../Field";
import { FindCompany, KeysCard } from "../FindCompany";
import { CodeLine, Empty, Fold, Said, Waiting } from "../Fold";
import { Frame } from "../Frame";
import { Icon, MARK_KINDS } from "../Icons";
import { IconSet } from "./IconSet";
import { Mark, MarkWord, Tag } from "../Mark";
import { BusyTrack } from "../pictures/BusyTrack";
import { Roll, StageHistory } from "../pictures/Roll";
import { PaceLine, StageBar, Tenths, ThirtySquares } from "../pictures/Small";
import { RecordTimeline, WayTicks } from "../pictures/Timeline";
import { WeekMap } from "../pictures/WeekMap";
import { Receipt } from "../Receipt";
import { Lead, Row, Rows } from "../Row";
import { ScrollRegion } from "../ScrollRegion";
import { Statement } from "../Statement";
import { Seg, Tabs } from "../Tabs";
import { BUSY, FIND, MAP, SESSION, TIMELINE, WORDS } from "./fixtures";
import { EmailParts } from "./Email";
import { CompanyLook, Look, TodayLook } from "./Look";
import { NotesParts } from "./Notes";
import { VoiceParts } from "./Voice";
import { BothContext, Section, State, States } from "./parts";
import { RoundTwo } from "./RoundTwo";

const WORD: Record<string, string> = { act: "Act", push: "Push", find: "Verify", last_call: "Revive", changed: "Changed", rest: "Hold" };

// Find a company asks the service; in the gallery it is answered with the specification's example
function answerFind() {
  const real = window.fetch.bind(window);
  window.fetch = (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    if (url.includes("/api/find")) return Promise.resolve(new Response(JSON.stringify(FIND), { status: 200, headers: { "Content-Type": "application/json" } }));
    return real(input, init);
  };
}

/** /__gallery: the frame as the session will send it (words, Find a company, the copy line), the gallery inside. */
export function GalleryFrame() {
  useEffect(() => {
    document.title = "Gallery · Calder Hollis";
    answerFind();
  }, []);
  return <Frame session={SESSION} />;
}


export default function Gallery() {
  const [tab, setTab] = useState("time_line");
  const [seg, setSeg] = useState("nov30");
  const [open, setOpen] = useState<string | null>("call");
  const [box, setBox] = useState(false);
  const [keys, setKeys] = useState(false);
  const [find, setFind] = useState(false);
  const [cite, setCite] = useState<number | null>(2);
  const [tick, setTick] = useState(true);
  // ?view=both in the address draws every part twice, the dark deck over its light twin
  const [search, setSearch] = useSearchParams();
  const both = search.get("view") === "both";
  // ?look=today and ?look=company draw one page alone under the header, as look B's own pictures show it
  // (shots4/dir-b/SHOW-today.png, SHOW-abc.png): the picture to hold beside them
  const look = search.get("look");
  if (look === "today" || look === "company") {
    return (
      <div className="gallery g-alone">
        <h1 className="unseen">{look === "today" ? "Look B: Today" : "Look B: a company's page"}</h1>
        {look === "today" ? <TodayLook /> : <CompanyLook />}
      </div>
    );
  }
  return (
    <BothContext.Provider value={both}>
    <div className="gallery">
      <h1>Gallery</h1>
      <p className="quiet g-lede">Look B, “Command deck”: every shared part in every state, with the service's own saved answers. The switch in the header changes the theme of the whole page, as on every page; “Both themes” draws each part twice. Development only.</p>
      <div className="g-view">
        <Seg
          label="View"
          options={[
            { key: "one", label: "This theme" },
            { key: "both", label: "Both themes" },
          ]}
          chosen={both ? "both" : "one"}
          onChoose={(key) => setSearch(key === "both" ? { view: "both" } : {}, { replace: true })}
        />
        <p className="quiet g-alone-links">
          One page alone, under the header: <a href="/__gallery?look=today">Today</a> · <a href="/__gallery?look=company">a company's page</a>
        </p>
      </div>

      <Look />
      <IconSet />
      <RoundTwo />
      <EmailParts />
      <VoiceParts />
      <NotesParts />

      <Section id="marks" name="Marks and words">
        <States>
          <State name="Mark, MarkWord: the six">
            <p className="g-row">
              {MARK_KINDS.map((kind) => (
                <MarkWord key={kind} kind={kind}>
                  {WORD[kind]}
                </MarkWord>
              ))}
            </p>
            <p className="g-row g-big">
              {MARK_KINDS.map((kind) => (
                <Mark key={kind} kind={kind} />
              ))}
            </p>
          </State>
          <State name="Tag: plain, inferred">
            <p className="g-row">
              <Tag>Known</Tag>
              <Tag inferred>Draft</Tag>
              <Tag inferred>Estimate</Tag>
              <Tag inferred>Forecast</Tag>
            </p>
          </State>
          <State name="StateLine">
            <StateLine items={[{ text: "Proposal" }, { text: "Progressing" }, { text: "High confidence" }, { text: "Verify", kind: "find" }, { text: "Tone: positive, cooling", look: "reading" }, { text: "Records from your files", look: "files" }, { text: "Fee on file: $360,000" }]} />
          </State>
          <State name="is-changed: the last action's mark, with its word">
            <p>
              <span className="is-changed">Week 4, December 7, 2026</span>
              <span className="news-word">new</span>
            </p>
          </State>
        </States>
      </Section>

      <Section id="buttons" name="Button">
        {(["primary", "secondary", "quiet"] as const).map((kind) => (
          <div className="g-buttons" key={kind}>
            <p className="g-name">{kind}</p>
            <Button kind={kind} label="Open ABC Corp" />
            <Button kind={kind} label="Hover" className="g-hover" />
            <Button kind={kind} label="Focus" className="g-focus" />
            <Button kind={kind} label="Pressed" className="g-pressed" />
            <Button kind={kind} label="Save the note" busy="Saving your note and building the list again…" />
            <Button kind={kind} label="Disabled" disabled />
            <Button kind={kind} label="Held" className="is-held" disabled />
          </div>
        ))}
        <div className="g-buttons">
          <p className="g-name">sizes s, m, l</p>
          <Button size="s" label="Open" />
          <Button size="m" label="Add the data package" />
          <Button size="l" kind="primary" label="Open ABC Corp" />
          <Button kind="primary" icon={<Icon name="down" />} label="Download the call sheet" />
        </div>
        <div className="g-buttons">
          <p className="g-name">LinkButton</p>
          <LinkButton href="/__gallery" label="Back to Today" kind="quiet" icon={<Icon name="back" />} />
          <LinkButton href="/__gallery" label="Open" size="s" />
          <LinkButton href="/__gallery" label="Hover" size="s" className="g-hover" />
          <LinkButton href="/__gallery" label="Focus" size="s" className="g-focus" />
          <LinkButton href="/api/monday/handover?download=true" label="Download it" download icon={<Icon name="down" />} />
        </div>
      </Section>

      <Section id="rows" name="Lead and Row">
        <Band id="band-act" name="Act" count="2" kind="act">
          <Lead
            company={{ id: "ACC-001", name: "ABC Corp", line: " · Verbal win · High confidence", step: "Move the verbal yes to a signature.", who: "Elena Voss", channel: "Email", why: "Send the signing paper to Elena Voss at ABC Corp. The verbal yes was on November 27, 2026, and no warning has been recorded since." }}
            href="/__gallery"
            openLabel="Open ABC Corp"
            news="Moved from Proposal to Verbal win"
            note={["New step this week"]}
          />
          <Rows>
            <Row company={{ id: "ACC-045", name: "South Line Bank", line: " · Proposal · Medium confidence", step: "Follow up on the proposal.", who: "Carlos Rossi", channel: "Email" }} href="/__gallery" openLabel="Open" openName="Open South Line Bank" note={["On this step since November 23"]} />
          </Rows>
        </Band>
        <Band id="band-find" name="Verify" count="4" kind="find" className="g-focus-within">
          <Rows>
            <Row company={{ id: "r1", name: "Hart & Voss Logistics", line: " · Stalled · Low confidence", step: "Resolve the open conflict check before the next meeting.", who: "Priya Nair", channel: "Meeting" }} href="/__gallery" openLabel="Open" openName="Open Hart & Voss Logistics" news="Moved from Discovery to Stalled" note={["On this step since November 16", "Your note of November 24"]} />
            <li className="g-li-hover">
              <div className="row g-row-hover">
                <div className="row-main">
                  <p className="row-line">
                    <b>Golden Glen Clinics</b> · Proposal · Low confidence (hover)
                  </p>
                  <p className="row-step">Follow up on the proposal.</p>
                </div>
                <p className="row-who">
                  <b>Leah Meyer</b>Email
                </p>
                <span className="btn btn-s row-open">Open</span>
              </div>
            </li>
            <li>
              <div className="row g-row-focus">
                <div className="row-main">
                  <p className="row-line">
                    <b>Silver Gate Retail</b> · Proposal · Low confidence (focus)
                  </p>
                  <p className="row-step">Follow up on the proposal.</p>
                </div>
                <p className="row-who">
                  <b>Mara Lind</b>Meeting
                </p>
                <span className="btn btn-s row-open g-focus">Open</span>
              </div>
            </li>
            <Row company={{ id: "r4", name: "Drumlin Foods", owner: "(Daniel Reyes)", line: " · Discovery · Medium confidence", step: "Keep discovery moving toward a proposal.", who: "Tom Hale", channel: "Call" }} href="/__gallery" openLabel="Open" openName="Open Drumlin Foods" changed news="Moved from Stalled to Discovery" />
            <li>
              <div className="row is-back g-back">
                <div className="row-main">
                  <p className="row-line">
                    <b>Blue Gate Retail</b> · Qualified · Medium confidence (came back from it: the ring for 1.2 s)
                  </p>
                  <p className="row-step">Book the discovery meeting.</p>
                </div>
                <p className="row-who">
                  <b>Gloria Vargas</b>Email
                </p>
                <span className="btn btn-s row-open">Open</span>
              </div>
            </li>
          </Rows>
        </Band>
      </Section>

      <Section id="tabs" name="Tabs and Seg">
        <Tabs
          label="Background and proof"
          tabs={[
            { key: "time_line", name: "Time line" },
            { key: "people", name: "People" },
            { key: "tone", name: "Tone" },
            { key: "forecast", name: "Forecast" },
          ]}
          chosen={tab}
          onChoose={setTab}
        >
          <p className="sentence">The panel of the chosen tab ({tab}). Arrow Left and Right move between the tabs when one has the focus.</p>
        </Tabs>
        <States>
          <State name="Seg: chosen, a press beside it, cannot be chosen">
            <Seg
              label="Review dates"
              options={[
                { key: "before", label: <Icon name="back" />, name: "The review date before", press: true },
                { key: "earlier", label: "Earlier" },
                { key: "nov23", label: "Nov 23" },
                { key: "nov30", label: "Nov 30" },
                { key: "after", label: <Icon name="fwd" />, name: "The review date after", press: true, disabled: true },
              ]}
              chosen={seg}
              onChoose={(key) => key !== "before" && key !== "after" && setSeg(key)}
            />
          </State>
          <State name="Seg: focus">
            <div className="seg" role="group" aria-label="Period">
              <button type="button" aria-pressed="true">
                Last 6 months
              </button>
              <button type="button" aria-pressed="false" className="g-focus-inset">
                Last 12 months
              </button>
              <button type="button" aria-pressed="false">
                Since launch
              </button>
            </div>
          </State>
        </States>
      </Section>

      <Section id="actions" name="Actions and Part">
        <States>
          <State name="nothing open: the first is the solid one">
            <Actions actions={[{ key: "x-call", label: "Prepare the call", icon: <Icon name="prepare-call" /> }, { key: "x-ask", label: "Ask AI", icon: <Icon name="ask-ai" /> }, { key: "x-write", label: "Write back what happened", icon: <Icon name="write-back" /> }]} open={null} onOpen={() => undefined} />
          </State>
          <State name="one open: marked like a chosen tab; its part under the row">
            <Actions actions={[{ key: "call", label: "Prepare the call", icon: <Icon name="prepare-call" /> }, { key: "ask", label: "Ask AI", icon: <Icon name="ask-ai" /> }, { key: "write", label: "Write back what happened", icon: <Icon name="write-back" /> }]} open={open} onOpen={setOpen} />
            {open && (
              <Part actionKey={open} title={open === "call" ? "Prepare the call" : open === "ask" ? "Ask AI" : "Write back what happened"} closeLabel="Close" onClose={() => setOpen(null)} focus="none" bar={open === "call" ? <><Button kind="primary" icon={<Icon name="down" />} label="Download the call sheet" /><p className="quiet">The sheet holds what this page shows on November 30, 2026.</p></> : undefined}>
                <p className="sentence">The part's contents. Escape with the focus inside closes it; the focus goes back to its action.</p>
              </Part>
            )}
          </State>
        </States>
      </Section>

      <Section id="boxes" name="Box, Find a company, the keys card">
        <States>
          <State name="Box (a dialog over the page; press to open)">
            <p className="g-row">
              <Button label="Proposal" aria-label="Proposal · 3" onPress={() => setBox(true)} local />
              <Button label="Find a company" onPress={() => setFind(true)} local />
              <Button label="The keys card" onPress={() => setKeys(true)} local />
            </p>
            <Box title="Proposal: 3 companies" open={box} onClose={() => setBox(false)} closeLabel="Close">
              <ul className="said-lines">
                <li>
                  <a className="name" href="/__gallery">
                    South Line Bank
                  </a>{" "}
                  moved from Discovery to Proposal on November 19.
                </li>
                <li>
                  <a className="name" href="/__gallery">
                    Golden Glen Clinics
                  </a>{" "}
                  has been at Proposal since June 2.
                </li>
              </ul>
            </Box>
            <FindCompany open={find} onClose={() => setFind(false)} label="Find a company" />
            <KeysCard open={keys} onClose={() => setKeys(false)} words={WORDS} />
          </State>
          <State name="Box without showModal: drawn in the page, under its control">
            <section className="box box-inline" role="region" aria-label="Proposal: 3 companies (in the page)">
              <div className="box-in">
                <div className="box-head">
                  <h2>Proposal: 3 companies</h2>
                  <button type="button" className="box-close" aria-label="Close">
                    <Icon name="close" />
                  </button>
                </div>
                <ul className="said-lines">
                  <li>South Line Bank moved from Discovery to Proposal on November 19.</li>
                </ul>
              </div>
            </section>
          </State>
        </States>
      </Section>

      <Section id="statement" name="Statement and Figures">
        {/* as a page draws it: a table that may be wider than a narrow window stands in a ScrollRegion */}
        <ScrollRegion name="Where the companies stand">
        <Statement
          caption="Where the companies stand"
          head={[{ name: "Stage" }, { name: "Companies", num: true }, { name: "Share" }, { name: "Change", help: "Against the review date before." }]}
          rows={[
            ["Discovery", 2, 40, "+1"],
            ["Proposal", 3, 60, "+1"],
            ["Verbal win", 1, 20, "0"],
          ]}
          total={["All", 6, null, "+2"]}
          cell={(row, column) =>
            column === 0 && row[0] === "Proposal" ? (
              <button type="button" className="cell-press" aria-expanded="true" aria-label="Proposal · 3">
                Proposal
              </button>
            ) : column === 2 ? (
              <StageBar share={Number(row[2])} />
            ) : undefined
          }
        />
        </ScrollRegion>
        <div className="g-figures">
          <Figures
            items={[
              { label: "Open pursuits", line: "Discovery 2, Proposal 3, Verbal win 1, Stalled 3. All 9 need you this week.", value: "9" },
              { label: "Changed since November 23, 2026", line: "Stage is different now", value: "2" },
              { label: "Signed", line: "Nothing to chase", value: "4" },
            ]}
          />
        </div>
      </Section>

      <Section id="fields" name="Field, Check, PersonChoice, Fold">
        <States>
          <State name="rest, hover, focus">
            <Field label="Passcode">{(c) => <input className="input" type="password" {...c} />}</Field>
            <Field label="Hover">{(c) => <input className="input g-input-hover" {...c} />}</Field>
            <Field label="Focus">{(c) => <input className="input g-input-focus" defaultValue="daniel-2026" {...c} />}</Field>
          </State>
          <State name="error, help, read-only">
            <Field label="Passcode" error="That passcode does not match. Nothing was opened." extra="Caps Lock is on.">
              {(c) => <input className="input" type="password" defaultValue="DANIEL-2026" {...c} />}
            </Field>
            <Field label="Note" help="At most 4,000 characters.">{(c) => <textarea className="textarea" {...c} placeholder="What happened, in your words" />}</Field>
            <Field label="Read-only">{(c) => <input className="input" readOnly defaultValue="November 30, 2026" {...c} />}</Field>
          </State>
          <State name="select; Check">
            <Field label="Outcome">
              {(c) => (
                <select className="select" {...c}>
                  <option>No outcome</option>
                  <option>Meeting booked</option>
                </select>
              )}
            </Field>
            <p className="g-row">
              <Check label="Read it this way" checked={tick} onChange={setTick} />
              <Check label="Not ticked" checked={false} onChange={() => undefined} />
            </p>
          </State>
          <State name="PersonChoice: one person, several">
            <PersonChoice people={[{ id: "daniel", name: "Daniel Reyes", role: "Account leader" }]} label="Who are you?" chosen="daniel" onChoose={() => undefined} />
            <PersonChoice
              people={[
                { id: "daniel", name: "Daniel Reyes", role: "Account leader" },
                { id: "maya", name: "Maya Okafor", role: "Account leader" },
              ]}
              label="Who are you?"
              chosen="daniel"
              onChoose={() => undefined}
            />
          </State>
          <State name="Fold: closed, open, quiet">
            <Fold summary="Start again">
              <p>Takes every added file and note off the list.</p>
            </Fold>
            <Fold summary="Where this comes from" defaultOpen>
              <p className="sentence">The rules' own words for each company, on the review date shown.</p>
            </Fold>
            <Fold summary="3 earlier days" quiet>
              <p>November 23, 2026 · 4 records about 4 companies</p>
            </Fold>
          </State>
        </States>
      </Section>

      <Section id="said" name="Said, Receipt">
        <States>
          <State name="Said: done, problem, note">
            <Said tone="done" quiet>
              <p>Your note was saved, and the list was built again.</p>
            </Said>
            <Said tone="problem" quiet>
              <p>That data package is already on the list, or it is not in the folder.</p>
            </Said>
            <Said tone="note">
              <p>Sign in again: this copy was restarted.</p>
            </Said>
          </State>
          <State name="Receipt: busy (GET /api/busy)">
            <Receipt state="busy" busy={BUSY} />
          </State>
          <State name="Receipt: done">
            <Receipt state="done" done="2026-11-16 Week 1.xlsx was added: 3 tables read, 5 rows used. Review date moved from November 11 to November 16, 2026 because of the records added.">
              <p className="quiet">
                What changed is marked like this on the page. <span className="is-changed">new</span>
              </p>
              <ul className="receipt-checks">
                <li>
                  <MarkWord kind="act">matched</MarkWord> 'ABC Corporation' in this file was read as ABC Corp.
                </li>
              </ul>
            </Receipt>
          </State>
          <State name="Receipt: problem">
            <Receipt state="problem" problem="2026-11-16 Week 1 (1).xlsx is not a data package, so it is not offered." />
          </State>
          <State name="Receipt: idle (in the page, no height)">
            <Receipt state="idle" />
          </State>
        </States>
      </Section>

      <Section id="waiting" name="Waiting, Empty, Broken">
        <States>
          <State name="Waiting (unseen for 0.4 s)">
            <Waiting say="Reading your companies…" shape="today" />
          </State>
          <State name="Empty">
            <Empty say="This page is still in the earlier dashboard while it is moved here." more="Everything the data admin does works there, on the same list. Open it from the project folder:" action={<CodeLine>bash start.sh --old</CodeLine>} />
          </State>
          <State name="Broken (a part that threw)">
            <Broken say={WORDS.broken} back={WORDS.back_to} />
          </State>
        </States>
      </Section>

      <Section id="cite" name="Cite, Sheet">
        <States>
          <State name="Cite: rest, open, seen; its record">
            <p className="answer-sentence">
              The proposal was sent on June 1, 2026, and legal was still reviewing it on October 20, 2026.
              <Cite n={1} open={cite === 1} seen onToggle={() => setCite(cite === 1 ? null : 1)} controls="g-cited-1" />
              <Cite n={2} open={cite === 2} onToggle={() => setCite(cite === 2 ? null : 2)} controls="g-cited-2" />
              <Cite n={3} open={cite === 3} onToggle={() => setCite(cite === 3 ? null : 3)} controls="g-cited-3" />
            </p>
            {cite === 2 && <Cited id="g-cited-2" record={{ n: 2, date: "October 20, 2026", line: "A note from the CRM", summary: "Legal is still reviewing the terms.", fields: [["Source", "CRM notes.csv, row 214"], ["Author", "Daniel Reyes"]] }} />}
          </State>
          <State name="Sheet">
            <Sheet id="g-sheet" title="Handover sheet" aside={<p className="quiet">As of November 30, 2026</p>}>
              <p className="sentence">For Maya Okafor, covering December 1 to 14, 2026.</p>
            </Sheet>
          </State>
        </States>
      </Section>

      <Section id="bars" name="The frame's bars">
        <States>
          <State name="CoverBar">
            <CoverBar bars={{ cover: ["Covering for Daniel Reyes until December 14, 2026."], cover_note: "His companies carry his name on every page.", cover_links: [{ label: "How Daniel works and his handover sheet", href: "/__gallery" }] }} />
          </State>
          <State name="UpdatedBar">
            <UpdatedBar show="This copy was updated while it was running. Close its window and start it again." />
          </State>
          <State name="StoppedBar: stopped, then answering again; the line above the grey page" full>
            <div className="g-stopped">
              <StoppedBar words={WORDS} show={{ stopped: true, back: false }} />
              <StoppedAsOf words={WORDS} show={{ stopped: true, answeredAt: new Date(2026, 10, 27, 19, 49) }} />
            </div>
            <div className="g-stopped">
              <StoppedBar words={WORDS} show={{ stopped: false, back: true }} />
            </div>
          </State>
          <State name="BusyLine (on the window's top edge)">
            <div className="g-busy-line">
              <BusyLine show={BUSY} />
            </div>
          </State>
          <State name="CopyLine">
            <CopyLine line={SESSION.copy?.line} />
          </State>
        </States>
      </Section>

      <Section id="pictures" name="Data pictures">
        <States>
          <State name="Roll">
            <Roll
              label="30 companies: 2 to act, 1 to push, 4 to verify, 2 to revive, 21 to hold"
              groups={[
                { kind: "act", word: "2 to act", ids: ["a1", "a2"] },
                { kind: "push", word: "1 to push", ids: ["p1"] },
                { kind: "find", word: "4 to verify", ids: ["f1", "f2", "f3", "f4"] },
                { kind: "last_call", word: "2 to revive", ids: ["l1", "l2"] },
                { kind: "rest", word: "21 to hold", ids: Array.from({ length: 21 }, (_, i) => `h${i}`) },
              ]}
              titles={{ a1: "ABC Corp · Move the verbal yes to a signature." }}
            />
          </State>
          <State name="BusyTrack">
            <BusyTrack steps={{ n: 3, of: 4 }} names={BUSY.names} />
          </State>
          <State name="Tenths (about 7 in 10), and small">
            <p className="g-row">
              <Tenths chance={{ n: 7, of: 10 }} />
              <Tenths chance={{ n: 3, of: 10 }} small />
            </p>
          </State>
          <State name="ThirtySquares">
            <ThirtySquares squares={{ signed: 4, yes: 1, other: 25, legend: ["signed", "said yes, not yet signed", "the other companies"] }} />
          </State>
          <State name="PaceLine">
            <p>
              <PaceLine pace={{ max: 600, ticks: [35, 80, 129, 166], at: 546 }} /> <span className="quiet">546 days from the first record; his sales took 166 days in the middle.</span>
            </p>
          </State>
        </States>
        <div className="g-wide">
          <p className="g-name">WeekMap</p>
          <WeekMap map={MAP} href={(id) => `/account/${id}`} />
        </div>
        <div className="g-wide">
          <p className="g-name">RecordTimeline</p>
          <RecordTimeline picture={TIMELINE} />
        </div>
        <div className="g-wide g-two">
          <div>
            <p className="g-name">StageHistory (in a ScrollRegion: a table that may scroll sideways)</p>
            <ScrollRegion name="StageHistory">
            <StageHistory
              head={["Stage", "Nov 11", "Nov 16", "Nov 23", "Nov 30"]}
              rows={[
                { label: "Discovery", counts: [3, 2, 2, 2], heights: [100, 67, 67, 67] },
                { label: "Proposal", counts: [2, 2, 3, 3], heights: [67, 67, 100, 100] },
                { label: "Verbal win", counts: [0, 0, 0, 1], heights: [0, 0, 0, 33] },
              ]}
              total={{ label: "All open", counts: [5, 4, 5, 6] }}
            />
            </ScrollRegion>
          </div>
          <div>
            <p className="g-name">WayTicks</p>
            <WayTicks ticks={{ max: 200, his: [{ label: "Discovery 35", day: 35 }, { label: "Proposal 80", day: 80 }, { label: "Verbal 129", day: 129 }, { label: "Signed 166", day: 166 }], practice: [{ day: 34 }, { day: 90 }, { day: 140 }, { day: 181 }] }} legend={{ his: "Daniel's middle days", practice: "the practice's" }} />
          </div>
        </div>
      </Section>
    </div>
    </BothContext.Provider>
  );
}
