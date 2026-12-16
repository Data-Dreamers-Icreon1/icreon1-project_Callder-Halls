import { type KeyboardEvent, type ReactNode, useEffect, useId, useRef } from "react";

import { Boundary } from "./Broken";
import { Icon } from "./Icons";

/** Whether this browser can open a box over the page (dialog.showModal); without it a box is drawn in the page. */
export function canShowModal(): boolean {
  return typeof HTMLDialogElement !== "undefined" && typeof HTMLDialogElement.prototype.showModal === "function";
}

export interface BoxProps {
  /** its title, Python's words (the box is named by it) */
  title: ReactNode;
  open: boolean;
  onClose: () => void;
  /** the close button's accessible name: "Close", Python's words */
  closeLabel: string;
  /** what the box ends with: its buttons */
  foot?: ReactNode;
  /** the control that opened it: the focus goes back there (by default, what had the focus when it opened) */
  returnTo?: HTMLElement | null;
  className?: string;
  children: ReactNode;
}

/** A box over the page (<dialog> with showModal): the page under it does not change. The focus goes to its Close;
    Escape or Close gives it back to the control that opened it. Without showModal (an old browser, a test that
    takes it away) the same box is drawn in the page where it is rendered (render it right after the control that
    opens it), as a region, with the same words and Close, and the focus on its heading. */
export function Box(props: BoxProps) {
  if (!props.open) return null;
  return canShowModal() ? <OverPage {...props} /> : <InPage {...props} />;
}

function useReturn(returnTo?: HTMLElement | null) {
  const opener = useRef<HTMLElement | null>(null);
  useEffect(() => {
    opener.current = returnTo ?? (document.activeElement instanceof HTMLElement ? document.activeElement : null);
    return () => {
      const back = opener.current;
      // after the box is gone from the page: the opener may be redrawn in the same moment
      window.setTimeout(() => back?.isConnected && back.focus({ preventScroll: true }), 0);
    };
  }, [returnTo]);
}

function Head({ id, title, closeLabel, onClose, headRef }: { id: string; title: ReactNode; closeLabel: string; onClose: () => void; headRef?: React.Ref<HTMLHeadingElement> }) {
  return (
    <div className="box-head">
      <h2 id={id} tabIndex={headRef ? -1 : undefined} ref={headRef}>
        {title}
      </h2>
      <button type="button" className="box-close" aria-label={closeLabel} onClick={onClose} data-close="">
        <Icon name="close" />
      </button>
    </div>
  );
}

function OverPage({ title, onClose, closeLabel, foot, returnTo, className, children }: BoxProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const head = useId();
  useReturn(returnTo);
  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    if (!element.open) element.showModal();
    element.querySelector<HTMLElement>("[data-close]")?.focus();
    return () => {
      if (element.open) element.close();
    };
  }, []);
  return (
    <dialog
      ref={dialog}
      className={className ? `box ${className}` : "box"}
      aria-labelledby={head}
      onCancel={(event) => {
        event.preventDefault(); // Escape: closed by the page, so the page's state says it is closed
        onClose();
      }}
      onClick={(event) => {
        if (event.target === dialog.current) onClose(); // a press on the dimmed page outside the box
      }}
    >
      <div className="box-in">
        <Head id={head} title={title} closeLabel={closeLabel} onClose={onClose} />
        <Boundary at="box">{children}</Boundary>
        {foot && <div className="box-foot">{foot}</div>}
      </div>
    </dialog>
  );
}

function InPage({ title, onClose, closeLabel, foot, returnTo, className, children }: BoxProps) {
  const head = useId();
  const heading = useRef<HTMLHeadingElement>(null);
  useReturn(returnTo);
  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
    heading.current?.closest(".box-inline")?.scrollIntoView({ block: "nearest" });
  }, []);
  const onKey = (event: KeyboardEvent) => {
    if (event.key === "Escape" && !event.defaultPrevented) {
      event.preventDefault();
      onClose();
    }
  };
  return (
    <section className={className ? `box box-inline ${className}` : "box box-inline"} role="region" aria-labelledby={head} onKeyDown={onKey}>
      <div className="box-in">
        <Head id={head} title={title} closeLabel={closeLabel} onClose={onClose} headRef={heading} />
        <Boundary at="box">{children}</Boundary>
        {foot && <div className="box-foot">{foot}</div>}
      </div>
    </section>
  );
}
