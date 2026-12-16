import { type KeyboardEvent, useEffect, useId, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router";

import { getIfThere } from "../api";
import type { KeyLine, Words } from "../types/session";
import { Box, canShowModal } from "./Box";
import { Check } from "./Field";
import { Icon } from "./Icons";
import { setSingleKeys, singleKeysOn } from "./keys";
import { type MarkKind, MarkWord } from "./Mark";
import { RecordOption, type SearchAnswer, searchApi } from "./RecordHits";

/** GET /api/find?q=&review= (Package P, dashboard/views/find.py): the person's own companies whose name has the
    letters, at most 8, in Python's order, with Python's foot line and its sentence for no match. */
export interface FindAnswer {
  matches: { id: string; name: string; need?: { kind: MarkKind; word: string } | null; line: string }[];
  foot: string;
  none: string;
}

const AGAIN_MS = 150; // asked again this long after the last letter

/** Find a company (BUILD-SPEC 3.11): a box at the top third of the window over the dimmed page, with one field and
    Python's matches as a list box: the companies whose name has the letters, then "In the records", the first few
    records that hold the words (GET /api/search), and "See all", which opens the page /search. ↑ ↓ choose, Enter opens the company on the review date shown, Escape closes and
    gives the focus back. Until the service has the route (Package P), it finds nothing and says nothing. */
export function FindCompany({ open, onClose, label }: { open: boolean; onClose: () => void; label: string }) {
  if (!open) return null;
  return <FindBox onClose={onClose} label={label} />;
}

function FindBox({ onClose, label }: { onClose: () => void; label: string }) {
  const base = useId();
  const field = useRef<HTMLInputElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const opener = useRef<HTMLElement | null>(document.activeElement instanceof HTMLElement ? document.activeElement : null);
  const navigate = useNavigate();
  const { search } = useLocation();
  const review = new URLSearchParams(search).get("review");
  const [typed, setTyped] = useState("");
  const [answer, setAnswer] = useState<FindAnswer | null>(null);
  const [records, setRecords] = useState<SearchAnswer | null>(null);
  const [chosen, setChosen] = useState(0);
  const modal = canShowModal();

  useEffect(() => {
    const element = dialog.current;
    if (modal && element && !element.open) element.showModal();
    field.current?.focus();
    const back = opener.current;
    return () => {
      window.setTimeout(() => back?.isConnected && back.focus({ preventScroll: true }), 0);
    };
  }, [modal]);

  useEffect(() => {
    const letters = typed.trim();
    if (!letters) {
      setAnswer(null);
      setRecords(null);
      return;
    }
    let live = true;
    const wait = window.setTimeout(() => {
      const query = new URLSearchParams({ q: letters });
      if (review) query.set("review", review);
      getIfThere<FindAnswer>(`/api/find?${query}`).then(
        (found) => {
          if (!live) return;
          setAnswer(found);
          setChosen(0);
        },
        () => live && setAnswer(null),
      );
      // the second part, "In the records" (GET /api/search): the same letters, asked at the same moment
      getIfThere<SearchAnswer>(searchApi(letters, review)).then(
        (found) => live && setRecords(found),
        () => live && setRecords(null),
      );
    }, AGAIN_MS);
    return () => {
      live = false;
      window.clearTimeout(wait);
    };
  }, [typed, review]);

  const matches = answer?.matches ?? [];
  const hits = records?.top ?? [];
  const all = hits.length ? (records?.all ?? null) : null;
  // one list for the keys: the companies, then the records, then "See all"; each goes to Python's address
  const count = matches.length + hits.length + (all ? 1 : 0);
  const go = (index: number) => {
    const match = matches[index];
    const hit = hits[index - matches.length];
    const to = match ? `/account/${encodeURIComponent(match.id)}${review ? `?review=${encodeURIComponent(review)}` : ""}` : hit ? hit.href : index === count - 1 && all ? all.href : null;
    if (!to) return;
    onClose();
    navigate(to);
  };
  const onKey = (event: KeyboardEvent) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (count) setChosen((now) => Math.min(count - 1, Math.max(0, now + (event.key === "ArrowDown" ? 1 : -1))));
    } else if (event.key === "Enter") {
      event.preventDefault();
      go(Math.min(chosen, count - 1));
    } else if (event.key === "Escape") {
      event.preventDefault();
      onClose();
    }
  };
  const at = count ? Math.min(chosen, count - 1) : 0;
  const optionId = (index: number) => `${base}-option-${index}`;
  // the chosen line stays in sight when the keys move past what the box shows
  useEffect(() => {
    if (count) document.getElementById(`${base}-option-${at}`)?.scrollIntoView({ block: "nearest" });
  }, [base, at, count]);
  const inside = (
    <>
      <div className="find-field">
        <Icon name="find" />
        <input
          ref={field}
          className="input"
          type="text"
          role="combobox"
          aria-label={label}
          aria-expanded={count > 0}
          aria-controls={`${base}-list`}
          aria-activedescendant={count ? optionId(at) : undefined}
          aria-autocomplete="list"
          autoComplete="off"
          spellCheck={false}
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
          onKeyDown={onKey}
        />
      </div>
      <div className="find-list" id={`${base}-list`} role="listbox" aria-label={label}>
        {matches.map((match, index) => (
          // a press on a match opens it; the keyboard path is the field (↑ ↓ Enter)
          // eslint-disable-next-line jsx-a11y/click-events-have-key-events
          <div key={match.id} id={optionId(index)} role="option" aria-selected={index === at} onMouseDown={(event) => event.preventDefault()} onClick={() => go(index)} onMouseMove={() => setChosen(index)}>
            <b>{match.name}</b>
            <span>{match.need && <MarkWord kind={match.need.kind}>{match.need.word}</MarkWord>}</span>
            <span className="quiet">{match.line}</span>
          </div>
        ))}
        {records && hits.length > 0 && (
          <div role="group" aria-labelledby={`${base}-records`} className="find-records">
            <p className="find-part" id={`${base}-records`}>
              <span>{records.title}</span>
              <span className="quiet">{records.count}</span>
            </p>
            {hits.map((hit, index) => (
              // eslint-disable-next-line jsx-a11y/click-events-have-key-events
              <div key={hit.id} id={optionId(matches.length + index)} role="option" className="find-hit" aria-selected={matches.length + index === at} onMouseDown={(event) => event.preventDefault()} onClick={() => go(matches.length + index)} onMouseMove={() => setChosen(matches.length + index)}>
                <RecordOption hit={hit} />
              </div>
            ))}
            {all && (
              // eslint-disable-next-line jsx-a11y/click-events-have-key-events
              <div id={optionId(count - 1)} role="option" className="find-all" aria-selected={count - 1 === at} onMouseDown={(event) => event.preventDefault()} onClick={() => go(count - 1)} onMouseMove={() => setChosen(count - 1)}>
                <span>{all.label}</span>
                <Icon name="find" />
              </div>
            )}
          </div>
        )}
      </div>
      {/* a live region inside the box (the page behind an open dialog is not read out): it is always drawn, and
          Python's sentences are written into it: nothing found, or how many records were found */}
      <div aria-live="polite">
        {answer && !count && answer.none && <p className="find-none">{answer.none}</p>}
        {records && !count && records.none && <p className="find-none">{records.none}</p>}
        {records && hits.length > 0 && <p className="unseen">{records.count}</p>}
      </div>
      {answer?.foot && (matches.length > 0 || !hits.length) && <p className="find-foot quiet">{answer.foot}</p>}
    </>
  );
  if (!modal) {
    return (
      <section className="find find-inline" role="region" aria-label={label}>
        {inside}
      </section>
    );
  }
  return (
    <dialog
      ref={dialog}
      className="find"
      aria-label={label}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === dialog.current) onClose();
      }}
    >
      {inside}
    </dialog>
  );
}

/** The keys card (? or the Keys button at the foot of the frame): every key and what it does, in Python's words, and
    the switch that turns the single keys off (stored in this browser; not "?", which always opens this card). */
export function KeysCard({ open, onClose, words }: { open: boolean; onClose: () => void; words: Pick<Words, "keys_title" | "keys_switch" | "keys" | "close"> }) {
  const [on, setOn] = useState(singleKeysOn);
  return (
    <Box title={words.keys_title} open={open} onClose={onClose} closeLabel={words.close} className="keys-box">
      <dl className="keys">
        {words.keys.map((line: KeyLine) => (
          <div key={line.keys.join("+") + line.does} className="keys-line">
            <dt>
              {line.keys.map((key) => (
                <kbd key={key}>{key}</kbd>
              ))}
            </dt>
            <dd>{line.does}</dd>
          </div>
        ))}
      </dl>
      {words.keys_switch && (
        <div className="keys-switch">
          <Check
            label={words.keys_switch}
            checked={on}
            onChange={(checked) => {
              setSingleKeys(checked);
              setOn(checked);
            }}
          />
        </div>
      )}
    </Box>
  );
}
