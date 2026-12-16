// Development only: the parts of BRIEF8 (round two) in every state, drawn with the service's own answers
// (round2.fixtures.ts). A state a person makes with the mouse or the keyboard is drawn with the g-* classes of
// gallery.css, which copy the real rules. Neutral: the chosen look re-skins them by their classes.
import { useState } from "react";

import { Avatar, ChannelIcon, InfoTip, MoveChip, Who } from "../Chips";
import { CubeStrip } from "../CubeStrip";
import { Figure, NeedBand, StageStrip } from "../Figure";
import { Icon, type MarkKind } from "../Icons";
import { LineRow, Lines } from "../LineRow";
import { Tag } from "../Mark";
import { Seg } from "../Tabs";
import { SESSION } from "./fixtures";
import { Section, State, States } from "./parts";
import { COMPANIES, FIRST_NUMBERS, HEADINGS, HOLD, LABELS, NAMES, NUMBERS, PRIORITY, SECTIONS, STAGES, STRIPS } from "./round2.fixtures";

type Company = (typeof COMPANIES)[number];
const BY_ID = new Map(COMPANIES.map((company) => [company.id, company]));
function company(id: string): Company {
  const found = BY_ID.get(id);
  if (!found) throw new Error(`The gallery has no company ${id}`);
  return found;
}
const href = (id: string) => `/__gallery?company=${id}`;
const bandHref = (kind: MarkKind) => `#g2-band-${kind}`;
const LAST = STRIPS.length - 1;

/** One line in a list of its own, the way a band holds it. */
function One({ id, className, ...props }: { id: string; className?: string } & Partial<Parameters<typeof LineRow>[0]>) {
  const c = company(id);
  return (
    <ul className={className ? `lines ${className}` : "lines"}>
      <LineRow company={c} href={href(id)} openLabel={LABELS.open} openName={c.open_name} {...props} />
    </ul>
  );
}

export function RoundTwo() {
  const [week, setWeek] = useState(LAST);
  const [away, setAway] = useState(false);
  // the page's waiting state between two answers: the strip is taken off the page, then drawn again with the next date
  const redraw = () => {
    setAway(true);
    window.setTimeout(() => {
      setWeek((now) => (now + 1) % STRIPS.length);
      setAway(false);
    }, 400);
  };
  const abc = company("ACC-001");
  const hart = company("ACC-005");
  const drumlin = company("ACC-013");
  return (
    <>
      <Section id="r2-cubes" name="CubeStrip">
        <States>
          <State full name="the date chosen, with Python's strip: press another date and the cubes shuffle into their new places (none for less movement); a dot above each cube whose group changed since the date before">
            <div className="g-scroll">
              <Seg label={LABELS.date} options={STRIPS.map((one, i) => ({ key: String(i), label: one.review_short }))} chosen={String(week)} onChoose={(key) => setWeek(Number(key))} />
            </div>
            <div className="g-cubes" data-gallery="shuffle">
              {away ? <p className="g-away">(the page's waiting state)</p> : <CubeStrip strip={STRIPS[week].strip} movedLabel={LABELS.moved} names={NAMES} hrefFor={bandHref} memory="gallery" />}
            </div>
            <p className="g-row">
              <button type="button" className="btn btn-s" data-gallery="redraw" onClick={redraw}>
                Take the strip off, then draw the next date (memory)
              </button>
              <span className="g-name">
                A channel with no drawing keeps its word, wordless or not: <ChannelIcon channel="Letter" wordless />
              </span>
            </p>
          </State>
          <State full name="glyphs: each kind's mark inside its cubes; marks: the mark before each group's words">
            <div className="g-cubes">
              <CubeStrip strip={STRIPS[LAST].strip} movedLabel={LABELS.moved} names={NAMES} hrefFor={bandHref} glyphs marks />
            </div>
          </State>
          <State full name="the list's first date: no dot (moved is empty), and a kind with no company has no group">
            <div className="g-cubes">
              <CubeStrip strip={STRIPS[0].strip} movedLabel={LABELS.moved} names={NAMES} hrefFor={bandHref} />
            </div>
          </State>
        </States>
      </Section>

      <Section id="r2-stages" name="StageStrip">
        <States>
          {STAGES.map((one) => (
            <State full name={`${one.name}: ${one.state}`} key={one.id}>
              <StageStrip stages={one.stages} />
            </State>
          ))}
        </States>
      </Section>

      <Section id="r2-figures" name="Figure">
        <States>
          <State full name="Today's numbers (size l): n, n / of, short">
            <p className="g-row g-figs">
              {NUMBERS.map((one) => (
                <Figure key={one.key} n={one.n} of={one.of} short={one.short} />
              ))}
            </p>
          </State>
          <State name="the list's first date: changed is null, so it draws nothing">
            <p className="g-row g-figs">
              {FIRST_NUMBERS.map((one) => (
                <Figure key={one.key} n={one.n} of={one.of} short={one.short} />
              ))}
            </p>
          </State>
          <State name="xl, in the mark's colour, an ⓘ beside the label (named by Python's priority.title)">
            <Figure n={PRIORITY.n} short={PRIORITY.short} size="xl" tone="act" info={SESSION.always} infoLabel={PRIORITY.title} />
          </State>
          <State name="sizes m, l, xl">
            <p className="g-row g-figs">
              <Figure n={NUMBERS[0].n} of={NUMBERS[0].of} short={NUMBERS[0].short} size="m" />
              <Figure n={NUMBERS[0].n} of={NUMBERS[0].of} short={NUMBERS[0].short} size="l" />
              <Figure n={NUMBERS[0].n} of={NUMBERS[0].of} short={NUMBERS[0].short} size="xl" />
            </p>
          </State>
        </States>
      </Section>

      <Section id="r2-bands" name="NeedBand (a lane), holding LineRows">
        <p className="g-name">Act: the lead, then full steps with the person and the channel · Push: as a page draws it by default · Verify: short steps, the reason behind an ⓘ, Open as a chevron · Revive: the word Open · Hold: folded behind Python's summary</p>
        {SECTIONS.map((section) => (
          <NeedBand key={section.kind} kind={section.kind} word={section.heading} count={section.count} id={`g2-band-${section.kind}`} info={section.line}>
            <Lines>
              {section.ids.map((id, i) => {
                const c = company(id);
                const lead = section.kind === "act" && i === 0;
                const verify = section.kind === "find";
                return (
                  <LineRow
                    key={id}
                    company={c}
                    href={href(id)}
                    openLabel={lead ? c.open_label : LABELS.open}
                    openName={c.open_name}
                    lead={lead}
                    short={verify}
                    openAs={verify ? "chevron" : "button"}
                    whyIcon={verify ? "info" : "chev-down"}
                    parts={section.kind === "act" ? { move: true, who: true, role: true, channel: true } : { move: true }}
                  />
                );
              })}
            </Lines>
          </NeedBand>
        ))}
        <NeedBand kind="rest" word={HEADINGS.rest} id="g2-band-rest" fold={HOLD.summary}>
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
      </Section>

      <Section id="r2-lines" name="LineRow, every state">
        <States>
          <State name="closed: the reason folded (until Python sends a word, its button is named by the step)">
            <One id="ACC-045" />
          </State>
          <State name="open: the short reason, then the full one">
            <One id="ACC-045" defaultOpen />
          </State>
          <State name="short: step_short; the full step moves into the opened reason">
            <One id="ACC-021" short defaultOpen />
          </State>
          <State name="the stage moved (move): its chip under the name">
            <One id="ACC-013" />
          </State>
          <State full name="lead: larger, its Open the one solid button (open_label), with the person and the channel">
            <One id="ACC-001" lead openLabel={abc.open_label} parts={{ move: true, who: true, channel: true }} />
          </State>
          <State name="changed by the person's last action: the violet wash">
            <One id="ACC-013" changed />
          </State>
          <State name="a role at the firm: no initials (a drawn person); Internal">
            <One id="ACC-005" parts={{ who: true, channel: true }} />
          </State>
          <State name="through a cover: the owner's name">
            <ul className="lines">
              <LineRow company={{ ...drumlin, owner: "(Daniel Reyes)" }} href={href(drumlin.id)} openLabel={LABELS.open} openName={drumlin.open_name} />
            </ul>
          </State>
          <State name="Open as a chevron (its word is its name), the reason behind an ⓘ">
            <One id="ACC-061" short openAs="chevron" whyIcon="info" />
          </State>
          <State name="more in the opened reason: the person (Who); aside: what the page adds at the end">
            <One id="ACC-073" defaultOpen aside={<Tag>{company("ACC-073").since}</Tag>} more={<Who who={company("ACC-073").who ?? ""} role={company("ACC-073").role} initials={company("ACC-073").initials} channel={company("ACC-073").channel} />} />
          </State>
          <State name="nothing to explain: no reason button">
            <ul className="lines">
              <LineRow company={{ id: hart.id, name: hart.name, kind: hart.kind, step: hart.step }} href={href(hart.id)} openLabel={LABELS.open} openName={hart.open_name} />
            </ul>
          </State>
          <State name="hover (the whole line opens the company)">
            <One id="ACC-077" className="g-line-hover" />
          </State>
          <State name="the focus on its Open (j / k walk the lines)">
            <One id="ACC-077" className="g-line-focus" />
          </State>
          <State name="came back from it (the ring for 1.2 s)">
            <One id="ACC-069" className="g-line-back" />
          </State>
        </States>
      </Section>

      <Section id="r2-chips" name="Avatar, ChannelIcon, MoveChip, Who, InfoTip">
        <States>
          <State name="Avatar: s, m, l; no initials (a role at the firm)">
            <p className="g-row">
              <Avatar initials={abc.initials} name={abc.who} size="s" />
              <Avatar initials={abc.initials} name={abc.who} />
              <Avatar initials={abc.initials} name={abc.who} size="l" />
              <Avatar name={hart.who} />
            </p>
          </State>
          <State name="ChannelIcon: with its word; wordless (the word is its name and its title)">
            <p className="g-row">
              {["Email", "Meeting", "Call", "Internal"].map((channel) => (
                <ChannelIcon key={channel} channel={channel} />
              ))}
            </p>
            <p className="g-row">
              {["Email", "Meeting", "Call", "Internal"].map((channel) => (
                <ChannelIcon key={channel} channel={channel} wordless />
              ))}
            </p>
          </State>
          <State name="MoveChip: Python's move {from, to}">
            <p className="g-row">
              <MoveChip move={abc.move} />
              <MoveChip move={drumlin.move} />
            </p>
          </State>
          <State name="Who: initials, name, role, channel; a role at the firm">
            <p className="g-row">
              <Who who={abc.who ?? ""} role={abc.role} initials={abc.initials} channel={abc.channel} />
            </p>
            <p className="g-row">
              <Who who={hart.who ?? ""} role={hart.role} initials={hart.initials} channel={hart.channel} />
            </p>
          </State>
          <State name="InfoTip: closed; hover; focus">
            <p className="g-row">
              <InfoTip label={HEADINGS.act}>{SECTIONS[0].line}</InfoTip>
              <span className="info-tip">
                <button type="button" className="info-button g-info-hover" aria-label={HEADINGS.push} aria-expanded="false">
                  <Icon name="info" />
                </button>
              </span>
              <span className="info-tip">
                <button type="button" className="info-button g-focus" aria-label={HEADINGS.find} aria-expanded="false">
                  <Icon name="info" />
                </button>
              </span>
            </p>
          </State>
          <State name="InfoTip: open (Escape, a press elsewhere or the focus leaving closes it)">
            <p className="g-row g-tip-room">
              <span>{PRIORITY.short}</span>
              <InfoTip label={PRIORITY.title} defaultOpen>
                {SESSION.always}
              </InfoTip>
            </p>
          </State>
          <State full name="InfoTip at the right edge: the note opens on the side where it fits">
            <p className="g-row g-tip-room g-tip-end">
              <span>{PRIORITY.short}</span>
              <InfoTip label={PRIORITY.title} defaultOpen>
                {SESSION.always}
              </InfoTip>
            </p>
          </State>
        </States>
      </Section>
    </>
  );
}
