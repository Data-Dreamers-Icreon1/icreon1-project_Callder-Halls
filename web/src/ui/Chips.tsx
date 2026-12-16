import { type ReactNode, useEffect, useId, useLayoutEffect, useRef, useState } from "react";

import { Icon, type IconName, isIcon } from "./Icons";
import { Mark } from "./Mark";

// Round two (BRIEF8): the small parts every look draws. Every word is Python's; a drawing is never alone (its word is
// beside it, or is its accessible name).

/** A person's initials in a round chip ("EV"), from Python's `initials`; their name is said with it. With no initials
    (the step names a role at the firm, "the risk partner"), a drawn person stands in. */
export function Avatar({ initials, name, size = "m" }: { initials?: string; name?: string; size?: "s" | "m" | "l" }) {
  return (
    <span className={`avatar avatar-${size}`} title={name || undefined}>
      {initials ? <span aria-hidden="true">{initials}</span> : <Icon name="person" />}
      {name && <span className="unseen">{name}</span>}
    </span>
  );
}

/** The drawing for a channel word as Python writes it ("Email", "Meeting", "Call", "Internal", a note); any other
    word gets no drawing. The word stays: beside it, or (wordless) said to a screen reader and shown when pointed at. */
const CHANNELS: [RegExp, IconName][] = [
  [/mail/i, "mail"],
  [/letter|post/i, "letter"],
  [/meet|visit|lunch|dinner/i, "meeting"],
  [/call|phone/i, "phone"],
  [/note|write/i, "note"],
  [/internal|firm/i, "building"],
];

export function channelIcon(channel: string): IconName | null {
  return CHANNELS.find(([words]) => words.test(channel))?.[1] ?? null;
}

export function ChannelIcon({ channel, wordless, icon }: { channel: string; wordless?: boolean; icon?: string }) {
  if (!channel) return null;
  // Python's own name for the drawing (views/icons.py, `channel_icon`) when the page has it
  const name = isIcon(icon) ? icon : channelIcon(channel);
  const hide = Boolean(wordless && name); // a word with no drawing is always drawn
  return (
    <span className={hide ? "channel channel-wordless" : "channel"} title={hide ? channel : undefined}>
      {name && <Icon name={name} />}
      <span className={hide ? "unseen" : undefined}>{channel}</span>
    </span>
  );
}

/** A stage that changed since the review date before: "△ Proposal → Verbal win" in the violet of a change, from
    Python's `move` {from, to}. It sits on the company it belongs to, never in a list of its own. */
export function MoveChip({ move }: { move?: { from: string; to: string; from_short?: string; to_short?: string; said?: string } | null }) {
  if (!move) return null;
  // short where Python sends the short names (Pipeline: "Interested → Discovery"), whole words in the tip and for a
  // screen reader, so the chip stays inside its column (December 1, 2026: it ran over the Stage column)
  const said = move.said ?? `${move.from} → ${move.to}`;
  return (
    <span className="move-chip" data-kind="changed" title={said}>
      <Mark kind="changed" />
      <span aria-hidden="true">
        <span className="move-from">{move.from_short ?? move.from}</span>
        <span className="move-arrow"> → </span>
        <span className="move-to">{move.to_short ?? move.to}</span>
      </span>
      <span className="unseen">{said}</span>
    </span>
  );
}

/** A person as a step names them: initials, name, role, and the channel with its word ("EV Elena Voss CFO ✉ Email"),
    from Python's `who`, `role`, `initials`, `channel`. The role and the channel are left out when Python sends "". */
export function Who({ who, role, initials, channel, size = "s" }: { who: string; role?: string; initials?: string; channel?: string; size?: "s" | "m" | "l" }) {
  if (!who) return null;
  return (
    <span className={`who who-${size}`}>
      <Avatar initials={initials} size={size} />
      <span className="who-name">{who}</span>
      {role && <span className="who-role">{role}</span>}
      {channel && <ChannelIcon channel={channel} />}
    </span>
  );
}

/** The ⓘ: a small button that opens a short note (an explanation that is not repeated on the page). The note opens
    under the button, on the side where it fits; the button, Escape, a press elsewhere or the focus leaving closes it,
    and Escape gives the focus back to the button. `label` is the button's accessible name, Python's words.
    `defaultOpen`: drawn open at first (the gallery's open state). `text`: Python's words drawn beside the ⓘ, in the
    button (a quiet pill: "ⓘ About the numbers"). `up`: the note opens above the button (at the foot of a page). */
export function InfoTip({ label, children, align = "start", defaultOpen = false, text, up }: { label: string; children: ReactNode; align?: "start" | "end"; defaultOpen?: boolean; text?: ReactNode; up?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  const [side, setSide] = useState(align);
  const id = useId();
  const button = useRef<HTMLButtonElement>(null);
  const box = useRef<HTMLSpanElement>(null);
  const note = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (event: PointerEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [open]);
  // the note goes to the other side, once, when it would leave the window on its own side; where neither side holds
  // it whole (a phone, the ⓘ in the middle of the line) it is moved back inside the window
  const turned = useRef(false);
  const [shift, setShift] = useState(0);
  useLayoutEffect(() => {
    if (!open) {
      turned.current = false;
      if (shift) setShift(0);
      return;
    }
    if (!note.current) return;
    const at = note.current.getBoundingClientRect();
    const wide = document.documentElement.clientWidth;
    if (!turned.current) {
      const out = side === "start" ? at.right > wide - 8 : at.left < 8;
      if (out) {
        turned.current = true;
        setSide(side === "start" ? "end" : "start");
        return;
      }
    }
    const left = at.left - shift;
    const right = at.right - shift;
    const move = left < 8 ? Math.round(8 - left) : right > wide - 8 ? Math.round(wide - 8 - right) : 0;
    if (move !== shift) setShift(move);
  }, [open, side, shift]);
  return (
    <span
      className={open ? "info-tip is-open" : "info-tip"}
      ref={box}
      onKeyDown={(event) => {
        if (event.key !== "Escape" || !open || event.defaultPrevented) return;
        event.preventDefault();
        setOpen(false);
        button.current?.focus();
      }}
      onBlur={(event) => {
        const to = event.relatedTarget as Node | null;
        if (open && to && box.current && !box.current.contains(to)) setOpen(false);
      }}
    >
      <button
        ref={button}
        type="button"
        className={text ? "info-button info-button-text" : "info-button"}
        aria-label={label}
        aria-expanded={open}
        aria-controls={id}
        onClick={() => {
          button.current?.focus(); // a browser that does not focus a pressed button (Safari): Escape still reaches here
          if (open) setOpen(false);
          else {
            setSide(align);
            setOpen(true);
          }
        }}
      >
        <Icon name="info" />
        {text}
      </button>
      <span className={["info-note", side === "end" && "info-note-end", up && "info-note-up"].filter(Boolean).join(" ")} id={id} role="note" hidden={!open} ref={note} style={shift ? { translate: `${shift}px 0` } : undefined}>
        {children}
      </span>
    </span>
  );
}
