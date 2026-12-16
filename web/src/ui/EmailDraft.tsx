import "../styles/email.css";

import { type KeyboardEvent, useEffect, useId, useRef, useState } from "react";

import { Boundary } from "./Broken";
import { Button, LinkButton } from "./Button";
import { Icon } from "./Icons";
import { announce } from "./announce";

// The email a company's step calls for, written by Python (dashboard/views/contact.py, config/emails.yaml) and sent by
// the person's own email app: the page only shows it, lets the person change its words, and hands it to that app (a
// mailto: link built from the fields as shown) or to the clipboard. Nothing is sent from here and no word is the
// browser's own: every word, address and line is a prop, and every prop comes from the service.

/** An email the step calls for, to one person: its draft and the words of the part that shows it. */
export interface EmailAction {
  kind: "email";
  /** "Email Elena Voss" */
  label: string;
  /** "Email to Elena Voss", the part's heading */
  title: string;
  draft: { to: string; subject: string; body: string };
  to_label: string;
  subject_label: string;
  body_label: string;
  /** "Open in my email" */
  open_label: string;
  /** "Copy the email" */
  copy_label: string;
  /** "Copied." */
  copied: string;
  copy_failed: string;
  close_label: string;
  /** "Nothing is sent from here: your own email app sends it." */
  line: string;
  /** "What you typed was kept. Only the greeting and the address changed.": said when another person is chosen in To
      after the words were changed */
  kept?: string;
  /** "Write it again for Jordan Hale": Python's email for the person chosen, in place of the words that were kept */
  again_label?: string;
  /** what to do before sending, when the step needs it ("Attach the engagement letter…"); "" for none */
  remember: string;
}

/** A calendar file inviting one person to the step's meeting (a download from the service). */
export interface InviteAction {
  kind: "invite";
  /** "Invite Grace Fischer to a meeting" */
  label: string;
  /** the few words drawn on the button ("Invite"); the label is its name */
  short?: string;
  href: string;
}

/** The step's person or another decision maker on file (contact_actions). */
export interface ContactPerson {
  id: string;
  name: string;
  role: string;
  email: string;
  /** why there is no email for this person ("Left the company on April 26, 2024."); "" when there is one */
  note: string;
  /** the person the step names */
  step: boolean;
  /** how the person is named in the choice of whom to write to ("Elena Voss, CFO") */
  choice: string;
  actions: (EmailAction | InviteAction)[];
}

/** What stands beside the person the step names (contact). */
export interface ContactPart {
  /** the button that opens the email, on this person; null when no one can be written to */
  button: { label: string; short?: string; person: string } | null;
  invite: InviteAction | null;
  /** one line to say instead of a button, or beside it; "" for none */
  note: string;
  /** a mistake in config/emails.yaml, in one sentence; "" for none */
  problem: string;
}

/** The two fields the company page's answer carries for its people. */
export interface ContactFields {
  contact?: ContactPart;
  contact_actions?: ContactPerson[];
}

/** The key of the part in the page's one-open-at-a-time state, and the id its button controls. */
export const EMAIL_PART = "email";
export const EMAIL_PART_ID = "part-email";

const emailOf = (person: ContactPerson) => person.actions.find((action): action is EmailAction => action.kind === "email");
const inviteOf = (person: ContactPerson) => person.actions.find((action): action is InviteAction => action.kind === "invite");

/** The mailto: address of the fields as shown: each part encoded, the address's @ kept, line breaks as CRLF (RFC 6068). */
export function mailtoHref(to: string, subject: string, body: string): string {
  const part = (text: string) => encodeURIComponent(text.replace(/\r?\n/g, "\r\n"));
  return `mailto:${encodeURIComponent(to).replace(/%40/g, "@")}?subject=${part(subject)}&body=${part(body)}`;
}

/** Beside the person the step names: the button that opens the email (one press opens it; a second keeps it open),
    the invitation to download on a meeting step, and Python's line when there is one. */
export function ContactButtons({ contact, expanded, onOpen }: { contact?: ContactPart; expanded: boolean; onOpen: () => void }) {
  if (!contact || (!contact.button && !contact.invite && !contact.note && !contact.problem)) return null;
  return (
    <span className="mail-by">
      {contact.button && (
        <Button
          size="s"
          icon={<Icon name="mail" />}
          label={contact.button.short ?? contact.button.label}
          aria-label={contact.button.label}
          title={contact.button.short ? contact.button.label : undefined}
          aria-expanded={expanded}
          aria-controls={EMAIL_PART_ID}
          local
          once={false}
          onPress={onOpen}
        />
      )}
      {contact.invite && <LinkButton size="s" icon={<Icon name="meeting" />} label={contact.invite.short ?? contact.invite.label} aria-label={contact.invite.label} title={contact.invite.short ? contact.invite.label : undefined} href={contact.invite.href} download />}
      {contact.note && <span className="mail-note">{contact.note}</span>}
      {contact.problem && <span className="mail-problem">{contact.problem}</span>}
    </span>
  );
}

/** The email, opened under the company's actions: To (a choice when other decision makers can be written to), the
    subject and the body to change, "Open in my email" (a mailto: link of the fields as shown) and "Copy the email" (the
    text of the email, as a person pastes it into the body of a new one), Python's line. Its heading takes the focus; Escape with the focus inside, and Close, close it and
    give the focus back to the button that opened it. level: its heading's level, one under the heading it stands
    under (3 under the company page's sections, as the foundation's Part; 2 right under the company's name). */
export function EmailDraft({ people, first, onClose, level = 3 }: { people: ContactPerson[]; first: string; onClose: () => void; level?: 2 | 3 }) {
  const writable = people.filter((person) => emailOf(person));
  const [who, setWho] = useState(first);
  const person = writable.find((item) => item.id === who) ?? writable[0];
  const action = person ? emailOf(person) : undefined;
  // the words as the person changed them, for each person written to: a change of person keeps them
  const [edits, setEdits] = useState<Record<string, { subject: string; body: string }>>({});
  const [said, setSaid] = useState<"" | "copied" | "failed">("");
  // another person was chosen after the words were changed: the words were kept (Python's sentence says so)
  const [kept, setKept] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const Heading = level === 2 ? "h2" : "h3";
  const field = useId();
  const bodyBox = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
    heading.current?.closest(".mail")?.scrollIntoView({ block: "nearest" });
  }, []);

  if (!person || !action) return null;
  const shown = edits[person.id] ?? { subject: action.draft.subject, body: action.draft.body };
  const change = (next: Partial<{ subject: string; body: string }>) => {
    setEdits({ ...edits, [person.id]: { ...shown, ...next } });
    setSaid("");
  };
  // Another person in To. Words the person changed are theirs: they are kept, and only the first line (Python's
  // greeting of the one person) becomes Python's greeting of the other; a subject that was changed is kept too.
  // Nothing typed is ever dropped without a press ("Write it again for …").
  const choose = (id: string) => {
    const next = writable.find((item) => item.id === id);
    const theirs = next ? emailOf(next) : undefined;
    setSaid("");
    setWho(id);
    const typed = edits[person.id];
    const changed = typed && (typed.subject !== action.draft.subject || typed.body !== action.draft.body);
    if (!next || !theirs || !changed || edits[id]) {
      setKept(false);
      return;
    }
    const [mine] = action.draft.body.split("\n", 1);
    const [yours] = theirs.draft.body.split("\n", 1);
    const body = typed.body.startsWith(`${mine}\n`) ? yours + typed.body.slice(mine.length) : typed.body;
    const subject = typed.subject !== action.draft.subject ? typed.subject : theirs.draft.subject;
    setEdits({ ...edits, [id]: { subject, body } });
    setKept(true);
    if (theirs.kept) announce(theirs.kept);
  };
  const again = () => {
    const rest = { ...edits };
    delete rest[person.id];
    setEdits(rest);
    setKept(false);
    setSaid("");
    bodyBox.current?.focus();
  };
  const close = () => {
    const opener = document.querySelector<HTMLElement>(`[aria-controls="${EMAIL_PART_ID}"]`);
    onClose();
    opener?.focus();
  };
  const onKey = (event: KeyboardEvent) => {
    if (event.key !== "Escape" || event.defaultPrevented) return;
    event.preventDefault();
    close();
  };
  const copy = async () => {
    // what a person pastes into the body of a new email: the text as shown, and no "To:" or "Subject:" line
    const text = shown.body;
    let done = false;
    try {
      await navigator.clipboard.writeText(text);
      done = true;
    } catch {
      done = copyByHand(text);
    }
    setSaid(done ? "copied" : "failed");
    announce(done ? action.copied : action.copy_failed, done ? "polite" : "alert");
    if (!done) bodyBox.current?.select();
  };
  const invite = inviteOf(person);
  const others = people.filter((item) => !emailOf(item) && item.note);
  return (
    <section className="mail" id={EMAIL_PART_ID} aria-labelledby={`${EMAIL_PART_ID}-title`} onKeyDown={onKey}>
      <div className="mail-bar">
        <Heading className="mail-title" id={`${EMAIL_PART_ID}-title`} tabIndex={-1} ref={heading}>
          {action.title}
        </Heading>
        <Button className="mail-close" kind="quiet" label={action.close_label} local once={false} onPress={close} />
      </div>
      <Boundary at="part email">
        <div className="mail-fields">
          <div className="mail-row">
            <label className="mail-label" htmlFor={`${field}-to`}>
              {action.to_label}
            </label>
            <div className="mail-to">
              {writable.length > 1 ? (
                <select
                  id={`${field}-to`}
                  value={person.id}
                  onChange={(event) => choose(event.target.value)}
                >
                  {writable.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.choice}
                    </option>
                  ))}
                </select>
              ) : (
                <output id={`${field}-to`}>{person.choice}</output>
              )}
              <span className="mail-address">{action.draft.to}</span>
            </div>
          </div>
          <div className="mail-row">
            <label className="mail-label" htmlFor={`${field}-subject`}>
              {action.subject_label}
            </label>
            <input id={`${field}-subject`} type="text" value={shown.subject} onChange={(event) => change({ subject: event.target.value })} />
          </div>
          <div className="mail-row mail-row-body">
            <label className="mail-label" htmlFor={`${field}-body`}>
              {action.body_label}
            </label>
            <textarea id={`${field}-body`} ref={bodyBox} rows={11} value={shown.body} onChange={(event) => change({ body: event.target.value })} />
          </div>
        </div>
        {kept && action.kept && (
          <p className="mail-kept">
            <span>{action.kept}</span>
            {action.again_label && <Button size="s" kind="quiet" label={action.again_label} local once={false} onPress={again} />}
          </p>
        )}
        <div className="mail-acts">
          <LinkButton kind="primary" icon={<Icon name="mail" />} label={action.open_label} href={mailtoHref(action.draft.to, shown.subject, shown.body)} />
          <Button icon={<CopyIcon />} label={action.copy_label} local once={false} onPress={copy} />
          {invite && <LinkButton icon={<Icon name="meeting" />} label={invite.label} href={invite.href} download />}
          {said === "copied" && <span className="mail-said">{action.copied}</span>}
        </div>
        {said === "failed" && <p className="mail-failed">{action.copy_failed}</p>}
        {action.remember && <p className="mail-remember">{action.remember}</p>}
        <p className="mail-line">{action.line}</p>
        {others.length > 0 && (
          <ul className="mail-others">
            {others.map((item) => (
              <li key={item.id}>
                <b>{item.choice}</b>
                <span>{item.note}</span>
              </li>
            ))}
          </ul>
        )}
      </Boundary>
    </section>
  );
}

/** The clipboard by the older way, for a browser that refuses navigator.clipboard: true when it was copied. */
function copyByHand(text: string): boolean {
  const box = document.createElement("textarea");
  box.value = text;
  box.setAttribute("readonly", "");
  box.style.position = "fixed";
  box.style.opacity = "0";
  document.body.appendChild(box);
  box.select();
  let done = false;
  try {
    done = document.execCommand("copy");
  } catch {
    done = false;
  }
  box.remove();
  return done;
}

function CopyIcon() {
  return (
    <svg className="icon" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round">
      <path d="M5.5 5.5h7.5v8H5.5ZM3 10.5V2.5h7.5" />
    </svg>
  );
}
