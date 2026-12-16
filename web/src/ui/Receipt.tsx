import { type ReactNode, useEffect, useRef } from "react";

import type { Busy } from "../types/session";
import { announce } from "./announce";
import { Icon } from "./Icons";
import { BusyTrack } from "./pictures/BusyTrack";
import { useInSight } from "./useBusy";

export type ReceiptState = "idle" | "busy" | "done" | "problem";

export interface ReceiptProps {
  state: ReceiptState;
  /** while busy: the service's answer to GET /api/busy (useBusy); nothing is drawn until it says what is built */
  busy?: Busy | null;
  /** when done: Python's sentence of the result, the receipt's first line (the focus goes to it) */
  done?: ReactNode;
  /** when a problem: Python's one sentence (it is also said in #live-alert; the focus stays on the button) */
  problem?: string;
  /** under the first line when done: Python's other lines, its checks, the fold "What was read, line by line" */
  children?: ReactNode;
  id?: string;
}

/** The one slot under a press that writes (Add the data package, Save the note, Add to the list, Start again): in the
    page and empty before the press (role status: the browser walk waits for it), then the wait, then the result or
    the problem, in the same place. The page moves once. */
export function Receipt({ state, busy, done, problem, children, id }: ReceiptProps) {
  const root = useRef<HTMLDivElement>(null);
  const first = useRef<HTMLParagraphElement>(null);
  const waiting = state === "busy" && Boolean(busy?.busy);
  useInSight(root, waiting);
  useEffect(() => {
    if (state === "done" && first.current) {
      first.current.focus({ preventScroll: true });
      first.current.scrollIntoView({ block: "nearest" });
      announce(first.current.textContent?.trim() ?? "", "polite");
    }
    if (state === "problem" && problem) announce(problem, "alert");
  }, [state, problem]);
  const open = waiting || (state === "done" && done) || (state === "problem" && problem);
  const look = open ? (state === "busy" ? "is-busy" : state === "done" ? "is-done" : "is-problem") : "";
  return (
    // role status (the browser walk waits for it), but not read out on its own: its first line takes the focus and
    // is said once in #live-polite (BUILD-SPEC 2.6, rule 6)
    <div className={look ? `receipt ${look}` : "receipt"} role="status" aria-live="off" id={id} ref={root}>
      <div className="receipt-in">
        {waiting && busy && (
          <div className="receipt-body">
            {busy.steps && <BusyTrack steps={busy.steps} names={busy.names} />}
            <p className="receipt-line">
              {busy.what && <span className="receipt-what">{busy.what}</span>}
              {busy.line && <span className="receipt-step">{busy.line}</span>}
              {busy.seconds_line && <span className="receipt-clock">{busy.seconds_line}</span>}
            </p>
            {busy.later && <p className="receipt-later quiet">{busy.later}</p>}
            {busy.still && <p className="receipt-still quiet">{busy.still}</p>}
          </div>
        )}
        {state === "done" && done && (
          <div className="receipt-body">
            <p className="receipt-line" tabIndex={-1} ref={first}>
              <Icon name="check" />
              <span className="receipt-say">{done}</span>
            </p>
            {children}
          </div>
        )}
        {state === "problem" && problem && (
          <div className="receipt-body">
            <p className="receipt-line">
              <Icon name="alert" />
              <span className="receipt-say">{problem}</span>
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
