import type { ReactNode } from "react";

// The drawings of the product, all inline (nothing is fetched). Three kinds:
//  - the six marks of Today's words in look B (#n-act ... #n-rest: a target, a double chevron, a magnifier, a circular
//    arrow, a pause, a triangle; 24 px grid, one 1.8 px line), used by ui/Mark.tsx and everything that draws a need;
//  - the same six as the earlier look drew them (#m-act ... #m-rest, 16 px grid, solid shapes): only the pages that
//    are not rebuilt yet draw these (web/src/Monday.tsx, Account.tsx); the lead takes them out with those pages;
//  - the icon set (#i-mail, #i-phone, ...; 24 px grid, one line), used by <Icon name="mail" />.
// All are in the sprite (<Symbols />, drawn once by the app). A drawing is a picture of a word Python wrote: the word
// is beside it (the drawing is then hidden from a screen reader), or is its accessible name (<Icon label="Email" />).

/** Look B's six marks (24x24, drawn with the icon set's own line): Act a target, Push a double chevron, Verify a
    magnifier, Revive a circular arrow, Changed a triangle, Hold a pause. Their colour is the need's own word colour
    (--ci of the element they are drawn in, data-kind), never set here. */
const NEEDS = {
  act: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <circle cx="12" cy="12" r="4.5" />
      <circle cx="12" cy="12" r="1" fill="currentColor" />
    </>
  ),
  push: <path d="M5 6l6 6-6 6M12 6l6 6-6 6" />,
  find: (
    <>
      <circle cx="10.5" cy="10.5" r="6" />
      <path d="M15 15l5 5" />
    </>
  ),
  last_call: <path d="M4 12a8 8 0 1 0 2.4-5.7M4 4v4.5h4.5" />,
  changed: <path d="M12 4.5l8 14H4z" />,
  rest: <path d="M9 6v12M15 6v12" />,
};

/** The six marks (16x16): Act ●, Push ▶, Verify ◐, Revive ↺, Changed △, Hold –. Their colour is the pencil of the
    element they are drawn in (data-kind), never set here. */
const MARKS = {
  act: <circle cx="8" cy="8" r="5.5" fill="currentColor" />,
  push: <path d="M4 2.5 13 8 4 13.5Z" fill="currentColor" />,
  find: (
    <>
      <circle cx="8" cy="8" r="5.6" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <path d="M8 2.4a5.6 5.6 0 0 0 0 11.2Z" fill="currentColor" />
    </>
  ),
  last_call: (
    <>
      <path d="M12.6 8.6A4.8 4.8 0 1 1 11 4.4" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
      <path d="M11.8 1.6 11.4 5 8 4.6" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    </>
  ),
  changed: <path d="M8 2.8 13.6 12.8H2.4Z" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />,
  rest: <path d="M3 8h10" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />,
};

/** THE ICON SET. One hand drew all of it: a 24 px grid, one 2 px line with round ends and round corners, no fill
    (a filled shape only where the fill is the meaning: the bars of the confidence, a dot), drawn in the colour of the
    words beside it (currentColor). The line's style is set once (styles/base.css, .icon), never on a drawing.
    A drawing stands for a word Python wrote: the word is beside it, or is its accessible name (<Icon label>). */
const dot = (cx: number, cy: number, r = 1.15) => <circle cx={cx} cy={cy} r={r} fill="currentColor" stroke="none" />;
const bubble = "M4 5h16v11h-8.2L7.5 19.8V16H4Z";
const sheetOutline = "M6 3h8.5L18 6.5V21H6ZM14.5 3v3.5H18";
const pencil = "M4.8 19.2l.9-4L16.2 4.7l3.1 3.1L8.8 18.3ZM14.2 6.7l3.1 3.1";
const ring = <circle cx="12" cy="12" r="8.6" />;
/** a bar of the confidence: solid when it counts, an outline when it does not (never by colour alone) */
const bar = (x: number, top: number, on: boolean) =>
  on ? <rect x={x} y={top} width="4" height={20 - top} rx="1" fill="currentColor" /> : <rect x={x} y={top} width="4" height={20 - top} rx="1" strokeWidth="1.4" opacity="0.55" />;
const bars = (n: number) => (
  <>
    {bar(3.5, 14, n >= 1)}
    {bar(10, 9.5, n >= 2)}
    {bar(16.5, 5, n >= 3)}
  </>
);

const ICONS = {
  // ---- how a person is reached
  mail: (
    <>
      <rect x="3.5" y="5.5" width="17" height="13" rx="2" />
      <path d="M4 7l8 6 8-6" />
    </>
  ),
  phone: <path d="M6.5 4h3l1.5 4-2 1.5a10 10 0 0 0 5.5 5.5l1.5-2 4 1.5v3a2 2 0 0 1-2 2A15 15 0 0 1 4.5 6a2 2 0 0 1 2-2z" />,
  meeting: (
    <>
      <rect x="3.5" y="5" width="17" height="15" rx="2" />
      <path d="M8 3v4M16 3v4M3.5 10h17" />
    </>
  ),
  note: <path d="M5 4h14v10.5L13.5 20H5ZM19 14.5h-5.5V20M8.5 8.8h7M8.5 12.3h4" />,
  letter: <path d="M3.5 10 12 4l8.5 6v9.5h-17ZM3.9 10.4 12 15.6l8.1-5.2" />,
  message: <path d={`${bubble}M8 9h8M8 12.3h4.5`} />,
  building: <path d="M5 20.5V5l7-2 7 2v15.5M3 20.5h18M9 8.5h1.2M13.8 8.5H15M9 12.3h1.2M13.8 12.3H15M10.4 20.5v-4h3.2v4" />,
  person: (
    <>
      <circle cx="12" cy="8" r="3.6" />
      <path d="M4.8 20c.7-4.1 3.5-6.2 7.2-6.2s6.5 2.1 7.2 6.2" />
    </>
  ),
  people: (
    <>
      <circle cx="9" cy="8.2" r="3.2" />
      <path d="M2.8 20c.6-3.8 3-5.7 6.2-5.7s5.6 1.9 6.2 5.7M15.6 5.3a3.2 3.2 0 0 1 0 5.8M17.6 14.7c1.9.8 3.1 2.6 3.6 5.3" />
    </>
  ),
  // ---- what a record is
  proposal: <path d={`${sheetOutline}M9 10.5h4M11.5 16.5h9M17.5 13.5l3 3-3 3`} />,
  guard: <path d="M12 3.2 19 5.8v5.4c0 4.4-2.8 7.7-7 9.6-4.2-1.9-7-5.2-7-9.6V5.8ZM8.8 11.9l2.3 2.3 4.2-4.7" />,
  "verbal-yes": <path d={`${bubble}M8.7 10.5l2.3 2.3 4.3-4.7`} />,
  signed: <path d="M3 20.5h18M4 16.2c1.6-4.4 3.4-7 4.8-6.4 1.5.7-1.7 6-.2 6.4 1.3.4 2-3 3.4-3 1.1 0 .6 2.2 1.8 2.3.8 0 1.2-.8 2-1.3M15.6 9.6l4.2-4.2 1.8 1.8-4.2 4.2-2.3.5Z" />,
  lost: (
    <>
      {ring}
      <path d="M9 9l6 6M15 9l-6 6" />
    </>
  ),
  stalled: (
    <>
      {ring}
      <path d="M10 8.8v6.4M14 8.8v6.4" />
    </>
  ),
  wait: <path d="M7 3.5h10M7 20.5h10M8.2 3.5v3L12 12l3.8-5.5v-3M8.2 20.5v-3L12 12l3.8 5.5v3" />,
  // the voice note: a microphone, and the square that stops it
  mic: (
    <>
      <rect x="8.6" y="3" width="6.8" height="11" rx="3.4" />
      <path d="M5.4 11.2a6.6 6.6 0 0 0 13.2 0M12 17.8V21M8.6 21h6.8" />
    </>
  ),
  stop: <rect x="6" y="6" width="12" height="12" rx="2.2" fill="currentColor" stroke="none" />,
  record: <path d="M4 5.5h16v13H4ZM4 10h16M4 14.2h16M9.5 10v8.5" />,
  web: (
    <>
      {ring}
      <path d="M3.4 12h17.2M12 3.4c3.2 3.4 3.2 13.8 0 17.2M12 3.4c-3.2 3.4-3.2 13.8 0 17.2" />
    </>
  ),
  outreach: <path d="M3.5 9.8v4.4h3.2l7.8 4.3V5.5L6.7 9.8ZM17.6 9.2a3.6 3.6 0 0 1 0 5.6" />,
  // ---- the labels of a company
  "trend-up": <path d="M3 17.5l6-6 4 4 7.5-8M14.5 7.5h6v6" />,
  "trend-flat": <path d="M3 12h17.5M15.5 7l5 5-5 5" />,
  "trend-down": <path d="M3 6.5l6 6 4-4 7.5 8M14.5 16.5h6v-6" />,
  "confidence-0": bars(0),
  "confidence-1": bars(1),
  "confidence-2": bars(2),
  "confidence-3": bars(3),
  quiet: (
    <>
      {ring}
      <path d="M12 7.2V12l3.4 2.1" />
    </>
  ),
  changed: <path d="M4 8h15M15 4l4 4-4 4M20 16H5M9 12l-4 4 4 4" />,
  money: (
    <>
      {ring}
      <path d="M14.6 9.4c-.5-.9-1.4-1.4-2.6-1.4-1.6 0-2.7.8-2.7 2 0 1.3 1.1 1.7 2.8 2 1.7.3 2.7.9 2.7 2.2 0 1.2-1.2 2-2.8 2-1.3 0-2.3-.6-2.8-1.6M12 6.2V8M12 16.2V17.8" />
    </>
  ),
  calendar: <path d="M4 5.5h16V20H4ZM4 10h16M8 3.2v4M16 3.2v4" />,
  forecast: (
    <>
      <path d="M4 4v16h16.5M7.5 15.5l3.3-4 2.7 2" />
      <path d="M13.5 13.5 19.5 6" strokeDasharray="0.1 3.3" />
      <path d="M16.5 6h3v3" />
    </>
  ),
  tone: <path d="M3 12h2.5l2-5 3.5 10 3-8 2 5 1.5-2H21" />,
  // ---- what a person can do
  "ask-ai": <path d="M10.5 5c.7 4.1 2.9 6.3 7 7-4.1.7-6.3 2.9-7 7-.7-4.1-2.9-6.3-7-7 4.1-.7 6.3-2.9 7-7ZM18.5 3v4M16.5 5h4" />,
  spark: <path d="M12 3.5c.8 5 3.5 7.7 8.5 8.5-5 .8-7.7 3.5-8.5 8.5-.8-5-3.5-7.7-8.5-8.5 5-.8 7.7-3.5 8.5-8.5Z" />,
  "write-back": <path d={`${pencil}M13 20h7.5`} />,
  pen: <path d={pencil} />,
  "prepare-call": <path d="M5.5 5h13v16h-13ZM9 5V3.2h6V5M8.3 10.3l1.2 1.2 2-2.4M14 10.5h2.2M8.3 15.3l1.2 1.2 2-2.4M14 15.5h2.2" />,
  sheet: <path d={`${sheetOutline}M9 11h6M9 14.3h6M9 17.6h3.5`} />,
  down: <path d="M12 4v11M7.5 10.8 12 15.3l4.5-4.5M5 20h14" />,
  up: <path d="M12 15.5v-11M7.5 9 12 4.5 16.5 9M5 20h14" />,
  print: <path d="M7 9V3.8h10V9M7 17.5H4.5v-8.5h15v8.5H17M7 14h10v6.2H7Z" />,
  package: <path d="M3.5 8 12 3.8 20.5 8v8L12 20.2 3.5 16ZM3.5 8l8.5 4.2L20.5 8M12 12.2v8" />,
  find: (
    <>
      <circle cx="10.5" cy="10.5" r="6.3" />
      <path d="M15.2 15.2 20.5 20.5" />
    </>
  ),
  info: (
    <>
      {ring}
      <path d="M12 11v5.5" />
      {dot(12, 7.7)}
    </>
  ),
  alert: (
    <>
      {ring}
      <path d="M12 7.2v6" />
      {dot(12, 16.3)}
    </>
  ),
  // ---- the frame's own
  check: <path d="M4.5 12.8l4.8 4.8L19.5 6.8" />,
  done: <path d="M5 12.6l4.5 4.5L19 7.2" />,
  close: <path d="M6 6l12 12M18 6 6 18" />,
  back: <path d="M15 5.5 8.5 12l6.5 6.5" />,
  fwd: <path d="M9 5.5 15.5 12 9 18.5" />,
  "chev-down": <path d="M6 9.3l6 6 6-6" />,
  "chev-right": <path d="M9.3 6l6 6-6 6" />,
  plug: <path d="M8.5 3v5M15.5 3v5M5.5 8h13v3.8a6.5 6.5 0 0 1-13 0ZM12 18.3v3.2" />,
  redo: <path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3M19.3 3.3v4.4h-4.4" />,
  list: <path d="M3.5 6h17M3.5 12h11.5M3.5 18h7" />,
  pie: <path d="M12 3.4a8.6 8.6 0 1 1-8.6 8.6H12ZM12 3.4a8.6 8.6 0 0 1 8.6 8.6" />,
  chart: <path d="M4.5 20v-6M9.5 20V8M14.5 20v-8.5M19.5 20V4.5" />,
  data: (
    <>
      <ellipse cx="12" cy="6.2" rx="7.5" ry="3" />
      <path d="M4.5 6.2v11.6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3V6.2M4.5 12c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3" />
    </>
  ),
  // ---- look B: the header and the theme
  "sign-out": <path d="M14 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4M10 16l-4-4 4-4M6 12h10" />,
  sun: (
    <>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M5.5 18.5l1.7-1.7M16.8 7.2l1.7-1.7" />
    </>
  ),
  moon: <path d="M20 14.2A8.3 8.3 0 0 1 9.8 4a8.3 8.3 0 1 0 10.2 10.2Z" />,
  shield: <path d="M12 3.5l7 3v5c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9v-5z" />,
  clock: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M12 7.5V12l3 2" />
    </>
  ),
  quote: <path d="M5 12h4v6H5zM5 12c0-3 1-5 4-6M14 12h4v6h-4zM14 12c0-3 1-5 4-6" />,
  keys: (
    <>
      <rect x="3" y="6.5" width="18" height="11" rx="2" />
      <path d="M7 10.2h.01M10.3 10.2h.01M13.7 10.2h.01M17 10.2h.01M8 14h8" />
    </>
  ),
  "chev-up": <path d="M6 14.7l6-6 6 6" />,
  "done-ring": (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M8 12.5l2.7 2.7L16.5 9.5" />
    </>
  ),
  "nav-today": (
    <>
      <rect x="4" y="4" width="16" height="16" rx="3" />
      <path d="M8 12h8M8 8.5h8M8 15.5h5" />
    </>
  ),
  "nav-pipeline": <path d="M4 6h16M6 12h12M9 18h6" />,
  "nav-account": <path d="M4 20h16M6 20V9l6-4 6 4v11M10 20v-5h4v5" />,
  "nav-partners": (
    <>
      <circle cx="9" cy="9" r="3.2" />
      <circle cx="16.5" cy="10.5" r="2.6" />
      <path d="M3.5 19a5.5 5.5 0 0 1 11 0M14.5 19a4.2 4.2 0 0 1 6.5-3.5" />
    </>
  ),
  today: (
    <>
      <path d="M4 5.5h16V20H4ZM4 10h16M8 3.2v4M16 3.2v4" />
      <rect x="7" y="12.6" width="4" height="4" rx="0.6" fill="currentColor" stroke="none" />
    </>
  ),
};


export type MarkKind = keyof typeof MARKS;
export type IconName = keyof typeof ICONS;
export const MARK_KINDS = Object.keys(MARKS) as MarkKind[];
export const ICON_NAMES = Object.keys(ICONS) as IconName[];

/** Is this word from Python the name of a drawing? (A name the set does not hold draws nothing.) */
export function isIcon(name: string | null | undefined): name is IconName {
  return Boolean(name) && Object.prototype.hasOwnProperty.call(ICONS, name as string);
}

/** The sprite: every mark (look B's #n-…, the earlier look's #m-…) and icon as a <symbol>, drawn once at the top of the app. */
export function Symbols() {
  return (
    <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true" focusable="false">
      <defs>
        {Object.entries(MARKS).map(([kind, drawing]) => (
          <symbol key={kind} id={`m-${kind}`} viewBox="0 0 16 16">
            {drawing}
          </symbol>
        ))}
        {Object.entries(NEEDS).map(([kind, drawing]) => (
          <symbol key={kind} id={`n-${kind}`} viewBox="0 0 24 24">
            {drawing}
          </symbol>
        ))}
        {Object.entries(ICONS).map(([name, drawing]) => (
          <symbol key={name} id={`i-${name}`} viewBox="0 0 24 24">
            {drawing}
          </symbol>
        ))}
      </defs>
    </svg>
  );
}

/** One icon, at the size of the words beside it. With `label` (Python's word) it is a picture with that name, and the
    word shows when it is pointed at; without, its word stands beside it and the drawing is hidden from a screen
    reader. `size` in px for a place that is not text. */
export function Icon({ name, className, label, size }: { name: IconName; className?: string; label?: string; size?: number }) {
  const classes = className ? `icon ${className}` : "icon";
  const box = size ? { width: size, height: size } : undefined;
  if (label) {
    return (
      <svg className={classes} style={box} role="img" aria-label={label} focusable="false">
        <title>{label}</title>
        <use href={`#i-${name}`} />
      </svg>
    );
  }
  return (
    <svg className={classes} style={box} aria-hidden="true" focusable="false">
      <use href={`#i-${name}`} />
    </svg>
  );
}

/** An icon by a name Python sent (a chip's `icon`, a record's `icon`): nothing when the set does not hold it. */
export function IconOf({ name, label, className, size }: { name?: string | null; label?: string; className?: string; size?: number }) {
  return isIcon(name) ? <Icon name={name} label={label} className={className} size={size} /> : null;
}

type Props = { size?: number; className?: string };
const cls = (a: string, b?: string) => (b ? `${a} ${b}` : a);

/** The AI mark: a four-point spark. It goes in front of the word "AI" wherever a page says it. */
export function Ai({ size, className }: Props) {
  return <Icon name="spark" size={size} className={cls("ai", className)} />;
}

/** A label with the AI mark in front of each "AI" in it. The text stays as Python wrote it. */
export function withAi(text: string): ReactNode {
  const parts = text.split(/\b(AI)\b/);
  if (parts.length === 1) return text;
  return parts.map((part, index) =>
    part === "AI" ? (
      <span key={index} className="ai-word">
        <Ai />
        {part}
      </span>
    ) : (
      part
    ),
  );
}

// The earlier pages' names for drawings of the set (each is one icon of it, nothing drawn apart).
const named = (name: IconName, tone?: string) =>
  function Named({ size, className }: Props) {
    return <Icon name={name} size={size} className={tone ? cls(tone, className) : className} />;
  };
export const Sheet = named("prepare-call");
export const Pencil = named("write-back");
export const Monday = named("today");
export const Pipeline = named("list");
export const Company = named("building");
export const Partners = named("pie");
export const Overview = named("chart");
export const Marketing = named("outreach");
export const OpenData = named("data");
export const Package = named("package");
export const Again = named("redo");
export const Download = named("down");
export const Upload = named("up");
/** A table the rules read whole, in part, not at all. */
export const ReadAll = named("check", "ok");
export const PartRead = named("alert", "warn");
export const NotRead = named("lost", "bad");

/** The drawing of each page in the header's menu, by the page's address (session.pages[].slug). */
const NAV: Record<string, IconName> = {
  today: "nav-today",
  pipeline: "nav-pipeline",
  account: "nav-account",
  partners: "nav-partners",
  overview: "chart",
  marketing: "outreach",
  "open-data": "data",
};

/** The mark of a page in the header's menu; nothing for a page with no mark. Hidden from a screen reader: the page's
    name stands beside it. */
export function NavMark({ slug }: { slug: string }) {
  const name = NAV[slug];
  return name ? <Icon name={name} /> : null;
}

const PAGES: Record<string, (props: Props) => ReactNode> = {
  monday: Monday,
  pipeline: Pipeline,
  account: Company,
  partners: Partners,
  overview: Overview,
  marketing: Marketing,
  "open-data": OpenData,
};

/** The mark of a page in the menu, by the page's slug; nothing for a page with no mark. */
export function PageMark({ slug }: { slug: string }) {
  const Found = PAGES[slug];
  return Found ? <Found /> : null;
}
