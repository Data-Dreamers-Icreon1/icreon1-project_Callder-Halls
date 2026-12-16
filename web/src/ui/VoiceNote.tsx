import "../styles/voice.css";

import { type ReactNode, type RefObject, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

import { Button } from "./Button";
import { Icon } from "./Icons";
import { announce } from "./announce";

// "Speak the note": after a call the person speaks instead of typing (asked by Prithvi on November 28, 2026). The
// browser's own speech recognition listens and writes the words into the note box; this part hears nothing itself and
// sends nothing to the service. The words are then an ordinary typed note: the person reads them, corrects them, and
// only the form's own button saves them. Every word shown is a prop from Python (dashboard/views/voice.py,
// config/voice.yaml); the part writes none, and picks only which of Python's sentences fits this browser.

/** The words of the part (write.voice of a company's page); null or undefined when CALDER_VOICE is off. */
export interface VoiceWords {
  /** the language the browser listens for ("en-US") */
  lang: string;
  /** "Speak the note" */
  label: string;
  /** "Stop" */
  stop: string;
  /** "Start listening": the button's word after the first press of a session, while the sentence about where the
      sound goes is shown (it says what the next press does) */
  start: string;
  /** "Listening…" */
  listening: string;
  /** "Stopped listening. Read the note and correct it before you save it." */
  stopped: string;
  /** where the sound goes, for a browser the page cannot name */
  privacy: string;
  /** the same for each browser the page can tell apart: chrome, edge, safari */
  privacy_by: Record<string, string>;
  unsupported: string;
  failed: string;
  denied: string;
  heard_nothing: string;
  /** "On a Mac you can also press the Fn key twice to dictate into the box." */
  mac_dictation: string;
}

export interface VoiceNoteProps {
  voice: VoiceWords | null | undefined;
  /** the note as it stands in the box */
  value: string;
  /** the note with the words that were heard added at its end */
  onChange: (text: string) => void;
  /** the box's own limit of letters (form.max_chars): heard words stop there too */
  max?: number;
  /** the note box itself, so the words still being heard are drawn in it, lighter */
  field: RefObject<HTMLTextAreaElement | null>;
  /** the note is being saved: listening ends and the button rests */
  held?: boolean;
  /** told when listening starts and ends, so the page can hold its Save button meanwhile */
  onListening?: (listening: boolean) => void;
  /** the note box: one <textarea ref={field}> */
  children: ReactNode;
}

// The browser's speech recognition, as far as this part uses it (lib.dom has no types for it).
interface Heard {
  resultIndex: number;
  results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }>;
}
interface Recogniser {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onstart: (() => void) | null;
  onresult: ((event: Heard) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}
type Said = "" | "stopped" | "failed" | "denied" | "heard_nothing";

const TOLD = "calder.voice.told"; // this session was told where the sound goes
const NO_ANSWER_MS = 10_000; // how long a listen may give no sign once the microphone is settled

function recogniser(): (new () => Recogniser) | null {
  const from = window as unknown as { SpeechRecognition?: new () => Recogniser; webkitSpeechRecognition?: new () => Recogniser };
  return from.SpeechRecognition ?? from.webkitSpeechRecognition ?? null;
}

/** Which of Python's sentences about where the sound goes fits this browser; "" for one the page cannot name. */
function browser(): string {
  const agent = navigator.userAgent;
  if ((navigator as unknown as { brave?: unknown }).brave || /\b(OPR|Vivaldi|SamsungBrowser|YaBrowser|CriOS|FxiOS|EdgiOS)\//.test(agent)) return "";
  if (/\bEdg\//.test(agent)) return "edge";
  if (/Chrom(e|ium)\//.test(agent)) return "chrome";
  if (/\bSafari\//.test(agent) && !/Android/.test(agent)) return "safari";
  return "";
}

function wasTold(): boolean {
  try {
    return window.sessionStorage.getItem(TOLD) === "1";
  } catch {
    return false;
  }
}

/** Two runs of heard words as one, with one space between them. */
function joined(before: string, heard: string): string {
  const words = heard.trim();
  if (!words) return before;
  return before && !/\s$/.test(before) ? `${before} ${words}` : before + words;
}

/** The note box with "Speak the note" under it. With no words from Python it is the note box alone. */
export function VoiceNote({ voice, value, onChange, max, field, held, onListening, children }: VoiceNoteProps) {
  if (!voice) return <>{children}</>;
  return (
    <Speaking voice={voice} value={value} onChange={onChange} max={max} field={field} held={held} onListening={onListening}>
      {children}
    </Speaking>
  );
}

function Speaking({ voice, value, onChange, max, field, held, onListening, children }: VoiceNoteProps & { voice: VoiceWords }) {
  const [make] = useState(recogniser);
  const [phase, setPhase] = useState<"idle" | "asking" | "listening">("idle");
  const [interim, setInterim] = useState("");
  const [told, setTold] = useState(false);
  const [said, setSaid] = useState<Said>("");
  const live = useRef<Recogniser | null>(null);
  const ghost = useRef<HTMLDivElement>(null);
  const answer = useRef<HTMLDivElement>(null);
  // what the handlers of a listen read: the note now, the words not yet fixed, whether a word was heard, what failed
  const note = useRef(value);
  note.current = value;
  const pending = useRef("");
  const heard = useRef(false);
  const failed = useRef("");
  const heardStart = useRef<Recogniser | null>(null); // the listen the browser has said it started
  const change = useRef(onChange);
  change.current = onChange;
  const tell = useRef(onListening);
  tell.current = onListening;

  const fix = useCallback(
    (words: string) => {
      const next = joined(note.current, words);
      const kept = max && next.length > max ? next.slice(0, max) : next;
      if (kept === note.current) return;
      note.current = kept;
      change.current(kept);
    },
    [max],
  );

  const listen = () => {
    if (!make) return;
    const rec = new make();
    rec.lang = voice.lang;
    rec.continuous = true;
    rec.interimResults = true;
    pending.current = "";
    heard.current = false;
    failed.current = "";
    rec.onstart = () => {
      heardStart.current = rec;
      setPhase("listening");
      tell.current?.(true);
      announce(voice.listening);
    };
    rec.onresult = (event) => {
      let fixed = "";
      let moving = "";
      for (let at = event.resultIndex; at < event.results.length; at += 1) {
        const result = event.results[at];
        if (result.isFinal) fixed = joined(fixed, result[0].transcript);
        else moving = joined(moving, result[0].transcript);
      }
      if (fixed || moving) heard.current = true;
      if (fixed) fix(fixed);
      pending.current = moving;
      setInterim(moving);
    };
    rec.onerror = (event) => {
      failed.current = event.error || "failed";
    };
    rec.onend = () => {
      if (live.current !== rec) return;
      live.current = null;
      // words that were shown and never fixed are kept: the person saw them
      if (pending.current) fix(pending.current);
      pending.current = "";
      setInterim("");
      setPhase("idle");
      tell.current?.(false);
      const why = failed.current;
      let now: Said = "stopped";
      if (why === "not-allowed" || why === "service-not-allowed") now = "denied";
      else if (why === "aborted") now = "";
      else if (why && why !== "no-speech") now = "failed";
      else if (!heard.current) now = "heard_nothing";
      setSaid(now);
      if (now === "failed" || now === "denied") announce(`${voice[now]} ${voice.mac_dictation}`);
      else if (now) announce(voice[now]);
    };
    live.current = rec;
    setSaid("");
    setPhase("asking");
    // A recogniser that never answers (no start, no refusal): while the browser may still be asking the person for
    // the microphone the part waits; once the microphone is settled and still nothing came, it ends calmly.
    window.setTimeout(async () => {
      if (live.current !== rec || heardStart.current === rec) return;
      let asking = true;
      try {
        asking = (await navigator.permissions.query({ name: "microphone" as PermissionName })).state === "prompt";
      } catch {
        /* a browser that does not say: the part goes on waiting, and a second press takes the listen back */
      }
      if (asking || live.current !== rec || heardStart.current === rec) return;
      failed.current = "no-answer";
      rec.onend?.();
      rec.onstart = rec.onresult = rec.onerror = rec.onend = null;
      rec.abort();
    }, NO_ANSWER_MS);
    try {
      rec.start();
    } catch {
      live.current = null;
      setPhase("idle");
      setSaid("failed");
      announce(`${voice.failed} ${voice.mac_dictation}`);
    }
  };

  const press = () => {
    if (phase === "listening") {
      live.current?.stop();
      return;
    }
    if (phase === "asking") {
      // the browser is still asking for the microphone: a second press takes the first one back
      failed.current = "aborted";
      live.current?.abort();
      return;
    }
    if (!wasTold()) {
      // the first press of a session says where the sound goes, and hears nothing yet
      try {
        window.sessionStorage.setItem(TOLD, "1");
      } catch {
        /* a browser that keeps nothing: the line is said again next time */
      }
      setTold(true);
      setSaid("");
      announce(voice.privacy_by[browser()] ?? voice.privacy);
      return;
    }
    listen();
  };

  // Escape stops listening, and does nothing else while it listens
  useEffect(() => {
    if (phase !== "listening") return;
    const key = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      live.current?.stop();
    };
    document.addEventListener("keydown", key, true);
    return () => document.removeEventListener("keydown", key, true);
  }, [phase]);

  // the note is being saved: what was not fixed yet is not part of it
  useEffect(() => {
    if (!held || !live.current) return;
    pending.current = "";
    failed.current = "aborted";
    live.current.abort();
  }, [held]);

  // the part leaves the page: the microphone is let go
  useEffect(
    () => () => {
      const rec = live.current;
      live.current = null;
      if (!rec) return;
      rec.onstart = rec.onresult = rec.onerror = rec.onend = null;
      rec.abort();
      tell.current?.(false);
    },
    [],
  );

  // The words still being heard are drawn in the note box, after the note, lighter: a sheet laid exactly over the
  // box's words (its own letters, its own lines), on which the note itself is unseen and only the new words show.
  useLayoutEffect(() => {
    const box = field.current;
    const sheet = ghost.current;
    if (!box || !sheet || phase !== "listening") return;
    const look = window.getComputedStyle(box);
    sheet.style.font = look.font;
    sheet.style.letterSpacing = look.letterSpacing;
    sheet.style.textAlign = look.textAlign;
    sheet.style.padding = look.padding;
    sheet.style.left = `${box.offsetLeft + box.clientLeft}px`;
    sheet.style.top = `${box.offsetTop + box.clientTop}px`;
    sheet.style.width = `${box.clientWidth}px`;
    sheet.style.height = `${box.clientHeight}px`;
    box.scrollTop = box.scrollHeight; // the newest words stay in sight
    sheet.scrollTop = box.scrollTop;
    const follow = () => {
      sheet.scrollTop = box.scrollTop;
    };
    box.addEventListener("scroll", follow);
    return () => box.removeEventListener("scroll", follow);
  }, [field, phase, value, interim]);

  // What a press answers with (where the sound goes, "Listening…", a sentence that it stopped or could not) is
  // brought into view with its button: on a short window the button sits at the window's foot, and an answer under
  // the fold is no answer (the exploratory tester, 1280x720). The answer makes the form it stands in taller, so the
  // whole form is brought into view, its last button included ("Save the note" was cut by the window's foot after
  // the first press); a form taller than the window cannot be, and there the answer and its button are.
  useEffect(() => {
    if (!told && phase === "idle" && said === "") return;
    const part = answer.current;
    if (!part) return;
    const form = part.closest("form");
    const whole = form && form.getBoundingClientRect().height <= window.innerHeight ? form : part;
    whole.scrollIntoView({ block: "nearest", behavior: "auto" });
  }, [told, phase, said]);

  if (!make) {
    return (
      <div className="voice">
        {children}
        <p className="voice-line">
          <span>{voice.unsupported}</span> <span>{voice.mac_dictation}</span>
        </p>
      </div>
    );
  }
  const listening = phase === "listening";
  // the first press was answered with where the sound goes: the button now says what the next press does
  const ready = told && !listening && said === "";
  return (
    <div className="voice">
      <div className={listening ? "voice-box is-listening" : "voice-box"}>
        {children}
        {listening && (
          <div className="voice-ghost" ref={ghost} aria-hidden="true">
            <span className="voice-fixed">{value}</span>
            {interim && <span className="voice-interim">{joined(value, interim).slice(value.length)}</span>}
          </div>
        )}
      </div>
      <div className="voice-answer" ref={answer}>
        {ready && <p className="voice-line is-told">{voice.privacy_by[browser()] ?? voice.privacy}</p>}
        {said === "heard_nothing" && <p className="voice-line">{voice.heard_nothing}</p>}
        {(said === "failed" || said === "denied") && (
          <p className="voice-line">
            <span>{voice[said]}</span> <span>{voice.mac_dictation}</span>
          </p>
        )}
        <div className="voice-bar">
          <Button size="s" local once={false} disabled={held} label={listening ? voice.stop : ready ? voice.start : voice.label} icon={<Icon name={listening ? "stop" : "mic"} />} onPress={press} className={listening ? "voice-button is-listening" : "voice-button"} />
          {listening && (
            <span className="voice-state">
              <i className="voice-pulse" aria-hidden="true">
                <Icon name="mic" />
              </i>
              {voice.listening}
            </span>
          )}
          {!listening && said === "stopped" && <span className="voice-state is-still">{voice.stopped}</span>}
        </div>
      </div>
    </div>
  );
}
