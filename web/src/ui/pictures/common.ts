import { type RefObject, useEffect, useLayoutEffect, useState } from "react";

// Shared by the data pictures (BUILD-SPEC 2.11). Each picture counts nothing the page does not also say in words,
// draws itself once in a visit (.fill-once on its first showing), and never moves for a person who asked for less.

const shown = new Set<string>();

/** True the first time a picture of this name is drawn in this visit (it fills itself once), false after. */
export function useFillOnce(name: string): boolean {
  const [first] = useState(() => !shown.has(name));
  useEffect(() => {
    shown.add(name);
  }, [name]);
  return first;
}

/** Whether the person asked for less movement. */
export function lessMovement(): boolean {
  return typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

/** The width of an element in CSS pixels, kept up to date (a picture is drawn in pixels, so its words keep their
    size whatever the window's width). */
export function useWidth(ref: RefObject<HTMLElement>, fallback = 800): number {
  const [width, setWidth] = useState(fallback);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    setWidth(el.clientWidth || fallback);
    if (typeof ResizeObserver === "undefined") return;
    const watch = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width) || fallback));
    watch.observe(el);
    return () => watch.disconnect();
  }, [ref, fallback]);
  return width;
}

/** Days between two ISO dates (YYYY-MM-DD), for placing a mark on a time axis; not a count shown to anyone. */
export function dayOf(iso: string): number {
  return Date.UTC(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)) - 1, Number(iso.slice(8, 10))) / 86_400_000;
}
