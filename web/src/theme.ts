// The theme of the pages: look B's dark deck, or its light twin for a projector. One attribute on the page's root,
// <html data-theme="dark|light">; every colour follows it (styles/tokens.css).
//
// Who decides, in this order:
//   1. the person: the switch in the frame's line keeps their choice in this browser (localStorage, calder.theme);
//   2. Python: the first default (config/today.yaml, look > theme). The service stamps it into the page it serves, so
//      the very first paint is right, and sends it in /api/session (theme.default) for a page served another way
//      (npm run dev).
// A browser that keeps nothing (private mode, storage switched off) still switches: the choice lasts as long as the page.

import { useSyncExternalStore } from "react";

export type Theme = "dark" | "light";

const STORE = "calder.theme";
const watchers = new Set<() => void>();

function isTheme(value: unknown): value is Theme {
  return value === "dark" || value === "light";
}

/** What the person chose in this browser, or null when they never did (or the browser keeps nothing). */
export function chosenTheme(): Theme | null {
  try {
    const kept = window.localStorage.getItem(STORE);
    return isTheme(kept) ? kept : null;
  } catch {
    return null;
  }
}

/** The theme the page is drawn in now. */
export function currentTheme(): Theme {
  const now = document.documentElement.dataset.theme;
  return isTheme(now) ? now : "dark";
}

function draw(theme: Theme) {
  if (document.documentElement.dataset.theme !== theme) document.documentElement.dataset.theme = theme;
  watchers.forEach((watch) => watch());
}

/** Before the first drawing (main.tsx): the person's choice when there is one, else what Python stamped into the
    page, else the dark deck. */
export function startTheme() {
  draw(chosenTheme() ?? currentTheme());
}

/** Python's first default, from /api/session: followed only by a browser whose person has not chosen. */
export function followDefault(theme: unknown) {
  if (isTheme(theme) && !chosenTheme() && currentTheme() !== theme) draw(theme);
}

/** The switch: draw the theme and keep the choice for this browser. */
export function chooseTheme(theme: Theme) {
  try {
    window.localStorage.setItem(STORE, theme);
  } catch {
    /* a browser that keeps nothing: the choice lasts as long as the page */
  }
  draw(theme);
}

/** The theme now, for a component that draws by it (the switch itself). */
export function useTheme(): Theme {
  return useSyncExternalStore(
    (watch) => {
      watchers.add(watch);
      return () => watchers.delete(watch);
    },
    currentTheme,
    () => "dark",
  );
}
