import { type CSSProperties, type KeyboardEvent, type ReactNode, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { Boundary } from "./Broken";
import { useStopped } from "./Button";
import { Icon } from "./Icons";
import { useWords } from "./words";

export interface DrawerProps {
  /** its title, Python's words (the drawer is named by it) */
  title: ReactNode;
  open: boolean;
  onClose: () => void;
  /** the close button's accessible name: "Close", Python's words */
  closeLabel: string;
  /** a drawing before the title */
  icon?: ReactNode;
  /** a short line beside the title ("Nov 30 · 3 companies") */
  sub?: ReactNode;
  /** its last line, always on screen ("Written rules, not AI. It decides nothing.") */
  foot?: ReactNode;
  /** 760 px wide in place of 600 */
  wide?: boolean;
  /** the control that opened it: the focus goes back there (by default, what had the focus when it opened) */
  returnTo?: HTMLElement | null;
  className?: string;
  children: ReactNode;
}

const CAN_FOCUS = 'a[href], button, input, select, textarea, summary, [tabindex]:not([tabindex="-1"])';

/** What can take the focus inside an element now, in the order of the page. */
function stops(inside: HTMLElement): HTMLElement[] {
  return [...inside.querySelectorAll<HTMLElement>(CAN_FOCUS)].filter((el) => !el.hasAttribute("disabled") && el.getClientRects().length > 0 && !el.closest("[inert]"));
}

/** A drawer (look B): one press away, it slides in from the right over the dimmed page, under the header when the
    header is in sight. The page under it does not change and cannot be reached while it is open (inert); the focus
    goes to its Close and stays inside (Tab goes round); Escape, Close or a press on the dimmed page closes it and
    gives the focus back to the control that opened it. It is a dialog by role and uses no dialog element (it works
    the same without showModal). Its body has its own error boundary, and scrolls by itself between the head and the
    foot. */
export function Drawer(props: DrawerProps) {
  if (!props.open) return null;
  return <Open {...props} />;
}

function Open({ title, onClose, closeLabel, icon, sub, foot, wide, returnTo, className, children }: DrawerProps) {
  const head = useId();
  const box = useRef<HTMLElement>(null);
  const close = useRef<HTMLButtonElement>(null);
  const opener = useRef<HTMLElement | null>(null);
  const stopped = useStopped();
  const { words } = useWords();
  // the theme of the place it was opened from (a part of a page may carry its own: the gallery), and where the
  // header ends when it is in sight
  const [at, setAt] = useState<{ top: number; theme?: string }>({ top: 0 });
  const onCloseNow = useRef(onClose);
  onCloseNow.current = onClose;
  // the second click of a double-click on the control that opened it lands on the dimmed page: it is the same press
  const opened = useRef(performance.now());

  useLayoutEffect(() => {
    const from = returnTo ?? (document.activeElement instanceof HTMLElement ? document.activeElement : null);
    opener.current = from;
    const header = document.querySelector("header.frame");
    const bottom = header ? Math.round(header.getBoundingClientRect().bottom) : 0;
    const themed = from?.closest<HTMLElement>("[data-theme]");
    setAt({ top: Math.max(0, bottom), theme: themed && themed !== document.documentElement ? themed.dataset.theme : undefined });
  }, [returnTo]);

  useEffect(() => {
    const app = document.getElementById("root");
    const page = document.documentElement;
    const gap = window.innerWidth - page.clientWidth; // the width of the page's scroll bar: kept, so nothing jumps
    const before = { overflow: page.style.overflow, padding: page.style.paddingRight };
    app?.setAttribute("inert", "");
    page.style.overflow = "hidden";
    if (gap > 0) page.style.paddingRight = `${gap}px`;
    close.current?.focus({ preventScroll: true });
    // Escape closes it wherever the focus is (a press on its words leaves the focus on the page's body)
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      event.preventDefault();
      onCloseNow.current();
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      app?.removeAttribute("inert");
      page.style.overflow = before.overflow;
      page.style.paddingRight = before.padding;
      const back = opener.current;
      // after the drawer is gone from the page: the opener may be redrawn in the same moment
      window.setTimeout(() => back?.isConnected && back.focus({ preventScroll: true }), 0);
    };
  }, []);

  // Tab goes round inside the drawer: after its last stop comes its first, before its first its last
  const onKey = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key !== "Tab" || !box.current) return;
    const all = stops(box.current);
    if (!all.length) {
      event.preventDefault();
      return;
    }
    const first = all[0];
    const last = all[all.length - 1];
    const now = document.activeElement;
    if (event.shiftKey && (now === first || !box.current.contains(now))) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && (now === last || !box.current.contains(now))) {
      event.preventDefault();
      first.focus();
    }
  };

  const place = { "--drawer-top": `${at.top}px` } as CSSProperties;
  return createPortal(
    <>
      {/* a press on the dimmed page closes the drawer; the keyboard's way is Escape and Close */}
      {/* eslint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions */}
      <div className="drawer-scrim" style={place} data-theme={at.theme} onClick={() => performance.now() - opened.current > 500 && onClose()} />
      <aside ref={box} className={["drawer", wide && "drawer-wide", className].filter(Boolean).join(" ")} style={place} data-theme={at.theme} role="dialog" aria-modal="true" aria-labelledby={head} onKeyDown={onKey}>
        <div className="drawer-head">
          {icon}
          <h2 id={head}>{title}</h2>
          {sub && <span className="drawer-sub">{sub}</span>}
          <button ref={close} type="button" className="btn btn-icon drawer-close" aria-label={closeLabel} title={closeLabel} onClick={onClose}>
            <Icon name="close" />
          </button>
        </div>
        {/* the page's own notice is under the dimmed page: the drawer says it too */}
        {stopped && words?.stopped && (
          <p className="drawer-stopped" role="alert">
            <Icon name="plug" />
            {words.stopped.head}
          </p>
        )}
        <div className="drawer-body">
          <Boundary at="drawer">{children}</Boundary>
        </div>
        {foot && <div className="drawer-foot">{foot}</div>}
      </aside>
    </>,
    document.body,
  );
}
