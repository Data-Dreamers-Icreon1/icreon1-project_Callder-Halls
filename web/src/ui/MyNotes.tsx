import "../styles/my-notes.css";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, type KeyboardEvent, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { get, post, Problem, remove } from "../api";
import { announce } from "./announce";
import { Boundary } from "./Broken";
import { Button } from "./Button";
import { InfoTip } from "./Chips";
import { Ai } from "./Icons";
import { Tag } from "./Mark";

// My notes: a person's own notes on one of their own companies, at the side of the company's page (asked by Prithvi
// on November 28, 2026: "Daniel keeps his notes"), with the button "Tidy with AI". The notes are kept by Python in the
// person's own file (dashboard/my_notes.py) and no rule reads them. The part asks the service itself
// (GET /api/accounts/<id>/my-notes), so a page only places it: <MyNotes id={id} review={review} />. For a person who
// keeps no notes on this company (management, a colleague who covers) the service answers null and nothing is drawn.
// Every word is the service's (config/my_notes.yaml); nothing is counted, ordered or worded here, and nothing is sent
// to the AI before the press on the button that carries its cost.

/** One note as Python shows it. */
export interface MyNote {
  id: string;
  text: string;
  /** "November 28, 2026", or "November 28, 2026 · edited December 1, 2026" */
  date: string;
  /** "Tidied with AI" for a note the person took from a draft; "" for their own words */
  tag: string;
}

/** The box (dashboard/views/my_notes.py, box). */
export interface MyNotesBox {
  title: string;
  /** "Only you see these. They count for nothing: no rule reads them." */
  private: string;
  /** the person's file cannot be read: the one sentence; "" when it can */
  problem: string;
  /** newest first */
  notes: MyNote[];
  empty: string;
  /** null when nothing can be added (the file cannot be read, or the company has the most notes kept: `full`) */
  form: { label: string; placeholder: string; button: string; busy: string; max_chars: number } | null;
  full?: string;
  edit: { button: string; label: string; save: string; cancel: string };
  delete: { button: string; yes: string; no: string };
  /** what to say once a change is done: "Your note was added." (shown, and said through the page's live region) */
  said?: { add: string; save: string; delete: string };
  /** "Tidy with AI (about $0.003)": only where a key is and there is a note; the press is the yes */
  ai: { button: string; busy: string; help: string } | null;
  /** "" (Python no longer says Ask AI's sentence here; the field is kept for an older answer and is not drawn) */
  ai_line: string;
}

/** What a press of "Tidy with AI" answered (dashboard/views/my_notes.py, draft). */
export type TidyDraft =
  | { status: "failed" | "unavailable"; why: string }
  | {
      status: "draft";
      /** "Draft" */
      tag: string;
      title: string;
      /** "Written by … just now, for about $…. Your notes are unchanged until you press Use this." */
      line: string;
      notes: (MyNote & { written: string; tidied: string })[];
      use: string;
      using: string;
      leave: string;
      /** the service's own marks of this draft: sent back as they came with "Use this" */
      before: string;
      seal: string;
    };

const address = (id: string) => `/api/accounts/${encodeURIComponent(id)}/my-notes`;

/** The person's own notes on the company that is open, read from the service. Draws nothing until it has answered,
    and nothing for a person who keeps no notes here. */
export function MyNotes({ id, review }: { id: string; review: string }) {
  const client = useQueryClient();
  const key = ["my-notes", id, review];
  const found = useQuery({ queryKey: key, queryFn: () => get<{ my_notes: MyNotesBox | null }>(`${address(id)}${review ? `?review=${encodeURIComponent(review)}` : ""}`) });
  // Where the box stands. On a wide window: here, where the page placed it (before the step, at its side). On a
  // narrow one it is drawn under the step's actions, so it is moved there in the page itself, into the place the
  // page marked with <MyNotesUnder />: what is drawn after the actions is also read and reached after them (it was
  // moved by CSS `order` only, and the Tab order still visited it first). The box is drawn once, into a holder that
  // is moved between the two places, so a note being typed survives a change of the window's width.
  const [holder] = useState(() => {
    const made = document.createElement("div");
    made.className = "my-notes-holder";
    return made;
  });
  const here = useRef<HTMLDivElement>(null);
  const narrow = useNarrow();
  const has = Boolean(found.data?.my_notes);
  useLayoutEffect(() => {
    const under = here.current?.parentElement?.querySelector<HTMLElement>(`:scope > .${UNDER}`);
    const place = (narrow && under) || here.current;
    if (!place || holder.parentElement === place) return;
    const focused = holder.contains(document.activeElement) ? (document.activeElement as HTMLElement) : null;
    place.appendChild(holder);
    focused?.focus({ preventScroll: true });
  }, [narrow, holder, has]);
  useEffect(() => () => holder.remove(), [holder]);
  if (!found.data?.my_notes) return null;
  return (
    <div className="my-notes-at" ref={here}>
      {createPortal(
        <Boundary at="part my notes">
          <MyNotesPart key={`${id} ${review}`} id={id} review={review} box={found.data.my_notes} onChange={(box) => client.setQueryData(key, { my_notes: box })} />
        </Boundary>,
        holder,
      )}
    </div>
  );
}

const UNDER = "my-notes-under";
const NARROW = "(max-width: 900px)"; // the same width as styles/my-notes.css

/** The place of the box on a narrow window: the page draws it right after the step's actions. */
export function MyNotesUnder() {
  return <div className={UNDER} />;
}

function useNarrow(): boolean {
  const [narrow, setNarrow] = useState(() => window.matchMedia(NARROW).matches);
  useEffect(() => {
    const query = window.matchMedia(NARROW);
    const on = () => setNarrow(query.matches);
    on();
    query.addEventListener("change", on);
    return () => query.removeEventListener("change", on);
  }, []);
  return narrow;
}

/** The box itself, drawn from Python's answer (the gallery draws it from a fixture). onChange: the box after a change.
    send: the calls, for a page that has no service (the gallery); the default asks the service. */
export function MyNotesPart({ id, review, box, onChange, level = 2 }: { id: string; review: string; box: MyNotesBox; onChange: (box: MyNotesBox) => void; level?: 2 | 3 }) {
  const base = useId();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState<"" | "add" | "save" | "delete" | "tidy" | "use">("");
  const [editing, setEditing] = useState<{ id: string; text: string } | null>(null);
  const [asking, setAsking] = useState<string | null>(null); // the note whose Delete was pressed once
  const [draft, setDraft] = useState<TidyDraft | null>(null);
  const [wrong, setWrong] = useState("");
  const [said, setSaid] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const draftHeading = useRef<HTMLHeadingElement>(null);
  const Heading = level === 2 ? "h2" : "h3";
  const Sub = level === 2 ? "h3" : "h4";

  useEffect(() => {
    if (draft?.status === "draft") draftHeading.current?.focus({ preventScroll: true });
  }, [draft]);

  // The focus is never dropped: when a note's edit box or its "Yes, delete it / Keep it" is put away, the button that
  // opened it takes the focus back (Edit is the note's first button, Delete its second).
  const part = useRef<HTMLElement>(null);
  const back = useRef<{ note: string; button: number } | null>(null);
  useEffect(() => {
    const to = back.current;
    back.current = null;
    if (!to) return;
    part.current?.querySelectorAll<HTMLElement>(`li[data-note="${CSS.escape(to.note)}"] .my-notes-acts button`)[to.button]?.focus({ preventScroll: true });
  }, [editing, asking]);
  const leaveEdit = () => {
    if (editing) back.current = { note: editing.id, button: 0 };
    setEditing(null);
  };
  // Escape leaves the edit box, and does nothing else on the page
  const editKey = (event: KeyboardEvent) => {
    if (event.key !== "Escape" || busy) return;
    event.preventDefault();
    event.stopPropagation();
    leaveEdit();
  };

  /** One change: the service's answer is the box as it is now; a refusal is its one sentence. */
  const change = async (kind: typeof busy, call: () => Promise<{ my_notes: MyNotesBox | null; said?: string }>, after?: () => void) => {
    if (busy) return;
    setBusy(kind);
    setWrong("");
    setSaid("");
    try {
      const reply = await call();
      if (reply.my_notes) onChange(reply.my_notes);
      after?.();
      // the result in Python's sentence: shown in the box, and said through the page's live region
      const done = reply.said || (kind === "add" || kind === "save" || kind === "delete" ? box.said?.[kind] : "") || "";
      if (done) {
        setSaid(done);
        announce(done);
      }
    } catch (error) {
      const sentence = error instanceof Problem ? error.message : String(error);
      setWrong(sentence);
      announce(sentence, "alert");
    } finally {
      setBusy("");
    }
  };

  const add = (event: FormEvent) => {
    event.preventDefault();
    if (!text.trim()) return;
    // the notes are other notes now: a draft written from the ones before is put away
    void change("add", () => post(address(id), { text, review }), () => {
      setText("");
      setDraft(null);
    });
  };
  const save = (event: FormEvent) => {
    event.preventDefault();
    if (!editing || !editing.text.trim()) return;
    void change("save", () => post(`${address(id)}/${encodeURIComponent(editing.id)}`, { text: editing.text, review }), () => {
      leaveEdit();
      setDraft(null);
    });
  };
  const drop = (note: string) =>
    change("delete", () => remove(`${address(id)}/${encodeURIComponent(note)}${review ? `?review=${encodeURIComponent(review)}` : ""}`), () => {
      setAsking(null);
      setDraft(null);
      heading.current?.focus({ preventScroll: true });
    });
  const tidy = async () => {
    if (busy) return;
    setBusy("tidy");
    setWrong("");
    setSaid("");
    try {
      // the press on the button that carries the cost is the yes
      const reply = await post<{ draft: TidyDraft }>(`${address(id)}/tidy`, { review, live: true });
      setDraft(reply.draft);
      if (reply.draft.status !== "draft") announce(reply.draft.why, "alert");
    } catch (error) {
      const sentence = error instanceof Problem ? error.message : String(error);
      setWrong(sentence);
      announce(sentence, "alert");
    } finally {
      setBusy("");
    }
  };
  const use = () => {
    if (draft?.status !== "draft") return;
    const notes = draft.notes.map((note) => ({ text: note.text, written: note.written, tidied: note.tidied }));
    return change("use", () => post(`${address(id)}/tidy/use`, { review, before: draft.before, seal: draft.seal, notes }), () => {
      setDraft(null);
      heading.current?.focus({ preventScroll: true });
    });
  };

  const shown = draft?.status === "draft" ? draft : null;
  return (
    <aside className={shown ? "my-notes has-draft" : "my-notes"} aria-labelledby={`${base}-title`} ref={part}>
      <div className="my-notes-own">
        <div className="my-notes-head">
          <Heading className="my-notes-title" id={`${base}-title`} tabIndex={-1} ref={heading}>
            {box.title}
          </Heading>
          {/* who sees the notes and that no rule reads them: behind the ⓘ, and still said to a screen reader as the
              ⓘ's name (December 5, 2026: "too much text") */}
          <InfoTip label={box.private} align="end">
            {box.private}
          </InfoTip>
        </div>
        {box.problem && (
          <p className="my-notes-wrong" role="alert">
            {box.problem}
          </p>
        )}
        {box.form && (
          <form className="my-notes-add" onSubmit={add}>
            <label className="my-notes-label" htmlFor={`${base}-add`}>
              {box.form.label}
            </label>
            <textarea id={`${base}-add`} rows={2} value={text} maxLength={box.form.max_chars} placeholder={box.form.placeholder} onChange={(event) => setText(event.target.value)} />
            <Button submit size="s" label={box.form.button} busy={busy === "add" && box.form.busy} disabled={!text.trim() || (busy !== "" && busy !== "add")} />
          </form>
        )}
        {box.full && <p className="my-notes-line">{box.full}</p>}
        {!box.problem && box.notes.length === 0 && <p className="my-notes-line unseen">{box.empty}</p>}
        {box.notes.length > 0 && (
          <ul className="my-notes-list">
            {box.notes.map((note) => (
              <li key={note.id} data-note={note.id}>
                {editing?.id === note.id ? (
                  <form className="my-notes-edit" onSubmit={save} onKeyDown={editKey}>
                    <label className="my-notes-label" htmlFor={`${base}-edit`}>
                      {box.edit.label}
                    </label>
                    <textarea id={`${base}-edit`} rows={3} autoFocus value={editing.text} maxLength={box.form?.max_chars} onChange={(event) => setEditing({ id: note.id, text: event.target.value })} />
                    <span className="my-notes-acts">
                      <Button submit size="s" label={box.edit.save} busy={busy === "save" && box.edit.save} disabled={!editing.text.trim()} />
                      <Button kind="quiet" size="s" label={box.edit.cancel} local once={false} onPress={leaveEdit} />
                    </span>
                  </form>
                ) : (
                  <>
                    <p className="my-notes-text" id={`${base}-${note.id}`}>
                      {note.text}
                    </p>
                    <p className="my-notes-when">
                      <span>{note.date}</span>
                      {note.tag && <Tag>{note.tag}</Tag>}
                    </p>
                    {!box.problem && (
                      <span className="my-notes-acts">
                        {asking === note.id ? (
                          <>
                            <Button kind="quiet" size="s" label={box.delete.yes} aria-describedby={`${base}-${note.id}`} busy={busy === "delete" && box.delete.yes} onPress={() => drop(note.id)} />
                            <Button kind="quiet" size="s" label={box.delete.no} local once={false} onPress={() => { back.current = { note: note.id, button: 1 }; setAsking(null); }} />
                          </>
                        ) : (
                          <>
                            <Button kind="quiet" size="s" label={box.edit.button} aria-describedby={`${base}-${note.id}`} local once={false} onPress={() => { setAsking(null); setEditing({ id: note.id, text: note.text }); }} />
                            <Button kind="quiet" size="s" label={box.delete.button} aria-describedby={`${base}-${note.id}`} local once={false} onPress={() => { setEditing(null); setAsking(note.id); }} />
                          </>
                        )}
                      </span>
                    )}
                  </>
                )}
              </li>
            ))}
          </ul>
        )}
        {wrong && (
          <p className="my-notes-wrong" role="alert">
            {wrong}
          </p>
        )}
        {said && <p className="my-notes-said">{said}</p>}
        {box.ai && !shown && (
          <div className="my-notes-ai">
            <Button size="s" icon={<Ai size={16} />} label={box.ai.button} busy={busy === "tidy" && box.ai.busy} aria-describedby={`${base}-ai-help`} disabled={busy !== "" && busy !== "tidy"} onPress={tidy} />
            <p className="my-notes-line" id={`${base}-ai-help`}>
              {box.ai.help}
            </p>
          </div>
        )}
        {draft && draft.status !== "draft" && <p className="my-notes-calm">{draft.why}</p>}
      </div>
      {shown && (
        <section className="my-notes-draft" aria-labelledby={`${base}-draft`}>
          <Sub className="my-notes-title" id={`${base}-draft`} tabIndex={-1} ref={draftHeading}>
            {shown.title} <Tag inferred>{shown.tag}</Tag>
          </Sub>
          <ul className="my-notes-list">
            {shown.notes.map((note, place) => (
              <li key={place}>
                <p className="my-notes-text">{note.text}</p>
                <p className="my-notes-when">
                  <span>{note.date}</span>
                </p>
              </li>
            ))}
          </ul>
          <p className="my-notes-line">{shown.line}</p>
          <span className="my-notes-acts">
            <Button kind="primary" size="s" label={shown.use} busy={busy === "use" && shown.using} onPress={use} />
            <Button kind="quiet" size="s" label={shown.leave} local once={false} onPress={() => { setDraft(null); heading.current?.focus({ preventScroll: true }); }} />
          </span>
        </section>
      )}
    </aside>
  );
}
