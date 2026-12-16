import { useMutation, useQuery } from "@tanstack/react-query";
import { type FormEvent, type ReactNode, type RefObject, useCallback, useEffect, useId, useRef, useState } from "react";
import { Link, Navigate, useNavigate, useParams, useSearchParams } from "react-router";

import { get, post, remove } from "./api";
import { Ask } from "./Ask";
import { CallSheet } from "./pages/company/CallSheet";
import { ForecastPart, Proof } from "./Proof";
import { TrainedPart } from "./Trained";
import { useSession } from "./session";
import type { AccountChoice, AccountPage, Label, WriteBackPart, Written } from "./types/company";
import type { ReadAi } from "./types/today";
import { Actions, Part, partId } from "./ui/Actions";
import { announce } from "./ui/announce";
import { type StateItem, StateLine } from "./ui/Band";
import { Button } from "./ui/Button";
import { ChannelIcon, InfoTip, Who } from "./ui/Chips";
import { useWords } from "./ui/words";
import { useFrameBars } from "./ui/CoverBar";
import { DateStep, Kick, Pane, StepCard } from "./ui/Deck";
import { ContactButtons, type ContactFields, EMAIL_PART, EmailDraft } from "./ui/EmailDraft";
import { Figure, StageStrip } from "./ui/Figure";
import { Fold, Said } from "./ui/Fold";
import { focusIfLost } from "./ui/focus";
import { Icon, IconOf, type MarkKind } from "./ui/Icons";
import { MyNotes } from "./ui/MyNotes"; // ui-mynotes: the person's own notes, beside the step
import { useOnce } from "./ui/once";
import { Pulse } from "./ui/Pulse";
import { VoiceNote } from "./ui/VoiceNote";
import { ReadAiBox, useListChanged } from "./WeekData";

// A company's page in look B, "Command deck" (November 30, 2026): the company's name large, the four labels (the stage
// as a strip of chevrons, the trend, the confidence, and the need on the step card), the next step as the largest
// line with one reason line and the person, the actions (Forecast last), the heartbeat line with its two figures; beside the
// step the person's own notes and the questions to confirm; then one fold, "Background and proof". Prepare the call
// opens the call sheet as a drawer. Every word, count and key is Python's (dashboard/views/account.py); this page only
// draws them.

const NEEDS: MarkKind[] = ["act", "push", "find", "last_call", "rest", "changed"];
const needKind = (kind?: string): MarkKind => (NEEDS.includes(kind as MarkKind) ? (kind as MarkKind) : "rest");
/** the colour a label's drawing takes, by Python's own key for it (`look`) */
const TONES = ["good", "warn", "bad"] as const;
const tone = (look?: string) => (TONES as readonly string[]).includes(look ?? "") ? (look as StateItem["tone"]) : undefined;
/** a label as a chip of the state line, by Python's keys: a tone is a reading, the files are the person's own */
const item = (chip: Label): StateItem => ({
  text: chip.text,
  icon: chip.icon,
  tone: chip.part === "tone" ? undefined : tone(chip.look),
  look: chip.part === "tone" ? "reading" : chip.part === "files" ? "files" : undefined,
  title: chip.title,
});

/** The Account page: /account opens the first company; /account/:id opens that one, on ?review= or the last date. */
export function Account() {
  const { id } = useParams();
  const [search] = useSearchParams();
  const review = search.get("review") ?? "";
  if (!id) return <FirstCompany review={review} />;
  // a search result's address names the tab of Background and proof and the record to show there
  return <Company id={id} review={review} at={{ tab: search.get("tab") ?? "", record: search.get("record") ?? "" }} />;
}

function FirstCompany({ review }: { review: string }) {
  const choice = useQuery({ queryKey: ["accounts", review], queryFn: () => get<AccountChoice>(`/api/accounts${review ? `?review=${encodeURIComponent(review)}` : ""}`) });
  if (choice.isPending) return <p className="quiet co-waiting">Reading your companies…</p>;
  if (choice.isError) return <Trouble text={choice.error.message} />;
  if (!choice.data.first) return <Said tone="note">No company on the list names you as its owner on this date.</Said>;
  return <Navigate to={companyPath(choice.data.first, review)} replace />;
}

export function companyPath(id: string, review?: string) {
  return `/account/${encodeURIComponent(id)}${review ? `?review=${encodeURIComponent(review)}` : ""}`;
}

function Company({ id, review, at }: { id: string; review: string; at?: { tab: string; record: string } }) {
  const navigate = useNavigate();
  const page = useQuery({ queryKey: ["account", id, review], queryFn: () => get<AccountPage & ContactFields>(`/api/accounts/${encodeURIComponent(id)}${review ? `?review=${encodeURIComponent(review)}` : ""}`) });
  const choice = useQuery({ queryKey: ["accounts", review], queryFn: () => get<AccountChoice>(`/api/accounts${review ? `?review=${encodeURIComponent(review)}` : ""}`) });
  const [open, setOpen] = useState<string | null>(null);
  const pickId = useId();

  // One action open at a time. A press on Prepare the call, Ask AI or Write back opens it; a second press on the same
  // one in the same instant (a double-click, a slide clicker, a bouncing button) is the same press and must not close
  // it again. A press half a second later closes it, as before.
  // "at" starts before any press could be: the clock counts from the page's start, so a first press in the page's
  // first half second must not read as the second press of a double-click (the testers, December 12, 2026).
  const pressed = useRef({ key: "", at: Number.NEGATIVE_INFINITY });
  const press = (key: string) => {
    const now = performance.now();
    // nor may it open another action: a part that opens can move the page, and the second click of a double-click
    // then lands on the action that came under the pointer (found on December 12, 2026, with a fifth action under
    // Write back). Two presses within half a second are one press, whichever action the second one hits.
    if (now - pressed.current.at < 500) return;
    pressed.current = { key, at: now };
    setOpen((was) => (was === key ? null : key));
  };

  // another company or another date: nothing stays open from the one before
  useEffect(() => setOpen(null), [id, review]);

  // the window's title names the company ("ABC Corp · Account · Calder Hollis"; it said "Account" for every company),
  // set a moment after the page's own title so that it is the one that stays
  const company = page.data?.name;
  useEffect(() => {
    if (!company) return;
    let before = "";
    const later = window.setTimeout(() => {
      before = document.title;
      document.title = `${company} · ${before}`;
    }, 0);
    return () => {
      window.clearTimeout(later);
      if (before) document.title = before;
    };
  }, [company]);

  // a colleague who covers: the frame's cover bar says it, in Python's words
  const data = page.data;
  useFrameBars(data?.cover?.length ? { cover: data.cover, cover_note: data.cover_note || undefined, cover_links: data.cover_links?.length ? data.cover_links : undefined } : null);

  if (page.isPending) return <p className="quiet co-waiting">Reading the company…</p>;
  if (page.isError || !data) return <Trouble text={page.error?.message ?? ""} />;

  const labels = data.labels;
  const kind = needKind(data.need?.kind);
  const day = data.dates.findIndex((one) => one.review === data.review);
  const dateTo = (index: number) => () => navigate(companyPath(data.id, data.dates[index].review));
  const top = data.chips.filter((chip) => chip.part === "trend" || chip.part === "confidence");
  const folded = data.chips.filter((chip) => chip.part && !["stage", "trend", "confidence", "need"].includes(chip.part));
  const next = data.next;
  const close = () => setOpen(null);
  const write = data.actions.find((action) => action.key === "write" || action.key === "notes");
  return (
    <article className="company co">
      <div className="co-sub">
        <Back label={labels?.back} />
        <div className="co-pick">
          {choice.data && choice.data.companies.length > 1 && (
            <span className="field-inline co-company">
              <label htmlFor={pickId}>
                <Icon name="building" label="Company" />
              </label>
              <select id={pickId} className="select" value={data.id} onChange={(event) => navigate(companyPath(event.target.value, review))}>
                {choice.data.companies.map((one) => (
                  <option key={one.id} value={one.id}>
                    {one.name}
                  </option>
                ))}
              </select>
            </span>
          )}
          {labels && (
            <DateStep
              label={labels.date}
              date={data.review_short || data.review_words}
              before={{ name: labels.before ?? labels.date, onPress: day > 0 ? dateTo(day - 1) : undefined, disabled: day <= 0 }}
              after={{ name: labels.after ?? labels.date, onPress: day >= 0 && day < data.dates.length - 1 ? dateTo(day + 1) : undefined, disabled: day < 0 || day >= data.dates.length - 1 }}
              at={day}
              of={data.dates.length}
            />
          )}
        </div>
      </div>

      <div className="co-title">
        <h1 className="title-xl">{data.name}</h1>
        <StateLine items={top.map(item)} />
      </div>
      {data.stage_strip && <StageStrip stages={data.stage_strip} />}

      {(data.notes.length > 0 || data.newer) && (
        <div className="co-notes">
          {data.notes.map((note) => (
            <Said key={note} tone="note" quiet>
              <p>{note}</p>
            </Said>
          ))}
          {data.newer && (
            <Said tone="note" quiet>
              <p>
                <b>{data.newer.title}</b>
              </p>
              <p>{data.newer.text}</p>
            </Said>
          )}
        </div>
      )}

      <div className="co-step">
        <StepCard
          kind={kind}
          word={data.need?.word ?? ""}
          label={next.label}
          step={next.step}
          reason={next.reason_short ? <Reason line={next.reason_short} /> : next.why}
          who={
            <>
              <Who who={next.who} role={next.role_shown ?? next.role} initials={next.initials} size="m" />
              {/* the channel's drawing, unless the email button beside it already draws it */}
              {!(data.contact?.button && next.channel_icon === "mail") && <ChannelIcon channel={next.channel} icon={next.channel_icon} wordless />}
              <ContactButtons contact={data.contact} expanded={open === EMAIL_PART} onOpen={() => setOpen(EMAIL_PART)} />
            </>
          }
          actions={
            <Actions
              actions={data.actions.map((action) => ({
                key: action.key,
                label: action.short || action.label,
                name: action.short && action.short !== action.label ? action.label : undefined,
                icon: <IconOf name={action.icon} className={action.key === "ask" ? "ai" : undefined} />,
              }))}
              open={open}
              onOpen={press}
            />
          }
          rail={
            data.pulse_labels && (
              <>
                <Pulse size="l" points={data.pulse ?? null} quiet={data.quiet ?? null} days={data.pulse_labels.days} axis={[data.pulse_labels.from, data.pulse_labels.to]} label={data.pulse_name} />
                {(data.figures ?? []).map((figure) => (
                  <Figure key={figure.key} n={figure.n} short={figure.short} size="m" info={figure.info} infoLabel={figure.short} />
                ))}
              </>
            )
          }
        />
        <div className="co-side">
          {/* ui-mynotes: the person's own notes, beside the step (nothing for a person who keeps none here) */}
          <MyNotes id={data.id} review={data.review} />
          {data.questions && <Questions questions={data.questions} />}
        </div>
      </div>

      {open === EMAIL_PART && data.contact?.button && data.contact_actions && <EmailDraft people={data.contact_actions} first={data.contact.button.person} onClose={close} level={3} />}
      {open === "ask" && (
        <Part actionKey="ask" title={data.actions.find((action) => action.key === "ask")?.label ?? ""} closeLabel={labels?.close ?? ""} onClose={close}>
          <Ask id={data.id} review={data.review} />
        </Part>
      )}
      {open === "forecast" && (
        <Part actionKey="forecast" title={data.actions.find((action) => action.key === "forecast")?.label ?? ""} closeLabel={labels?.close ?? ""} onClose={close}>
          <ForecastPart id={data.id} review={data.review} />
        </Part>
      )}
      {open === "trained" && (
        <Part actionKey="trained" title={data.actions.find((action) => action.key === "trained")?.label ?? ""} closeLabel={labels?.close ?? ""} onClose={close}>
          <TrainedPart id={data.id} review={data.review} />
        </Part>
      )}
      {(open === "write" || open === "notes") && data.write && write && (
        <Part actionKey={open} title={write.label} closeLabel={labels?.close ?? ""} onClose={close} focus={open === "write" ? "none" : "heading"}>
          <WriteBack page={data} part={data.write} />
        </Part>
      )}

      <Proof key={`${data.id} ${at?.tab ?? ""} ${at?.record ?? ""}`} id={data.id} review={data.review} at={at} title={labels?.proof} count={data.proof_count} chips={folded.map(item)} />
      <CallSheet page={data} open={open === "call"} onClose={close} id={partId("call")} />
    </article>
  );
}

/** The one reason line: Python's `reason_short`, its first part (what happened) drawn strong. */
function Reason({ line }: { line: string }) {
  const cut = line.indexOf(" · ");
  if (cut < 0) return <>{line}</>;
  return (
    <>
      <b>{line.slice(0, cut)}</b>
      {line.slice(cut)}
    </>
  );
}

/** The questions to confirm before the call: at most three (Python's `shown`), the rest behind Python's "n more", and
    what is not on the file and is not a question behind an ⓘ ("1 note"). */
function Questions({ questions }: { questions: NonNullable<AccountPage["questions"]> }) {
  const headId = useId();
  return (
    <Pane as="section" labelledBy={headId} className="co-asks">
      <Kick as="h2" id={headId} icon={<Icon name="info" />}>
        {questions.short || questions.title}
      </Kick>
      {questions.shown.length > 0 && (
        <ol className="asks">
          {questions.shown.map((question) => (
            <li key={question}>{question}</li>
          ))}
        </ol>
      )}
      {questions.more.length > 0 && (
        <Fold quiet summary={questions.more_label}>
          <ol className="asks">
            {questions.more.map((question) => (
              <li key={question}>{question}</li>
            ))}
          </ol>
        </Fold>
      )}
      {/* What is not on the file and is not a question: said apart, behind the ⓘ, as the service sends it. */}
      {(questions.also ?? []).length > 0 && (
        <p className="co-also">
          <InfoTip label={questions.notes_label || questions.also_title || ""} text={questions.notes_label || questions.also_title}>
            {questions.also_title && <b className="co-also-line">{questions.also_title}</b>}
            {(questions.also ?? []).map((line) => (
              <span key={line} className="co-also-line">
                {line}
              </span>
            ))}
          </InfoTip>
        </p>
      )}
    </Pane>
  );
}

/** The way back to the person's list of companies, in the service's words (dashboard/views/frame.py, back). */
function Back({ label }: { label?: string }) {
  const session = useSession();
  const back = session.data?.signed_in ? session.data.back : null;
  if (!back) return <span />;
  return (
    <Link className="back-link co-back" to={`/${back.slug}`}>
      <Icon name="back" />
      {label || back.label}
    </Link>
  );
}

function Trouble({ text }: { text: string }) {
  return (
    <div className="co-trouble">
      <Said tone="problem" quiet>
        <p role="alert">{text}</p>
      </Said>
      <p>
        <Back />
      </p>
    </div>
  );
}

/** Write back what happened: what the rules answered before and after the last note, the form, and the notes. */
function WriteBack({ page, part }: { page: AccountPage; part: WriteBackPart }) {
  const changed = useListChanged();
  const { words: frame } = useWords();
  const form = part.form;
  const [text, setText] = useState("");
  const [day, setDay] = useState(form?.day ?? "");
  const [outcome, setOutcome] = useState(form?.outcomes[0] ?? "");
  const [result, setResult] = useState<Written | null>(null);
  const [readAi, setReadAi] = useState<ReadAi | null>(null);
  // after a note was saved the form is put away, so the page shows what the note changed; one press brings it back
  const [writing, setWriting] = useState(true);
  const done = useRef<HTMLHeadingElement>(null);
  const save = useMutation({
    mutationFn: () => post<{ written: Written; read_ai: ReadAi | null }>(`/api/accounts/${encodeURIComponent(page.id)}/notes`, { text, day, outcome, review: page.review }),
    onSuccess: async (reply) => {
      setResult(reply.written);
      setReadAi(reply.read_ai);
      setText("");
      setWriting(false);
      await changed();
    },
  });
  const drop = useMutation({
    mutationFn: (note: string) => remove<{ written: Written }>(`/api/accounts/${encodeURIComponent(page.id)}/notes/${encodeURIComponent(note)}?review=${encodeURIComponent(page.review)}`),
    onSuccess: async (reply) => {
      setResult(reply.written);
      await changed();
      focusIfLost(() => done.current); // the deleted note's button is gone
    },
  });
  const once = useOnce();
  const send = (event: FormEvent) => {
    event.preventDefault();
    if (listening) return; // Enter in a field while the browser listens: nothing is saved before it was read
    if (busy || nothing) return; // the button is held (aria-disabled, so it keeps the focus): a press does nothing
    once((settled) => save.mutate(undefined, { onSettled: settled }));
  };
  const busy = save.isPending || drop.isPending;
  // the note box, for "Speak the note"; while the browser listens the note is not saved (the words are read first)
  const noteId = useId();
  const dayId = useId();
  const outcomeId = useId();
  const noteBox = useRef<HTMLTextAreaElement>(null);
  // opened, the part puts the focus in the note box (ui/Actions, Part: "Write back: the note box"), once it is shown,
  // unless the person has already moved it: in look B the part opens under My notes and the questions, so from its
  // button Tab crossed 9 stops to reach the box, and Write back cost 24 key presses instead of 17 (December 1, 2026)
  useEffect(() => {
    const shown = window.setTimeout(() => {
      const now = document.activeElement;
      if (now === document.body || now?.getAttribute("aria-controls") === partId("write")) noteBox.current?.focus({ preventScroll: true });
    }, 360);
    return () => window.clearTimeout(shown);
  }, []);
  const [listening, setListening] = useState(false);
  const nothing = !text.trim() && (!outcome || outcome === form?.outcomes[0]);
  // the form is brought into the window whole when it is drawn, so its box and "Save the note" are seen together
  // (at 1280x720 the button was under the window's foot)
  const inView = useCallback((drawn: HTMLFormElement | null) => drawn?.scrollIntoView({ block: "nearest" }), []);
  return (
    <div className="write co-write">
      {result && <WrittenNote result={result} head={done} />}
      {readAi && readAi.count > 0 && <ReadAiBox box={readAi} onRead={() => setReadAi(null)} />}
      {form && !writing && <Button kind="quiet" label={form.again} local once={false} onPress={() => setWriting(true)} />}
      {form && writing && (
        <form className="write-form" onSubmit={send} ref={inView}>
          {form.about && (
            <div className="write-head">
              <InfoTip label={frame?.about_this || form.about} text={frame?.about_this || undefined}>
                {form.about}
              </InfoTip>
            </div>
          )}
          <div className="field">
            <label className="label" htmlFor={noteId}>
              {form.label}
            </label>
            {/* the note box, with "Speak the note" under it when Python sends its words (CALDER_VOICE) */}
            <VoiceNote voice={part.voice} value={text} onChange={setText} max={form.max_chars} field={noteBox} held={busy} onListening={setListening}>
              <textarea id={noteId} ref={noteBox} className="textarea" value={text} maxLength={form.max_chars} rows={5} placeholder={form.placeholder} onChange={(event) => setText(event.target.value)} />
            </VoiceNote>
          </div>
          <div className="co-two">
            <div className="field">
              <label className="label" htmlFor={dayId}>
                {form.day_label}
              </label>
              <input id={dayId} className="input" type="date" value={day} min={form.first_day} max={form.last_day} onChange={(event) => setDay(event.target.value)} />
            </div>
            <div className="field">
              <label className="label" htmlFor={outcomeId}>
                {form.outcome_label}
              </label>
              <select id={outcomeId} className="select" value={outcome} onChange={(event) => setOutcome(event.target.value)} title={form.outcome_help}>
                {form.outcomes.map((one) => (
                  <option key={one}>{one}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="co-send">
            <Button kind="primary" size="l" submit label={form.button} busy={save.isPending && (form.busy || form.button)} disabled={nothing || listening} />
            <p className="quiet">{form.note}</p>
          </div>
        </form>
      )}
      {part.problem && (
        <Said tone="problem">
          <p>{part.problem}</p>
        </Said>
      )}
      {part.elsewhere && (
        <p className="quiet">
          {part.elsewhere} {part.open_on && <Link to={companyPath(page.id, part.last)}>{part.open_on}</Link>}
        </p>
      )}
      {(save.isError || drop.isError) && (
        <Said tone="problem" quiet>
          <p role="alert">{(save.error ?? drop.error)?.message}</p>
        </Said>
      )}
      {part.notes.length > 0 && (
        <div className="notes-written">
          <Kick as="h4" icon={<Icon name="note" />}>
            {part.notes_title}
          </Kick>
          {part.notes.map((note) => (
            <div key={note.id} className="note-line">
              <p className="quiet">{note.head}</p>
              <q className="quote">{note.body}</q>
              <p className="quiet">{note.read_as}</p>
              {note.mine && <Button kind="quiet" size="s" label={part.delete} busy={drop.isPending && drop.variables === note.id && (part.delete_busy || part.delete)} once={false} onPress={() => busy || once((settled) => drop.mutate(note.id, { onSettled: settled }))} />}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function WrittenNote({ result, head }: { result: Written; head: RefObject<HTMLHeadingElement> }): ReactNode {
  // said through the app's live region; the form was put away with its button, so the heading takes the focus
  useEffect(() => {
    announce([result.head, result.count].filter(Boolean).join(" "));
    focusIfLost(() => head.current);
  }, [result, head]);
  return (
    <Said tone="done" quiet className="note-done">
      <div role="status">
        <h4 className="co-done-head" tabIndex={-1} ref={head}>
          {result.head}
        </h4>
        {result.count && <p>{result.count}</p>}
      </div>
      {result.items.some((one) => one.changed) && (
        <ul className="co-changed">
          {result.items
            .filter((one) => one.changed)
            .map((one) => (
              <li key={one.what}>
                <span className="is-changed">
                  <b>{one.what}</b>: {one.text}
                </span>
              </li>
            ))}
        </ul>
      )}
      {result.same_title && (
        <Fold quiet summary={result.same_title}>
          <ul className="co-changed">
            {result.items
              .filter((one) => !one.changed)
              .map((one) => (
                <li key={one.what}>
                  <b>{one.what}</b>: {one.text}
                </li>
              ))}
          </ul>
        </Fold>
      )}
      {result.extra.map((one) => (
        <p key={one.title}>
          <b>{one.title}</b> {one.text}
        </p>
      ))}
    </Said>
  );
}
