// Development only: look B, "Command deck", at a glance. First the two pages the owner chose from (Today and a
// company's page), built here from the shared parts with the service's saved answers, so they can be set beside B's
// pictures. Then the tokens, and each new part with its props.
import { useState } from "react";

import { Actions } from "../Actions";
import { StateLine } from "../Band";
import { Button } from "../Button";
import { InfoTip, Who } from "../Chips";
import { CubeStrip } from "../CubeStrip";
import { DateStep, Deck, Kick, Pane, Pill, StepCard, Tile } from "../Deck";
import { Drawer } from "../Drawer";
import { Figure, NeedBand, OddsLine, StageStrip } from "../Figure";
import { Fold } from "../Fold";
import { Icon, IconOf, type MarkKind } from "../Icons";
import { LINE_PARTS, LineRow, Lines } from "../LineRow";
import { Mark, MarkWord, Tag } from "../Mark";
import { Tenths } from "../pictures/Small";
import { Pulse } from "../Pulse";
import { Tabs } from "../Tabs";
import { B_LABELS, CALL_SHEET, DAY_FIGURES, NEW_RECORDS, PROOF_TABS, PULSE, RAISED } from "./b.fixtures";
import { SESSION } from "./fixtures";
import { Section, State, States, useTwin } from "./parts";
import { COMPANIES, HEADINGS, HOLD, LABELS, NAMES, NEXT, PRIORITY, SECTIONS, STAGES, STRIPS } from "./round2.fixtures";

const BY_ID = new Map(COMPANIES.map((company) => [company.id, { ...company, pulse: PULSE[company.id] ?? null }]));
const company = (id: string) => BY_ID.get(id)!;
const href = (id: string) => `/__gallery?company=${id}`;
const LAST = STRIPS.length - 1;
const NEED_WORD: Record<string, string> = { act: "Act", push: "Push", find: "Verify", last_call: "Revive", rest: "Hold" };

/** Today's strip as b-python will send it: each group's count and one word beside its words. */
function stripOf(index: number) {
  const strip = STRIPS[index].strip;
  return { ...strip, groups: strip.groups.map((group) => ({ ...group, n: group.ids.length, heading: NEED_WORD[group.kind] ?? group.word })) };
}

/** Today as look B drew it (shots4/dir-b/SHOW-today.png): the deck, then a lane for each need. */
export function TodayLook() {
  const twin = useTwin();
  const [week, setWeek] = useState(LAST);
  const [records, setRecords] = useState(false);
  const band = (kind: MarkKind) => `g-lane${twin}-${kind}`;
  return (
    <div className="g-page">
      <Deck
        label={STRIPS[week].strip.label}
        top={<DateStep label={LABELS.date} date={STRIPS[week].review_short} at={week} of={STRIPS.length} before={{ name: LABELS.before, disabled: week === 0, onPress: () => setWeek(week - 1) }} after={{ name: LABELS.after, disabled: week === LAST, onPress: () => setWeek(week + 1) }} />}
        end={<Button icon={<Icon name="up" />} label={B_LABELS.package_short} local />}
        hero={<Figure n={DAY_FIGURES.need.n} of={DAY_FIGURES.need.of} short={DAY_FIGURES.need.short} size="xl" />}
        figures={
          <>
            <Figure n={DAY_FIGURES.changed.n} short={DAY_FIGURES.changed.short} tone="changed" icon={<Mark kind="changed" />} />
            <button type="button" onClick={() => setRecords(true)}>
              <Figure n={DAY_FIGURES.records.n} short={DAY_FIGURES.records.short} after={<Icon name="chev-right" />} />
            </button>
          </>
        }
      >
        <CubeStrip strip={stripOf(week)} movedLabel={LABELS.moved} names={NAMES} hrefFor={(kind) => `#${band(kind)}`} companyHref={href} memory={`gallery-look${twin}`} />
      </Deck>
      <div className="g-queue">
        {SECTIONS.map((section, at) => (
          <NeedBand
            key={section.kind}
            kind={section.kind}
            word={section.heading}
            id={band(section.kind)}
            info={section.line}
            aside={
              at === 0 ? (
                <>
                  {B_LABELS.quiet}
                  <InfoTip label={B_LABELS.quiet} align="end">
                    {B_LABELS.quiet_info}
                  </InfoTip>
                </>
              ) : undefined
            }
          >
            <Lines>
              {section.ids.map((id, index) => {
                const c = company(id);
                const lead = section.kind === "act" && index === 0;
                return <LineRow key={id} company={c} href={href(id)} openLabel={LABELS.open} openName={c.open_name} lead={lead} openAs="chevron" parts={LINE_PARTS} quietLabel={B_LABELS.quiet_label} />;
              })}
            </Lines>
          </NeedBand>
        ))}
        <NeedBand kind="rest" word={HEADINGS.rest} id={band("rest")} fold={HOLD.summary}>
          {HOLD.groups.map((group) => (
            <div className="g-hold" key={group.step}>
              <p>{group.step}</p>
              <ul>
                {group.companies.map((one) => (
                  <li key={one.id}>{one.name}</li>
                ))}
              </ul>
            </div>
          ))}
        </NeedBand>
      </div>
      <div className="g-foot-row">
        <InfoTip label={B_LABELS.where} text={B_LABELS.where} up>
          {SESSION.always}
        </InfoTip>
        <Button icon={<Icon name="down" />} label={B_LABELS.record} local />
        <Button icon={<Icon name="redo" />} label={B_LABELS.start_again} local />
      </div>
      <Drawer title={B_LABELS.records_title} sub={B_LABELS.records_sub} icon={<Icon name="sheet" />} open={records} onClose={() => setRecords(false)} closeLabel={LABELS.close} foot={<><Icon name="info" />{B_LABELS.where}</>}>
        {NEW_RECORDS.map((one) => (
          <Tile key={one.id} kind={one.kind} head={one.name} aside={one.word}>
            <ul className="tile-rows">
              {one.rows.map((row, index) => (
                <li key={index}>
                  <IconOf name={row.icon} />
                  <span className="tile-when">{row.when}</span>
                  <b>{row.what}</b>
                  <span className="tile-role">{row.role}</span>
                  <Icon name="chev-down" />
                </li>
              ))}
            </ul>
          </Tile>
        ))}
        <Fold summary={B_LABELS.earlier} quiet>
          <p className="quiet">November 23, 2026 · 4 records about 4 companies</p>
        </Fold>
      </Drawer>
    </div>
  );
}

/** The call sheet in a drawer (shots4/dir-b/company-1440.png): tiles, kickers, pills and a tone's word. */
function CallSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const abc = company("ACC-001");
  return (
    <Drawer title={B_LABELS.call_sheet} icon={<Icon name="sheet" />} open={open} onClose={onClose} closeLabel={LABELS.close} foot={<><Icon name="info" />{B_LABELS.rules_short}</>}>
      <div className="btn-row">
        <Button kind="primary" size="l" icon={<Icon name="down" />} label={B_LABELS.download} local />
        <Button size="l" icon={<Icon name="print" />} label={B_LABELS.print} local />
      </div>
      <p className="g-meta">
        <span>
          {B_LABELS.prepared} <b>{SESSION.person.name}</b>
        </span>
        <span>{B_LABELS.as_of}</span>
      </p>
      <Pane kind="act" className="g-cs-step">
        <p className="kick" data-kind="act">
          <MarkWord kind="act">{NEED_WORD.act}</MarkWord>
        </p>
        <p className="h3">{abc.step}</p>
        <Who who={abc.who ?? ""} role={abc.role} initials={abc.initials} channel={abc.channel} />
      </Pane>
      <div className="g-stack">
        <Kick icon={<Icon name="info" />}>{B_LABELS.to_confirm}</Kick>
        <ol className="asks">
          {CALL_SHEET.questions.map((question) => (
            <li key={question}>{question}</li>
          ))}
        </ol>
        <InfoTip label={`${CALL_SHEET.note.n} ${CALL_SHEET.note.word}`} text={`${CALL_SHEET.note.n} ${CALL_SHEET.note.word}`}>
          {CALL_SHEET.note.line}
        </InfoTip>
      </div>
      <div className="g-stack">
        <Kick icon={<Icon name="quote" />}>{B_LABELS.the_records}</Kick>
        {CALL_SHEET.records.map((record) => (
          <Tile key={record.source} pad>
            <p className="tile-line">
              {record.when} <Tag>{record.source}</Tag>
            </p>
            <q className="quote">{record.quote}</q>
          </Tile>
        ))}
      </div>
      <div className="g-stack">
        <Kick icon={<Icon name="people" />} n={CALL_SHEET.deciders.length}>
          {B_LABELS.deciders}
        </Kick>
        <ul className="pills">
          {CALL_SHEET.deciders.map((person) => (
            <Pill key={person.name} name={person.name} role={person.role} initials={person.initials} />
          ))}
        </ul>
      </div>
      <div className="g-stack">
        <Kick icon={<Icon name="mail" />}>{B_LABELS.messages}</Kick>
        {CALL_SHEET.messages.map((message) => (
          <div className="g-msg" key={message.when}>
            <p className="g-msg-head">
              <span>{message.when}</span>
              <span>{message.who}</span>
              <span className="tone-word" data-tone={message.key}>
                {message.tone}
              </span>
            </p>
            <p>{message.parts.map(([words, kind], index) => (kind ? <mark key={index}>{words}</mark> : words))}</p>
          </div>
        ))}
      </div>
    </Drawer>
  );
}

/** A company's page as look B drew it (shots4/dir-b/SHOW-abc.png, forecast-1440.png). */
export function CompanyLook() {
  const twin = useTwin();
  const abc = company("ACC-001");
  const [open, setOpen] = useState<string | null>(null);
  const [tab, setTab] = useState("forecast");
  const key = (name: string) => `${name}${twin}`;
  return (
    <div className="g-page g-page-company">
      <div className="g-sub">
        <a className="g-back-link" href="/__gallery">
          <Icon name="back" />
          {B_LABELS.back}
        </a>
        <DateStep label={LABELS.date} date={B_LABELS.review_short} before={{ name: LABELS.before }} after={{ name: LABELS.after, disabled: true }} />
      </div>
      <div className="g-title">
        <p className="title-xl">{abc.name}</p>
        <StateLine items={[{ text: "Progressing", icon: "trend-up", tone: "good" }, { text: "High confidence", icon: "confidence-3" }]} />
      </div>
      <StageStrip stages={STAGES[0].stages} label="Stage" />
      <StepCard
        kind="act"
        word={NEED_WORD.act}
        label={NEXT.label}
        step={NEXT.step}
        reason={
          <>
            <b>Verbal yes</b> · Nov 27, 2026 · no warning since
          </>
        }
        who={<Who who={NEXT.who} role={NEXT.role} initials={NEXT.initials} channel={NEXT.channel} size="m" />}
        actions={
          <Actions
            actions={[
              { key: key("b-call"), label: "Prepare the call", icon: <Icon name="sheet" /> },
              { key: key("b-ask"), label: "Ask AI", icon: <Icon name="spark" className="ai" /> },
              { key: key("b-write"), label: "Write back", icon: <Icon name="pen" /> },
            ]}
            open={null}
            onOpen={setOpen}
          />
        }
        rail={
          <>
            <Pulse size="l" points={abc.pulse} quiet={abc.quiet} axis={B_LABELS.axis} />
            <Figure n={PRIORITY.n} short={PRIORITY.short} size="m" />
            <Figure n={abc.quiet} short={B_LABELS.quiet_label} size="m" />
          </>
        }
      />
      <Fold bar summary={B_LABELS.proof} icon={<Icon name="sheet" />} count={B_LABELS.proof_count} className="g-proof">
        <Tabs label={B_LABELS.proof} tabs={PROOF_TABS.map((one) => ({ key: one.key, name: one.name, icon: <IconOf name={one.icon} /> }))} chosen={tab} onChoose={setTab}>
          {tab === "forecast" ? (
            <div className="g-forecast">
              <div className="g-forecast-left">
                <Tag inferred size="l" icon={<Icon name="info" />}>
                  {B_LABELS.forecast_tag}
                </Tag>
                <Tenths chance={{ n: 7, of: 10 }} />
                <OddsLine text={B_LABELS.forecast_words} n={7} />
                <p className="g-by">
                  {B_LABELS.forecast_by[0]} <b>{B_LABELS.forecast_by[1]}</b>
                </p>
              </div>
              <div className="g-forecast-right">
                <Kick icon={<Icon name="trend-up" />}>{B_LABELS.raised_by}</Kick>
                {RAISED.map((line) => (
                  <Tile key={line} className="tile-l">
                    <span className="tile-glyph" aria-hidden="true">
                      ▲
                    </span>
                    {line}
                  </Tile>
                ))}
                <Button icon={<Icon name="info" />} label={B_LABELS.how_made} local />
              </div>
            </div>
          ) : (
            <p className="sentence pane-pad">The panel of the chosen tab ({tab}).</p>
          )}
        </Tabs>
      </Fold>
      <CallSheet open={open === key("b-call")} onClose={() => setOpen(null)} />
    </div>
  );
}

const SWATCHES: [string, string][] = [
  ["--bg", "the canvas"],
  ["--bg-2", "a panel"],
  ["--bg-3", "a raised or inset place"],
  ["--bg-4", "a chip, a control"],
  ["--field", "a field you type in"],
  ["--header", "the header (dark in both)"],
  ["--text", "words"],
  ["--text-2", "second voice"],
  ["--text-3", "the quietest words"],
  ["--hair", "a hairline"],
  ["--hair-2", "a control's edge"],
  ["--edge", "a field's edge (3:1)"],
  ["--accent", "the one bright thing"],
  ["--accent-wash", "chosen, done"],
  ["--good", "done"],
  ["--warn", "to look at"],
  ["--bad", "a problem"],
  ["--need-changed", "a change"],
];
const NEEDS: [MarkKind, string][] = [
  ["act", "Act"],
  ["push", "Push"],
  ["find", "Verify"],
  ["last_call", "Revive"],
  ["rest", "Hold"],
  ["changed", "Changed"],
];
const TYPE: [string, string, string][] = [
  ["--f-hero · 88/300", "var(--w-light) var(--f-hero)/0.9 var(--sans)", "9/30"],
  ["--f-lead · 68/600", "var(--w-strong) var(--f-lead)/1.02 var(--sans)", "Move the verbal yes"],
  ["--f-title · 58/700", "var(--w-heavy) var(--f-title)/1 var(--sans)", "ABC Corp"],
  ["--f-fig · 52/300", "var(--w-light) var(--f-fig)/1 var(--sans)", "94"],
  ["--f-h1 · 40/700", "var(--w-heavy) var(--f-h1)/1.05 var(--sans)", "For the partners"],
  ["--f-h2 · 28/700", "var(--w-heavy) var(--f-h2)/1.15 var(--sans)", "A second headline"],
  ["--f-spot · 27/600", "var(--w-strong) var(--f-spot)/1.15 var(--sans)", "Move the verbal yes to a signature."],
  ["--f-h3 · 22/700", "var(--w-heavy) var(--f-h3)/1.2 var(--sans)", "New records"],
  ["--f-row-act · 20/600", "var(--w-strong) var(--f-row-act)/1.3 var(--sans)", "Follow up on the proposal."],
  ["--f-row · 18/500", "var(--w-medium) var(--f-row)/1.3 var(--sans)", "Keep discovery moving toward a proposal."],
  ["--f-name · 17/600", "var(--w-strong) var(--f-name)/1.25 var(--sans)", "South Line Bank"],
  ["--f-body · 16/400", "var(--w-regular) var(--f-body)/1.5 var(--sans)", "A sentence a person reads."],
  ["--f-ui · 15/600", "var(--w-strong) var(--f-ui)/1.2 var(--sans)", "Add Week 4"],
  ["--f-small · 14/700 caps", "var(--w-heavy) var(--f-small)/1.2 var(--sans)", "ACT"],
  ["--f-micro · 13/400", "var(--w-regular) var(--f-micro)/1.35 var(--sans)", "26 weeks"],
];

/** The tokens of look B: the grounds, the words, the needs (a mark, a word, a lane's wash), the type scale. */
function Tokens() {
  return (
    <>
      <ul className="g-swatches">
        {SWATCHES.map(([name, what]) => (
          <li key={name}>
            <i style={{ background: `var(${name})` }} />
            <span>{what}</span>
            <code>{name}</code>
          </li>
        ))}
      </ul>
      <ul className="g-needs">
        {NEEDS.map(([kind, word]) => (
          <li key={kind} data-kind={kind}>
            <MarkWord kind={kind}>{word}</MarkWord>
            <span className="g-cube" aria-hidden="true" />
            <code>
              data-kind="{kind}" · --need-{kind.replace("_", "-")} · -ink
            </code>
          </li>
        ))}
      </ul>
      <dl className="g-type">
        {TYPE.map(([name, font, sample]) => (
          <div key={name}>
            <dt>
              <code>{name}</code>
            </dt>
            <dd style={{ font, textTransform: name.includes("caps") ? "uppercase" : undefined, letterSpacing: name.includes("caps") ? "var(--track-caps)" : undefined }}>{sample}</dd>
          </div>
        ))}
      </dl>
    </>
  );
}

/** The parts that came with look B, each in its states. */
function NewParts() {
  const [drawer, setDrawer] = useState(false);
  const abc = company("ACC-001");
  const hart = company("ACC-005");
  const gate = company("ACC-073");
  return (
    <>
      <Section id="b-pulse" name="Pulse: the heartbeat line" props={`<Pulse points={company.pulse} quiet={company.quiet} />            // 130 x 30, in a line; its colour is the lane's
<Pulse size="l" points={…} quiet={…} axis={["26 weeks", "now"]} kind="act" />   // as wide as its place, 58 px tall
points: [daysBefore, records, restarts?][] · null draws nothing · [] is a flat line`}>
        <States>
          <State name="s: records as spikes (1, 2, 3 or more), the quiet stretch in the need's colour">
            <p className="g-row">
              <span data-kind="act">
                <Pulse points={abc.pulse} quiet={abc.quiet} />
              </span>
              <span data-kind="push">
                <Pulse points={PULSE["ACC-021"]} quiet={18} />
              </span>
              <span data-kind="find">
                <Pulse points={PULSE["ACC-077"]} quiet={31} />
              </span>
            </p>
          </State>
          <State name="a record that did not restart the quiet clock is a dot; flat is quiet (Revive)">
            <p className="g-row">
              <span data-kind="find">
                <Pulse points={hart.pulse} quiet={hart.quiet} />
              </span>
              <span data-kind="last_call">
                <Pulse points={gate.pulse} quiet={gate.quiet} />
              </span>
            </p>
          </State>
          <State name="no quiet number: no coloured stretch; kind given on the line itself">
            <p className="g-row">
              <Pulse points={abc.pulse} kind="act" />
              <Pulse points={[]} quiet={0} kind="rest" />
            </p>
          </State>
          <State full name='size="l": the company&apos;s rail, with Python&apos;s words at its two ends'>
            <Pulse size="l" points={abc.pulse} quiet={abc.quiet} axis={B_LABELS.axis} kind="act" />
          </State>
        </States>
      </Section>

      <Section id="b-deck" name="Pane, Deck, DateStep, Tile, Pill, Kick" props={`<Pane kind="act">…</Pane>   <Deck label top end hero figures>{cubes}</Deck>
<DateStep label="Review date" date="Nov 30, 2026" before={{ name, onPress, disabled }} after={…} at={3} of={4} />
<Tile kind="act" head="ABC Corp" aside="Act"><ul className="tile-rows">…</ul></Tile>   <Pill name role initials />   <Kick icon n>To confirm</Kick>`}>
        <States>
          <State name="Pane: plain; with a need (its wash and band)">
            <Pane>
              <p className="sentence">A pane lies on the canvas: a hairline and a soft shadow.</p>
            </Pane>
            <Pane kind="find">
              <p className="sentence">With a need: washed from the left, its band on the edge.</p>
            </Pane>
          </State>
          <State name="DateStep: both ways; the newest date (no way on); the dashes">
            <div className="g-row">
              <DateStep label="Review date" date="Nov 23, 2026" at={2} of={4} before={{ name: LABELS.before }} after={{ name: LABELS.after }} />
            </div>
            <div className="g-row">
              <DateStep label="Review date (the newest)" date="Nov 30, 2026" at={3} of={4} before={{ name: LABELS.before }} after={{ name: LABELS.after, disabled: true }} />
            </div>
          </State>
          <State name="Tile with a need; Tile of plain words; Kick; pills">
            <Tile kind="find" head="Drumlin Foods" aside="Verify">
              <ul className="tile-rows">
                <li>
                  <Icon name="meeting" />
                  <span className="tile-when">Nov 24</span>
                  <b>Meeting</b>
                  <span className="tile-role">CFO</span>
                  <Icon name="chev-down" />
                </li>
              </ul>
            </Tile>
            <Kick icon={<Icon name="people" />} n={2}>
              Decision makers
            </Kick>
            <ul className="pills">
              <Pill name="Elena Voss" role="CFO" initials="EV" />
              <Pill name="Jordan Hale" role="General Counsel" initials="JH" />
            </ul>
          </State>
        </States>
      </Section>

      <Section id="b-drawer" name="Drawer" props={`<Drawer title="New records" sub="Nov 30 · 3 companies" icon={<Icon name="sheet" />} open={open} onClose={…} closeLabel={words.close} foot={…}>…</Drawer>
// slides in under the header, the page under it inert; the focus on Close, Tab goes round, Escape closes; no showModal`}>
        <States>
          <State name="press to open (also: “6 new records” on the deck above, and “Prepare the call” on the step card)">
            <p className="g-row">
              <Button label="Open a drawer" onPress={() => setDrawer(true)} local />
            </p>
            <Drawer title="A drawer" sub="one press away" icon={<Icon name="sheet" />} open={drawer} onClose={() => setDrawer(false)} closeLabel={LABELS.close} foot={<><Icon name="info" />Its foot is always on screen.</>}>
              <p className="sentence">Its body scrolls by itself. The page under it cannot be pressed or reached with Tab while it is open.</p>
              <div className="btn-row">
                <Button kind="primary" label="The one bright button" local />
                <Button label="Another" local />
              </div>
            </Drawer>
          </State>
        </States>
      </Section>

      <Section id="b-forecast" name="Tenths and OddsLine (the forecast's “7 in 10”), Fold as a bar" props={`<Tenths chance={{ n: 7, of: 10 }} />   <Tenths chance={…} small />
<OddsLine text="About 7 in 10" n={7} />        // Python's words, their number set as the figure
<Fold bar summary="Background and proof" icon={<Icon name="sheet" />} count={11}>…</Fold>`}>
        <States>
          <State name="Tenths: 7 of 10 lit; small">
            <Tenths chance={{ n: 7, of: 10 }} />
            <p className="g-row">
              <Tenths chance={{ n: 3, of: 10 }} small /> <span className="quiet">in a line of words</span>
            </p>
          </State>
          <State name="OddsLine: the number found in Python's words; a number that is not in them">
            <OddsLine text="About 7 in 10" n={7} />
            <OddsLine text="Too little history to say" n={null} />
          </State>
          <State full name="Fold bar: closed, with its count; open">
            <Fold bar summary={B_LABELS.proof} icon={<Icon name="sheet" />} count={B_LABELS.proof_count}>
              <p className="sentence">What was folded.</p>
            </Fold>
            <Fold bar summary="Where this comes from" defaultOpen>
              <p className="sentence">{SESSION.always}</p>
            </Fold>
          </State>
        </States>
      </Section>
    </>
  );
}

/** The top of the gallery: the pages as look B drew them, the tokens, and the parts that came with the look. */
export function Look() {
  return (
    <>
      <Section id="look-today" name="Look B · Today (beside shots4/dir-b/SHOW-today.png)">
        <TodayLook />
      </Section>
      <Section id="look-company" name="Look B · a company's page (beside SHOW-abc.png, forecast-1440.png, company-1440.png)">
        <CompanyLook />
      </Section>
      <Section id="tokens" name="Tokens (styles/tokens.css)" props={`background: var(--bg-2); color: var(--text); border: var(--line) solid var(--hair); border-radius: var(--r-panel); box-shadow: var(--shadow);
<li data-kind="act"> → color: var(--ci);  background: var(--c);  wash: var(--c-tint);  glow: var(--c-glow)   (0 in the light twin)`}>
        <Tokens />
      </Section>
      <NewParts />
    </>
  );
}
