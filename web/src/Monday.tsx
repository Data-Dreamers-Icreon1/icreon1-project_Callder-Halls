import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router";

import { companyPath } from "./Account";
import { AddFiles, PackageControl, Screening, useAddData } from "./AddData";
import { get } from "./api";
import { type Company, type MondayPage, type Said, shown, type WentBack, type Week, type WeekShown } from "./types/today";
import { CubeStrip, DateStep, Deck, Figure, Icon, InfoTip, LINE_PARTS, type LineCompany, LineRow, LinkButton, Lines, Mark, NeedBand, Pane, Said as SaidLine, useWords, Waiting } from "./ui";
import { Cover } from "./ui/CoverBar";
import { ReadAiBox, RecordOfWhatWasDone, SaidNote, StartAgain, WentBackNote, WhatChanged } from "./WeekData";

/** Today in look B, "Command deck" (November 30, 2026). Every word, count, group and order on it comes from the
    service (dashboard/views/monday.py); this draws it. Top to bottom: what the last press said; the deck (the review
    date, the briefing's sentence, the week's data package, the 9/30 that need the person, the 30 cubes, and the two
    figures that open what changed); a lane for each need with one line a company; Hold, folded; the foot (where this
    comes from, Add new data, the handover sheet, the record of what was done, Start again). */
export function Monday() {
  const { words } = useWords();
  const page = useQuery({ queryKey: ["monday"], queryFn: () => get<MondayPage>("/api/monday") });
  if (page.isPending) return <Waiting say={words?.reading_today} shape="today" />;
  if (page.isError) {
    return (
      <div role="alert">
        <SaidLine tone="problem" quiet>
          <p>{page.error.message}</p>
        </SaidLine>
      </div>
    );
  }
  if (!page.data.weeks.length) return <h1 className="today-sentence">{page.data.greeting}</h1>;
  return <MondayView page={page.data} />;
}

/** Which of the deck's two parts the drawer "What changed, day by day" opens at. */
type DrawerPart = "changed" | "records";

function MondayView({ page }: { page: MondayPage }) {
  const { weeks, labels } = page;
  const [at, setAt] = useState(weeks.length - 1);
  const [said, setSaid] = useState<Said | null>(null);
  const [gone, setGone] = useState<WentBack | null>(null);
  const [drawer, setDrawer] = useState<DrawerPart | null>(null);
  const week = weeks[Math.min(at, weeks.length - 1)];
  const newest = weeks[weeks.length - 1].review;
  const onSaid = (next: Said) => {
    setGone(null);
    setSaid(next);
  };
  const add = useAddData(page.today, onSaid);

  // when a data package moves the review date on (or Start again moves it back), the page shows the newest date
  useEffect(() => {
    setAt(weeks.length - 1);
    setDrawer(null);
  }, [newest, weeks.length]);

  // the review dates: the arrows only (Enter or Space on them); no key changes the date (a clicker sends the arrows)
  const date = (
    <DateStep
      label={labels.date ?? week.review_words}
      date={week.review_short ?? week.short}
      at={at}
      of={weeks.length}
      before={{ name: labels.before, disabled: at === 0, onPress: () => setAt(Math.max(0, at - 1)) }}
      after={{ name: labels.after, disabled: at === weeks.length - 1, onPress: () => setAt(Math.min(weeks.length - 1, at + 1)) }}
    />
  );
  // the note after adding already says the date moved; the deck says it when no note is showing
  const moved = page.today?.moved && !said?.after.includes(page.today.moved) && at === weeks.length - 1 ? page.today.moved : "";

  // what the last press said, over the deck
  const notes = (
    <>
      {said && <SaidNote said={said} />}
      {gone && <WentBackNote gone={gone} />}
      {add.problem && (
        <div role="alert">
          <SaidLine tone="problem" quiet>
            <p>{add.problem}</p>
          </SaidLine>
        </div>
      )}
      {page.read_ai && page.read_ai.count > 0 && <ReadAiBox box={page.read_ai} onSaid={onSaid} />}
    </>
  );

  const foot = (
    <Foot
      week={week}
      page={page}
      add={add}
      onGone={(next) => {
        setSaid(null);
        setGone(next);
        window.scrollTo({ top: 0 });
      }}
    />
  );

  if (!shown(week)) {
    return (
      <div className="today">
        {notes}
        <Deck label={week.review_words} top={<DeckTop date={date} title={page.greeting} moved={moved} />} end={<PackageControl add={add} />}>
          <p className="today-empty">{week.empty}</p>
        </Deck>
        {foot}
      </div>
    );
  }
  // what the person's last press changed, marked in violet on the newest date (Python's `marks`)
  const marked = new Set(at === weeks.length - 1 ? (said?.marks?.companies ?? []) : []);
  return (
    <div className="today">
      <Cover lines={week.cover} note={week.cover_note} links={week.cover_links} list />
      {notes}
      <WeekDeck page={page} week={week} date={date} moved={moved} end={<PackageControl add={add} />} onDrawer={setDrawer} />
      <Lanes page={page} week={week} weeks={weeks} at={at} marked={marked} onWeek={setAt} />
      {foot}
      <WhatChanged week={week} page={page} part={drawer} onClose={() => setDrawer(null)} />
    </div>
  );
}

/** The deck's first line: the review date, then the briefing's sentence (the page's one main heading) and, under
    it, the line that says the review date moved. The week's data package stands at the right (`Deck`'s `end`). */
function DeckTop({ date, title, moved }: { date: ReactNode; title: string; moved: string }) {
  return (
    <>
      {date}
      <div className="today-title">
        <h1 className="today-sentence">{title}</h1>
        {moved && <p className="today-moved">{moved}</p>}
      </div>
    </>
  );
}

/** The deck: the date and the sentence, 9/30 that need the person, the 30 cubes (they shuffle when a week is added; a
    violet dot over a cube whose need changed), and the two figures that open "What changed, day by day". */
function WeekDeck({ page, week, date, moved, end, onDrawer }: { page: MondayPage; week: WeekShown; date: ReactNode; moved: string; end: ReactNode; onDrawer: (part: DrawerPart) => void }) {
  const names = useMemo(() => Object.fromEntries(week.companies.map((company) => [company.id, company.name])), [week]);
  const figure = (key: string) => week.numbers?.find((one) => one.key === key);
  const need = figure("need");
  const changed = figure("changed");
  const day = week.days.days[0];
  // the groups' words as Python wrote them ("1 to act"): the script's lines; the count and the one word are not drawn apart
  const strip = { ...week.strip, groups: week.strip.groups.map(({ kind, word, ids }) => ({ kind, word, ids })) };
  return (
    <Deck
      label={week.review_words}
      top={<DeckTop date={date} title={week.sentence} moved={moved} />}
      end={end}
      hero={need && <Figure n={need.n} of={need.of} short={need.short} size="xl" />}
      figures={
        (changed?.n !== null && changed?.n !== undefined && week.changed) || day ? (
          <>
            {changed && changed.n !== null && week.changed && (
              <button type="button" className="today-figure" onClick={() => onDrawer("changed")} aria-haspopup="dialog">
                <Figure n={changed.n} short={changed.short} tone="changed" icon={<Mark kind="changed" />} />
              </button>
            )}
            {day && day.n !== undefined && (
              <button type="button" className="today-figure" onClick={() => onDrawer("records")} aria-haspopup="dialog">
                <Figure n={day.n} short={day.short ?? day.count} after={<Icon name="chev-right" />} />
              </button>
            )}
          </>
        ) : undefined
      }
    >
      <CubeStrip strip={strip} movedLabel={page.labels.moved ?? ""} names={names} companyHref={(id) => companyPath(id, week.review)} memory="today" />
    </Deck>
  );
}

/** A company as the shared line draws it: Today's answer as it is. */
function lineOf(company: Company): LineCompany {
  return { ...company, pulse: company.pulse ?? null };
}

interface LanesProps {
  page: MondayPage;
  week: WeekShown;
  weeks: Week[];
  at: number;
  marked: Set<string>;
  onWeek: (index: number) => void;
}

/** A lane for each need (Act, Push, Verify, Revive), one line a company, the next step the brightest thing; the
    reason opens on a press. Hold is folded. The skip link lands here (#band-first). */
function Lanes({ page, week, weeks, at, marked, onWeek }: LanesProps) {
  const { labels } = page;
  const companies = useMemo(() => new Map(week.companies.map((company) => [company.id, company])), [week]);
  const quiet = labels.quiet ? (
    <>
      {labels.quiet}
      {labels.quiet_info && (
        <InfoTip label={labels.quiet} align="end">
          {labels.quiet_info}
        </InfoTip>
      )}
    </>
  ) : undefined;
  return (
    <div className="today-lanes" id="band-first" tabIndex={-1}>
      {week.sections.map((section, number) => (
        <NeedBand key={section.kind} kind={section.kind} word={section.heading} id={`band-${section.kind}`} info={section.line} aside={number === 0 ? quiet : undefined}>
          <Lines label={section.heading}>
            {section.ids.map((id, index) => {
              const company = companies.get(id);
              if (!company) return null;
              return (
                <LineRow
                  key={id}
                  company={lineOf(company)}
                  href={companyPath(id, week.review)}
                  openLabel={labels.open ?? company.open_label ?? company.name}
                  openName={company.open_name ?? company.open_label ?? company.name}
                  openAs="chevron"
                  parts={LINE_PARTS}
                  quietLabel={company.quiet_label}
                  lead={section.kind === "act" && index === 0}
                  changed={marked.has(id)}
                  more={<Path company={company} page={page} weeks={weeks} at={at} onWeek={onWeek} />}
                />
              );
            })}
          </Lines>
        </NeedBand>
      ))}
      {week.calm && (
        <Pane>
          <p className="sentence">{week.calm}</p>
        </Pane>
      )}
      {week.hold && (
        <NeedBand kind="rest" word={week.hold.heading ?? page.headings.rest} id="band-rest" fold={week.hold.short ?? week.hold.summary}>
          {week.hold.groups.map((group) => (
            <div className="today-hold" key={group.step}>
              <p>{group.step}</p>
              <ul>
                {group.companies.map((company) => (
                  <li key={company.id}>
                    <Link to={companyPath(company.id, week.review)} state={{ from: company.id }}>
                      {company.name}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </NeedBand>
      )}
    </div>
  );
}

/** In a line's opened reason: where the rules put the company on each review date (its need and its stage). A
    press shows the page on that date. Every word is that date's own answer. */
function Path({ company, page, weeks, at, onWeek }: { company: Company; page: MondayPage; weeks: Week[]; at: number; onWeek: (index: number) => void }) {
  const path = weeks
    .map((week, index) => ({ index, week, then: shown(week) ? week.companies.find((item) => item.id === company.id) : undefined }))
    .filter((step): step is { index: number; week: Week; then: Company } => Boolean(step.then));
  if (path.length < 2) return null;
  return (
    <div className="today-path">
      <p className="kick">{page.labels.path}</p>
      <ol>
        {path.map(({ index, week, then }) => (
          <li key={week.review} data-kind={then.kind}>
            <button type="button" aria-pressed={index === at} title={week.review_words} onClick={() => onWeek(index)}>
              <span className="today-path-when">{week.short}</span>
              <Mark kind={then.kind} />
              <span className="today-path-need">{page.headings[then.kind]}</span>
              <span className="today-path-stage">{then.stage}</span>
            </button>
          </li>
        ))}
      </ol>
    </div>
  );
}

/** The foot of the page, one row of tools: Where this comes from (an ⓘ), Add new data (Choose files), the handover
    sheet, the record of what was done and Start again (each opens its part under the row). The screening of chosen
    files stands under them. */
function Foot({ week, page, add, onGone }: { week: Week; page: MondayPage; add: ReturnType<typeof useAddData>; onGone: (gone: WentBack | null) => void }) {
  const [open, setOpen] = useState<"record" | "again" | null>(null);
  const proof = shown(week) ? week.proof : null;
  const handover = (shown(week) ? week.handover : null) ?? page.handover;
  const again = page.today?.start_again ?? null;
  const record = page.record;
  const toggle = (part: "record" | "again") => setOpen((now) => (now === part ? null : part));
  const recordId = "today-record";
  const againId = "today-again";
  // Start again takes its question away when it is closed; a list that went back closes it
  const close = useRef(() => setOpen(null));
  // the part opens under the last row of the page: bring it into the window (no travel; the focus stays on its button)
  useEffect(() => {
    if (open) document.getElementById(open === "record" ? recordId : againId)?.scrollIntoView({ block: "nearest" });
  }, [open]);
  return (
    <section className="today-foot" aria-label={proof?.title}>
      <div className="today-tools">
        {proof && (
          <InfoTip label={proof.title} text={proof.title} up>
            {proof.lines.map((line) => (
              <span className="today-tip-line" key={line}>
                {line}
              </span>
            ))}
          </InfoTip>
        )}
        <AddFiles add={add} />
        {handover && (
          <span className="today-handover">
            <LinkButton href={handover.href} label={handover.label} icon={<Icon name="people" />} title={handover.note} />
            {handover.download_href && <LinkButton kind="quiet" href={handover.download_href} download label={handover.download} icon={<Icon name="down" />} />}
          </span>
        )}
        {record && (
          <button type="button" className="btn today-tool" aria-expanded={open === "record"} aria-controls={recordId} onClick={() => toggle("record")}>
            <Icon name="down" />
            {record.label}
          </button>
        )}
        {again && (
          <button type="button" className="btn today-tool" aria-expanded={open === "again"} aria-controls={againId} onClick={() => toggle("again")}>
            <Icon name="redo" />
            {again.label}
          </button>
        )}
      </div>
      {record && open === "record" && <RecordOfWhatWasDone words={record} id={recordId} />}
      {again && open === "again" && (
        <StartAgain
          words={again}
          id={againId}
          onGone={(next) => {
            close.current();
            onGone(next);
          }}
        />
      )}
      <Screening add={add} />
    </section>
  );
}
