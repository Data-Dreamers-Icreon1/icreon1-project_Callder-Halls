import { Component, createRef, type KeyboardEvent, type ReactNode, useId, useRef, useState } from "react";
import { Link } from "react-router";

import type { MarkKind } from "./Icons";
import { Mark } from "./Mark";
import { lessMovement } from "./pictures/common";

export interface CubeGroup {
  kind: MarkKind;
  /** the group's words, Python's: "2 to act" */
  word: string;
  /** the companies in the group, in Python's order */
  ids: string[];
  /** the group's count and its one word, when Python sends them apart ("2", "Act"): drawn as look B draws them, the
      count strong and the word in the need's colour. Without them the group's `word` is drawn whole */
  n?: number;
  heading?: string;
}

export interface CubeStripProps {
  /** Today's `strip` for the review date shown: its label, its groups, and the cubes whose need changed since the
      review date before (`dot_ids`, or `moved` as the service named it first; empty on the first date) */
  strip: { label: string; groups: CubeGroup[]; moved?: string[]; dot_ids?: string[] };
  /** "Changed since the review date before" (`strip.dot_title`, or `labels.moved`): the dot's title and accessible name */
  movedLabel: string;
  /** the companies' names by id (from the same answer): each cube's name */
  names?: Record<string, string>;
  /** where a group's words lead: its lane (default `#band-<kind>`, NeedBand's id) */
  hrefFor?: (kind: MarkKind) => string;
  /** where a cube leads: its company's page. The cubes are then links: one Tab stop for the whole picture, the
      arrows walk the cubes, and the company's name shows over the cube that is pointed at or has the focus. Left
      out, the cubes are a picture only (the words under each group say it) */
  companyHref?: (id: string) => string;
  /** draw each kind's mark inside its lit cubes */
  glyphs?: boolean;
  /** draw each kind's mark before its group's words (look B does; pass false to leave it out) */
  marks?: boolean;
  /** a name for this strip (Today: "today"): its places are kept when it is taken off the page, so the strip drawn
      next under the same name shuffles from them, even when the page drew its waiting state in between (a new review
      date's answer is a new query). Leave it out where two strips are drawn at once. */
  memory?: string;
}

const SHUFFLE_MS = 600; // --t-fill
const APART_MS = 12; // one cube after another
const MOST_APART_MS = 320; // the last one starts no later than this
const EASE = "cubic-bezier(0.2, 0, 0, 1)"; // --e-move

/** The cubes (look B's living map of the week): one per company. The companies that need the person are large lit
    cubes in their need's colour; the ones on Hold are small grey cubes. Under each group stand its mark, its count
    and its word, as a link to its lane. When a new answer arrives (a week's package added, another review date) the
    cubes shuffle into their new places, once: each cube travels from where it was drawn to its new place (FLIP, Web
    Animations), and a new one grows in; the first time in a visit they rise into place, group by group. Nothing
    travels for a person who asked for less movement. A small violet dot breathes above each cube whose need changed
    since the review date before, named for a screen reader with Python's words. Only the date shown: never a row of
    cubes for every earlier week. With `memory`, a strip taken off the page and drawn again (the page's waiting state
    in between) still shuffles from where its cubes were. */
export function CubeStrip({ strip, movedLabel, names, hrefFor, companyHref, glyphs, marks = true, memory }: CubeStripProps) {
  const moved = new Set(strip.dot_ids ?? strip.moved ?? []);
  const signature = strip.groups.map((group) => `${group.kind}:${group.ids.join(",")}`).join("|");
  const base = useId();
  // one Tab stop for the whole picture (RULES.md rule 31): the cube that had the focus last, or the first
  const order = strip.groups.flatMap((group) => group.ids);
  const [stop, setStop] = useState<string | null>(null);
  const tabStop = stop && order.includes(stop) ? stop : order[0];
  const root = useRef<HTMLDivElement>(null);
  const onArrow = (event: KeyboardEvent<HTMLDivElement>) => {
    if (!companyHref || event.metaKey || event.ctrlKey || event.altKey) return;
    if (!["ArrowRight", "ArrowLeft", "Home", "End"].includes(event.key)) return;
    const now = (event.target as HTMLElement).closest<HTMLElement>("[data-cube]")?.dataset.cube;
    const from = now ? order.indexOf(now) : -1;
    if (from < 0) return;
    event.preventDefault();
    const to = event.key === "ArrowRight" ? from + 1 : event.key === "ArrowLeft" ? from - 1 : event.key === "Home" ? 0 : order.length - 1;
    const next = order[Math.max(0, Math.min(order.length - 1, to))];
    setStop(next);
    root.current?.querySelector<HTMLElement>(`[data-cube="${CSS.escape(next)}"]`)?.focus();
  };
  return (
    <Shuffle signature={signature} label={strip.label} memory={memory} onKeyDown={onArrow} box={root}>
      {strip.groups.map((group) => {
        const wordId = `${base}-${group.kind}`;
        return (
          <div className="cube-group" data-kind={group.kind} key={group.kind}>
            <span className="cube-row">
              {group.ids.map((id) => {
                const name = names?.[id];
                const dot = moved.has(id);
                const dotId = `${base}-dot-${id}`;
                const inside = (
                  <>
                    {glyphs && <CubeGlyph kind={group.kind} />}
                    {dot && <span className="cube-dot" id={dotId} role="img" aria-label={movedLabel} title={movedLabel} />}
                  </>
                );
                if (companyHref) {
                  const nameId = `${base}-name-${id}`;
                  return (
                    <Link
                      className={dot ? "cube is-moved" : "cube"}
                      data-cube={id}
                      key={id}
                      to={companyHref(id)}
                      state={{ from: id }}
                      tabIndex={id === tabStop ? 0 : -1}
                      aria-labelledby={[name ? nameId : "", wordId, dot ? dotId : ""].filter(Boolean).join(" ")}
                      onFocus={() => setStop(id)}
                    >
                      {inside}
                      {name && (
                        <span className="cube-tip" id={nameId}>
                          {name}
                        </span>
                      )}
                    </Link>
                  );
                }
                if (dot) {
                  return (
                    <span className="cube is-moved" data-cube={id} key={id} title={name}>
                      {name && <span className="unseen">{name}</span>}
                      {inside}
                    </span>
                  );
                }
                return (
                  <span className="cube" data-cube={id} key={id} title={name} aria-hidden="true">
                    {inside}
                  </span>
                );
              })}
            </span>
            <a className="cube-word" id={wordId} href={hrefFor ? hrefFor(group.kind) : `#band-${group.kind}`}>
              {marks && <Mark kind={group.kind} />}
              {group.n !== undefined && group.heading ? (
                <>
                  <b>{group.n}</b>
                  <span>{group.heading}</span>
                </>
              ) : (
                group.word
              )}
            </a>
          </div>
        );
      })}
    </Shuffle>
  );
}

function CubeGlyph({ kind }: { kind: MarkKind }) {
  return (
    <svg className="cube-glyph" aria-hidden="true" focusable="false">
      <use href={`#n-${kind}`} />
    </svg>
  );
}

type Places = Map<string, { x: number; y: number }>;

/** The last places of each named strip taken off the page (CubeStripProps.memory), with its answer and its width. */
const kept = new Map<string, { signature: string; width: number; places: Places }>();

/** Where each cube is drawn now, from the strip's top left corner (a cube still travelling is where it is seen). */
function measure(root: HTMLElement): Places {
  const origin = root.getBoundingClientRect();
  const places: Places = new Map();
  root.querySelectorAll<HTMLElement>("[data-cube]").forEach((cube) => {
    const box = cube.getBoundingClientRect();
    places.set(cube.dataset.cube ?? "", { x: box.left - origin.left, y: box.top - origin.top });
  });
  return places;
}

/** The strips that have risen into place in this visit, by name: a strip settles once, the first time it is drawn. */
const settled = new Set<string>();

/** The strip's box. A class, for getSnapshotBeforeUpdate: the cubes are measured just before React changes them. */
class Shuffle extends Component<{ signature: string; label: string; memory?: string; children: ReactNode; onKeyDown?: (event: KeyboardEvent<HTMLDivElement>) => void; box?: { current: HTMLDivElement | null } }> {
  private root = createRef<HTMLDivElement>();

  componentDidMount() {
    const root = this.root.current;
    if (this.props.box) this.props.box.current = root;
    const before = this.props.memory ? kept.get(this.props.memory) : undefined;
    const name = this.props.memory ?? "";
    if (root && !settled.has(name) && moving()) {
      // the first drawing in a visit: the cubes rise into place, group by group (motion.css, .cubes-settle)
      settled.add(name);
      root.classList.add("cubes-settle");
      return;
    }
    if (!root || !before || before.signature === this.props.signature) return;
    // a strip drawn at another width: its places say nothing about this one's
    if (Math.abs(before.width - root.getBoundingClientRect().width) > 1 || !moving()) return;
    this.travel(before.places);
  }

  getSnapshotBeforeUpdate(before: Readonly<{ signature: string }>): Places | null {
    if (before.signature === this.props.signature || !this.root.current || !moving()) return null;
    return measure(this.root.current);
  }

  componentDidUpdate(_before: unknown, _state: unknown, was: Places | null) {
    if (was) this.travel(was);
  }

  componentWillUnmount() {
    const root = this.root.current;
    if (this.props.memory && root) kept.set(this.props.memory, { signature: this.props.signature, width: root.getBoundingClientRect().width, places: measure(root) });
  }

  /** Each cube travels from where it was drawn to its place now; a cube that was not drawn before grows in. */
  private travel(was: Places) {
    const root = this.root.current;
    if (!root) return;
    const cubes = [...root.querySelectorAll<HTMLElement>("[data-cube]")];
    root.classList.remove("cubes-settle"); // a strip that changes while it still rises travels from where it is
    cubes.forEach((cube) => cube.getAnimations().forEach((running) => running.cancel()));
    const here = measure(root);
    let order = 0;
    cubes.forEach((cube) => {
      const id = cube.dataset.cube ?? "";
      const to = here.get(id);
      if (!to) return;
      const from = was.get(id);
      const delay = Math.min(MOST_APART_MS, order * APART_MS);
      if (!from) {
        order += 1;
        cube.animate([{ opacity: 0, transform: "scale(0.6)" }, { opacity: 1, transform: "none" }], { duration: SHUFFLE_MS, delay, easing: EASE, fill: "backwards" });
        return;
      }
      const dx = from.x - to.x;
      const dy = from.y - to.y;
      if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5) return;
      order += 1;
      cube.animate([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "none" }], { duration: SHUFFLE_MS, delay, easing: EASE, fill: "backwards" });
    });
  }

  render() {
    return (
      // .cubes-box: the strip fits the width of its own place (a container query), wherever a page puts it.
      // The arrows walk the cubes when they are links (one Tab stop): a key handler on the group, not a control itself.
      // eslint-disable-next-line jsx-a11y/no-static-element-interactions
      <div className="cubes-box">
        <div className="cubes" role="group" aria-label={this.props.label} ref={this.root} onKeyDown={this.props.onKeyDown}>
          {this.props.children}
        </div>
      </div>
    );
  }
}

/** Whether the cubes may travel: not for a person who asked for less movement, nor in a browser without Web Animations. */
function moving(): boolean {
  return !lessMovement() && typeof Element.prototype.animate === "function";
}
