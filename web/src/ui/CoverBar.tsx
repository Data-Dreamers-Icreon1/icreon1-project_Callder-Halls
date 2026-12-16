import { createContext, useContext, useEffect } from "react";
import { Link } from "react-router";

import { Icon } from "./Icons";

/** What a page tells the frame to draw under its line (BUILD-SPEC 2.4): its cover for leave, in Python's words, and
    whether the page has a list to skip to (Today: "Skip to the list", to #band-first). */
export interface FrameBars {
  /** "Covering for Daniel Reyes until December 14, 2026." (each line bold) */
  cover?: string[];
  /** "His companies carry his name on every page." */
  cover_note?: string;
  /** "How Daniel works and his handover sheet" */
  cover_links?: { label: string; href: string }[];
  /** the page has its first band of work at #band-first */
  list?: boolean;
}

export const BarsContext = createContext<(bars: FrameBars | null) => void>(() => undefined);

/** A page passes its bars to the frame; they go when the page goes. */
export function useFrameBars(bars: FrameBars | null) {
  const set = useContext(BarsContext);
  const key = JSON.stringify(bars ?? null);
  useEffect(() => {
    set(key === "null" ? null : (JSON.parse(key) as FrameBars));
    return () => set(null);
  }, [key, set]);
}

/** The cover bar (look B: a lane with the Push band and the drawing of people), on every page of the colleague who
    covers: Python's cover line in bold, its note, and its one link with a chevron. Nothing when the page sends no
    cover. */
export function CoverBar({ bars }: { bars: FrameBars | null }) {
  if (!bars?.cover?.length) return null;
  return (
    <div className="bar bar-cover" role="note">
      <Icon name="people" className="bar-mark" />
      {bars.cover.map((line) => (
        <b key={line}>{line}</b>
      ))}
      {bars.cover_note && <span>{bars.cover_note}</span>}
      {bars.cover_links?.map((link) => (
        <Link key={link.href} to={link.href}>
          {link.label}
          <Icon name="chev-right" />
        </Link>
      ))}
    </div>
  );
}

/** For the pages that are not rebuilt yet: their old <Cover lines={…} /> now sends the lines to the frame's cover bar
    and draws nothing in the page. A rebuilt page calls useFrameBars with its cover, cover_note and cover_links. */
export function Cover({ lines, note, links, list }: { lines?: string[]; note?: string; links?: FrameBars["cover_links"]; list?: boolean }) {
  const cover = lines?.length ? lines : undefined;
  useFrameBars(cover || list ? { cover, cover_note: (cover && note) || undefined, cover_links: cover && links?.length ? links : undefined, list } : null);
  return null;
}
