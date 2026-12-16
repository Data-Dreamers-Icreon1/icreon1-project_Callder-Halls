// Saying a result or a problem to a screen reader (BUILD-SPEC 2.4, 2.6). The app draws two live regions once, empty,
// and never removes them (<LiveRegions /> in ui/Frame.tsx): #live-polite (role status) for results and #live-alert
// (role alert) for problems. A component announces by writing Python's sentence into one of them; it never mounts a
// new live region with its words already inside (a reader may not hear that).

import { useCallback } from "react";

export const LIVE_POLITE = "live-polite";
export const LIVE_ALERT = "live-alert";
const CLEAR_MS = 8000; // long enough to be read out; then empty, so an old sentence is never taken for a new one
const timers = new Map<string, number>();

/** Write one sentence into a live region: `polite` for a result, `alert` for a problem. */
export function announce(text: string, tone: "polite" | "alert" = "polite") {
  const id = tone === "alert" ? LIVE_ALERT : LIVE_POLITE;
  const region = document.getElementById(id);
  if (!region || !text) return;
  window.clearTimeout(timers.get(id));
  // emptied first, then written on the next frame: the same sentence said twice is heard twice
  region.textContent = "";
  window.requestAnimationFrame(() => {
    region.textContent = text;
    timers.set(id, window.setTimeout(() => (region.textContent = ""), CLEAR_MS));
  });
}

/** The same, as a hook for components. */
export function useAnnounce() {
  return useCallback((text: string, tone: "polite" | "alert" = "polite") => announce(text, tone), []);
}
