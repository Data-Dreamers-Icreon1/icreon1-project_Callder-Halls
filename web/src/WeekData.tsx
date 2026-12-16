import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type RefObject, useEffect, useId, useLayoutEffect, useRef, useState } from "react";

import { post } from "./api";
import type { Company, Day, DayRecord, MondayPage, ReadAi, RecordBox, Said, Today, WentBack, Week } from "./types/today";
import { shown } from "./types/today";
import { Button, Drawer, Fold, Icon, IconOf, InfoTip, LinkButton, Mark, Tile } from "./ui";
import { announce } from "./ui/announce";
import { focusIfLost } from "./ui/focus";
import { withAi } from "./ui/Icons";
import { useOnce } from "./ui/once";

/** After the list changed, every page asks the service again; who is signed in stays as it is. */
export function useListChanged() {
  const client = useQueryClient();
  return () => client.invalidateQueries({ predicate: (query) => query.queryKey[0] !== "session" });
}

/** What was read from the file that was just added: the sentence (a lane with the green band of a thing done), and
    the lines folded under it. */
export function SaidNote({ said }: { said: Said }) {
  // said through the app's live region (a card drawn with its words inside may not be read out); the card takes the
  // focus only when the pressed button left the page (the last package, a screening that was added)
  const card = useRef<HTMLDivElement>(null);
  useEffect(() => {
    announce(`${said.label} ${said.after}`);
    focusIfLost(() => card.current);
  }, [said]);
  return (
    <div className="said today-said" role="status" tabIndex={-1} ref={card}>
      <Icon name="check" />
      <div>
        <p>
          <b>{said.label}</b> {said.after}
        </p>
        {said.lines.length > 0 && (
          <Fold summary={said.lines_title} quiet>
            <ul className="said-lines">
              {said.lines.map((line, index) => (
                <li key={index}>{line}</li>
              ))}
            </ul>
          </Fold>
        )}
      </div>
    </div>
  );
}

/** A question asked in place of the button that was pressed (Start again, Read the new notes with AI). When it is
    drawn, its first button takes the focus and Python's question is said to a screen reader, so the next press
    answers it; when it is put away with no, the focus goes back to the button that asked. Without this the focus
    fell to the page's body with the pressed button (found by the accessibility test of November 28, 2026).
    Returns the two refs (the first button of the question, the button that asks) and `answered`, to call when the
    answer was yes and its result takes the focus itself. */
export function useQuestion(asking: boolean, question: string): [RefObject<HTMLButtonElement>, RefObject<HTMLButtonElement>, () => void] {
  const first = useRef<HTMLButtonElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const was = useRef(asking);
  useEffect(() => {
    if (asking === was.current) return;
    was.current = asking;
    if (asking) {
      first.current?.focus();
      announce(question);
    } else {
      opener.current?.focus();
    }
  }, [asking, question]);
  return [
    first,
    opener,
    () => {
      was.current = false;
    },
  ];
}

/** After Start again: what went back. Both sides are the rules' own answers. */
export function WentBackNote({ gone }: { gone: WentBack }) {
  // the pressed button left the page with its question: the focus goes to this card's heading, never to the body
  const head = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    head.current?.focus({ preventScroll: true });
    announce(gone.text);
  }, [gone]);
  return (
    <div className="said today-said" role="status">
      <Icon name="check" />
      <div>
        <h2 className="today-said-head" tabIndex={-1} ref={head}>
          {gone.title}
        </h2>
        <p>{gone.text}</p>
        {gone.items.length > 0 && (
          <ul className="said-lines">
            {gone.items.map((item) => (
              <li key={item.name}>
                <b>{item.name}</b>: {item.text}
              </li>
            ))}
            {gone.more && <li className="quiet">{gone.more}</li>}
          </ul>
        )}
        {gone.left && <p>{gone.left}</p>}
      </div>
    </div>
  );
}

/** Start again, opened from the foot of the page: every added file and every note written here leaves the list,
    after the person says yes. The demonstration list is never touched. */
export function StartAgain({ words, id, onGone }: { words: NonNullable<Today["start_again"]>; id?: string; onGone: (gone: WentBack | null) => void }) {
  const changed = useListChanged();
  const [asking, setAsking] = useState(false);
  const once = useOnce();
  const [first, opener, answered] = useQuestion(asking, words.confirm);
  const again = useMutation({
    mutationFn: () => post<{ went_back: WentBack | null }>("/api/monday/start-again", {}),
    onSuccess: async (reply) => {
      answered();
      setAsking(false);
      onGone(reply.went_back);
      await changed();
    },
  });
  return (
    <div className="pane pane-pad today-part" id={id}>
      <p className="sentence">{words.text}</p>
      {!asking ? (
        <div className="btn-row">
          <button type="button" className="btn" ref={opener} onClick={() => setAsking(true)}>
            <Icon name="redo" />
            {words.button}
          </button>
        </div>
      ) : (
        <div className="today-confirm" role="alertdialog" aria-label={words.confirm}>
          <p className="today-confirm-ask">
            <Icon name="alert" />
            {words.confirm}
          </p>
          <div className="btn-row">
            <button type="button" className="btn btn-primary" ref={first} onClick={() => once((done) => again.mutate(undefined, { onSettled: done }))} aria-disabled={again.isPending || undefined} aria-busy={again.isPending}>
              {words.yes}
            </button>
            <button type="button" className="btn" onClick={() => again.isPending || setAsking(false)} aria-disabled={again.isPending || undefined}>
              {words.no}
            </button>
          </div>
        </div>
      )}
      {again.isError && (
        <p className="today-wrong" role="alert">
          {again.error.message}
        </p>
      )}
    </div>
  );
}

/** The record of what was done: what is recorded, and the person's own rows as two files to download. Every word
    comes from dashboard/views/record.py; the files are made by the service. */
export function RecordOfWhatWasDone({ words, id }: { words: RecordBox; id?: string }) {
  return (
    <div className="pane pane-pad today-part done-record" id={id}>
      <p className="sentence">
        <b>{words.note}</b>
      </p>
      {words.problem && (
        <p className="today-wrong" role="alert">
          {words.problem}
        </p>
      )}
      <p className="sentence today-part-quiet">{words.count}</p>
      <p className="sentence today-part-quiet">{words.kept}</p>
      <div className="btn-row">
        <LinkButton href={words.csv.href} download label={words.csv.label} icon={<Icon name="down" />} />
        <LinkButton href={words.xlsx.href} download label={words.xlsx.label} icon={<Icon name="down" />} />
      </div>
    </div>
  );
}

/** "What changed, day by day" (look B's records drawer), opened from the deck's two figures: first the companies
    whose stage is different now (each with where it stands now, and the sentence of its change), then the records
    by the day they arrived, each in the sentence the rules wrote, opening to its row of the file. Python orders
    both; nothing here is counted or ordered. `part`: which of the two the drawer opens at (null: closed). */
export function WhatChanged({ week, page, part, onClose }: { week: Week; page: MondayPage; part: "changed" | "records" | null; onClose: () => void }) {
  const changedId = useId();
  const recordsId = useId();
  // the drawer opens at the top; the records' part is brought up when it was pressed and starts low in the window
  useLayoutEffect(() => {
    if (part !== "records") return;
    const head = document.getElementById(recordsId);
    const box = head?.closest<HTMLElement>(".drawer-body");
    if (!head || !box) return;
    const at = head.getBoundingClientRect().top - box.getBoundingClientRect().top;
    if (at > box.clientHeight * 0.55) box.scrollTop = at - 18;
  }, [part, recordsId]);
  if (!shown(week)) return null;
  const { changed, days, proof } = week;
  const companies = new Map(week.companies.map((company) => [company.id, company]));
  const first = days.days[0];
  return (
    <Drawer
      title={days.title}
      sub={first?.sub}
      icon={<Icon name="sheet" />}
      open={part !== null}
      onClose={onClose}
      closeLabel={page.labels.close}
      foot={
        days.note || proof ? (
          <InfoTip label={proof?.title ?? days.title} text={proof?.title ?? days.title} up>
            {[days.note, ...(proof?.lines ?? [])].filter(Boolean).map((line) => (
              <span className="today-tip-line" key={line}>
                {line}
              </span>
            ))}
          </InfoTip>
        ) : undefined
      }
    >
      <div className="today-changes">
        {changed && (
          <section className="today-drawer-part" aria-labelledby={changedId}>
            <h3 className="kick today-kick" id={changedId} data-kind="changed">
              <Mark kind="changed" />
              {changed.heading}
              <span className="kick-n">{changed.count}</span>
            </h3>
            <p className="today-drawer-line">{changed.line}</p>
            {changed.items.map((item) => (
              <ChangedTile key={item.id} item={item} company={companies.get(item.id)} headings={page.headings} />
            ))}
            {changed.items.length === 0 && changed.cooling && <p className="today-drawer-quiet">{changed.cooling}</p>}
            {changed.empty && <p className="today-drawer-quiet">{changed.empty}</p>}
          </section>
        )}
        <section className="today-drawer-part" aria-labelledby={recordsId}>
          <h3 className="kick today-kick" id={recordsId}>
            <Icon name="sheet" />
            {days.title_short ?? days.title}
          </h3>
          {days.empty ? (
            <p className="today-drawer-quiet">{days.empty}</p>
          ) : (
            <>
              {first && <DayRecords day={first} />}
              {days.days.length > 1 && (
                <Fold summary={days.earlier} quiet className="today-earlier">
                  {days.days.slice(1).map((day) => (
                    <DayRecords key={day.day} day={day} />
                  ))}
                </Fold>
              )}
            </>
          )}
        </section>
      </div>
    </Drawer>
  );
}

/** One company whose stage is different now: where it stands now (its line: the name, the stage, the confidence)
    with its need, then the sentence of its change, in the violet of a change. */
function ChangedTile({ item, company, headings }: { item: { id: string; name: string; text: string }; company?: Company; headings: MondayPage["headings"] }) {
  return (
    <Tile kind={company?.kind} head={company?.line ?? item.name} aside={company ? headings[company.kind] : undefined} className="today-changed">
      <p className="today-changed-said">
        <Mark kind="changed" />
        <span>
          {item.name} {item.text}
        </span>
      </p>
    </Tile>
  );
}

/** One day of the drawer: its head ("Today, November 30, 2026 · 6 records about 3 companies") and its records. */
function DayRecords({ day }: { day: Day }) {
  return (
    <div className="today-day">
      <h4 className="today-day-head">
        <b>{day.head}</b> · {day.count}
      </h4>
      <ul className="today-records">
        {day.records.map((record, index) => (
          <li key={index}>
            <OneRecord record={record} />
          </li>
        ))}
        {day.more && <li className="today-drawer-quiet">{day.more}</li>}
      </ul>
    </div>
  );
}

/** One record: the company and the sentence the rules wrote, one button that opens its row as it is in the file. */
function OneRecord({ record }: { record: DayRecord }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <div className={open ? "today-record is-open" : "today-record"}>
      <button type="button" className="today-record-line" aria-expanded={open} aria-controls={open ? `${id}-row` : undefined} onClick={() => setOpen(!open)}>
        <IconOf name={record.icon} className="today-record-icon" />
        <span className="today-record-said">
          <b>{record.company}</b> · {record.said}
        </span>
        <Icon name="chev-down" className="today-record-mark" />
      </button>
      {open && (
        <div className="today-record-row" id={`${id}-row`}>
          <p className="today-drawer-quiet">{record.source}</p>
          <dl className="today-fields">
            {record.fields.map(([name, value]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
    </div>
  );
}

/** Read the new notes with AI: the notes the rules could not read, and one button that carries the cost. Nothing
    is sent before the person says yes to it; without a key on this computer the card only says so. Shown only
    while there is something to read. onRead: what to do with the card once the list was built again. (Also on a
    company's page, after Write back.) */
export function ReadAiBox({ box, onRead, onSaid }: { box: ReadAi; onRead?: () => void; onSaid?: (said: Said) => void }) {
  const changed = useListChanged();
  const [asking, setAsking] = useState(false);
  const [first, opener, answered] = useQuestion(asking, box.confirm);
  const read = useMutation({
    mutationFn: () => post<{ said: Said }>("/api/monday/read-with-ai", {}),
    onSuccess: async (reply) => {
      answered();
      setAsking(false);
      onSaid?.(reply.said);
      onRead?.();
      await changed();
    },
  });
  return (
    <section className="pane pane-pad read-ai today-read-ai" aria-label={box.label} title={box.more || undefined}>
      <h2 className="kick today-kick">
        <Icon name="spark" className="ai" />
        {box.label}
      </h2>
      <p className="sentence">{withAi(box.line)}</p>
      {box.why && <p className="sentence today-part-quiet">{withAi(box.why)}</p>}
      {box.button && !asking && (
        <div className="btn-row">
          <Button kind="primary" ref={opener} icon={<Icon name="spark" className="ai" />} label={box.button} onPress={() => setAsking(true)} local />
        </div>
      )}
      {asking && (
        <div className="today-confirm" role="alertdialog" aria-label={box.confirm}>
          <p className="today-confirm-ask">{withAi(box.confirm)}</p>
          <div className="btn-row">
            <button type="button" className="btn btn-primary" ref={first} onClick={() => read.isPending || read.mutate()} aria-disabled={read.isPending || undefined} aria-busy={read.isPending}>
              {withAi(box.yes)}
            </button>
            <button type="button" className="btn" onClick={() => read.isPending || setAsking(false)} aria-disabled={read.isPending || undefined}>
              {box.no}
            </button>
          </div>
        </div>
      )}
      {read.isError && (
        <p className="today-wrong" role="alert">
          {read.error.message}
        </p>
      )}
    </section>
  );
}
