// The keyboard map of the whole product (BUILD-SPEC 2.5): one listener, on document, and nothing else listens for keys
// in a page. It knows five things and no other:
//   /  and  Ctrl+K / Cmd+K   Find a company (the chord works in a field too)
//   ?                        the keys card (always: it is the way back to the switch below)
//   j  /  k                  the next / previous row's Open (Today, Pipeline): every element marked data-row-open
// Escape is handled where it acts (a box, the open part, Find a company), never here. Nothing happens on an arrow,
// Page Up, Page Down, Space, B or "." with the focus on the page: the browser scrolls, no date changes, no page is
// left (a presentation clicker sends those). Nothing happens while the person types, while Ctrl, Alt or Meta is held
// (but for the chord), while a box is open (it handles its own keys), or, for /, j and k, when the person has turned
// the single keys off in the keys card. "?" is never turned off, and the frame's foot has a button for the card.

import { useEffect, useRef } from "react";

const STORE = "calder.keys";

/** Whether the single keys (/, j, k) are on: on unless the person turned them off in the keys card. */
export function singleKeysOn(): boolean {
  try {
    return window.localStorage.getItem(STORE) !== "off";
  } catch {
    return true;
  }
}

export function setSingleKeys(on: boolean) {
  try {
    if (on) window.localStorage.removeItem(STORE);
    else window.localStorage.setItem(STORE, "off");
  } catch {
    /* a browser that keeps nothing: the switch lasts as long as the page */
  }
}

function typing(target: EventTarget | null): boolean {
  const el = target instanceof Element ? target : null;
  if (!el) return false;
  return Boolean(el.closest("input, textarea, select, [contenteditable]:not([contenteditable='false'])"));
}

function boxOpen(): boolean {
  // a box over the page (ui/Box.tsx, Find a company) or a drawer (ui/Drawer.tsx): each handles its own keys
  return Boolean(document.querySelector("dialog[open], [role='dialog'][aria-modal='true']"));
}

/** The rows' Open controls in the order of the page (the lead's button first on Today). */
function rowOpens(): HTMLElement[] {
  return [...document.querySelectorAll<HTMLElement>("main [data-row-open]")].filter((el) => el.getClientRects().length > 0);
}

/** Move the focus to the next (1) or previous (-1) row's Open, from where the focus is; never past either end. */
export function moveRow(step: 1 | -1): boolean {
  const opens = rowOpens();
  if (!opens.length) return false;
  const now = document.activeElement;
  let to: HTMLElement | undefined;
  if (!now || now === document.body || !(now instanceof Node)) {
    to = opens[0];
  } else if (step === 1) {
    to = opens.find((el) => el !== now && now.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING);
  } else {
    to = [...opens].reverse().find((el) => el !== now && now.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_PRECEDING);
  }
  if (!to) return false;
  to.focus();
  to.scrollIntoView({ block: "nearest" });
  return true;
}

export interface KeyActions {
  /** open Find a company; absent when the person's role has no companies (session.find is null) */
  find?: () => void;
  /** open the keys card; absent until the session sends its words */
  card?: () => void;
}

/** Install the product's one key listener for as long as the frame is drawn. */
export function useKeys(actions: KeyActions) {
  const latest = useRef(actions);
  latest.current = actions;
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.defaultPrevented || event.isComposing) return;
      const { find, card } = latest.current;
      // the find chord: Ctrl+K or Cmd+K, even in a field
      if ((event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey && event.key.toLowerCase() === "k") {
        if (find && !boxOpen()) {
          event.preventDefault();
          find();
        }
        return;
      }
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      if (typing(event.target) || boxOpen()) return;
      if (event.key === "?" && card) {
        event.preventDefault();
        card();
        return;
      }
      if (!singleKeysOn()) return;
      if (event.key === "/" && find) {
        event.preventDefault();
        find();
      } else if ((event.key === "j" || event.key === "k") && !event.shiftKey) {
        if (moveRow(event.key === "j" ? 1 : -1)) event.preventDefault();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);
}
