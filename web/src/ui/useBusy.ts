// What the service is building while a change builds the list again (GET /api/busy, spf3-speed): Python's own steps
// and words, never a guess. One store for the whole page: the receipt of the press draws the answer, and the frame's
// 3 px busy line shows it when no receipt is in sight.
//
// The service is asked only while a press that builds is in flight (once a second: spf3-speed measured that asking
// 20 times a second made a build half again as slow on a busy machine, and once a second costs nothing measurable;
// the specification said every 500 ms), and every 2 seconds while its last answer said busy. A 404 means this copy
// has no such route: there is no progress to show, it is never a problem, and it is not asked again until a reload.

import { type RefObject, useEffect, useRef, useSyncExternalStore } from "react";

import type { Busy } from "../types/session";

const IN_FLIGHT_MS = 1000;
const STILL_BUSY_MS = 2000;
const FIRST_MS = 500; // a press answered within half a second never asks at all

interface State {
  /** the last answer that said busy; null when nothing is being built or nothing is known */
  answer: Busy | null;
  /** receipts on the screen now, drawing the answer themselves */
  inSight: number;
}

let state: State = { answer: null, inSight: 0 };
const watchers = new Set<() => void>();
let presses = 0;
let timer = 0;
let noRoute = false;

function set(next: Partial<State>) {
  state = { ...state, ...next };
  watchers.forEach((watch) => watch());
}

export const busyStore = {
  get: () => state,
  watch(watcher: () => void) {
    watchers.add(watcher);
    return () => watchers.delete(watcher);
  },
};

function schedule(delay?: number) {
  window.clearTimeout(timer);
  timer = 0;
  if (noRoute) return;
  const wait = delay ?? (presses > 0 ? IN_FLIGHT_MS : state.answer?.busy ? STILL_BUSY_MS : 0);
  if (wait) timer = window.setTimeout(ask, wait);
}

async function ask() {
  timer = 0;
  try {
    const reply = await fetch("/api/busy", { credentials: "same-origin", headers: { Accept: "application/json" }, cache: "no-store" });
    // the body is always read to the end, so the request is finished (a request left open keeps a browser test waiting)
    const text = await reply.text().catch(() => "");
    if (reply.status === 404) {
      noRoute = true;
      set({ answer: null });
      return;
    }
    if (reply.status === 401) {
      set({ answer: null }); // the press itself will say that the sign-in ended
      return;
    }
    let data: Busy | null = null;
    try {
      data = JSON.parse(text) as Busy;
    } catch {
      data = null;
    }
    set({ answer: data && data.busy ? data : null });
  } catch {
    // the service did not answer: the link says so (api.ts); ask again on the next beat
  }
  schedule();
}

/** While `pending` (a press that builds the list is in flight), the service's answer to "what is being built now";
    null before the first answer, when nothing is being built, or when this copy cannot say. */
export function useBusy(pending: boolean): Busy | null {
  useEffect(() => {
    if (!pending) return;
    presses += 1;
    if (!timer) schedule(FIRST_MS);
    return () => {
      presses -= 1;
      if (presses === 0) {
        // the press is answered: what it said replaces the progress, and the line on the top edge goes
        set({ answer: null });
        schedule();
      }
    };
  }, [pending]);
  return useSyncExternalStore(busyStore.watch, () => busyStore.get().answer);
}

/** A receipt that draws the progress itself says so while it is on the screen; the frame's busy line then waits. */
export function useInSight(ref: RefObject<HTMLElement>, on: boolean) {
  const counted = useRef(false);
  useEffect(() => {
    const el = ref.current;
    if (!on || !el || typeof IntersectionObserver === "undefined") return;
    const seen = new IntersectionObserver(([entry]) => {
      const now = entry.isIntersecting;
      if (now !== counted.current) {
        counted.current = now;
        set({ inSight: state.inSight + (now ? 1 : -1) });
      }
    });
    seen.observe(el);
    return () => {
      seen.disconnect();
      if (counted.current) {
        counted.current = false;
        set({ inSight: state.inSight - 1 });
      }
    };
  }, [ref, on]);
}
