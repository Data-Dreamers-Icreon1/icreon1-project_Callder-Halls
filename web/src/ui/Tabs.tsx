import { type KeyboardEvent, type ReactNode, useId, useRef } from "react";

import { Boundary } from "./Broken";

export interface TabItem {
  /** Python's key for the panel (the panel is picked by key, never by position) */
  key: string;
  /** its name, as Python wrote it */
  name: string;
  /** a drawing in front of the name (Background and proof), hidden from a screen reader */
  icon?: ReactNode;
}

/** Tabs (W3C tabs pattern, automatic): a row of words on a rule; the chosen one in ink with a thick line. Tab enters
    the row on the chosen tab; Arrow Left / Right move between tabs (and choose), Home / End go to the ends. The panel
    has its own error boundary, so a panel that breaks leaves the page. */
export function Tabs({ label, tabs, chosen, onChoose, children }: { label: string; tabs: TabItem[]; chosen: string; onChoose: (key: string) => void; children: ReactNode }) {
  const base = useId();
  const row = useRef<HTMLDivElement>(null);
  const at = Math.max(0, tabs.findIndex((tab) => tab.key === chosen));
  const go = (index: number) => {
    const next = tabs[(index + tabs.length) % tabs.length];
    onChoose(next.key);
    row.current?.querySelector<HTMLButtonElement>(`[data-key="${CSS.escape(next.key)}"]`)?.focus();
  };
  const onKey = (event: KeyboardEvent) => {
    const moves: Record<string, number> = { ArrowLeft: at - 1, ArrowRight: at + 1, Home: 0, End: tabs.length - 1 };
    if (!(event.key in moves) || event.altKey || event.ctrlKey || event.metaKey) return;
    event.preventDefault();
    go(moves[event.key]);
  };
  const tabId = (key: string) => `${base}-tab-${key}`;
  return (
    <>
      <div className="tabs" role="tablist" aria-label={label} ref={row} onKeyDown={onKey}>
        {tabs.map((tab) => (
          <button
            key={tab.key}
            type="button"
            role="tab"
            className={tab.key === chosen ? "tab on" : "tab"}
            id={tabId(tab.key)}
            data-key={tab.key}
            data-label={tab.name}
            aria-selected={tab.key === chosen}
            aria-controls={`${base}-panel`}
            tabIndex={tab.key === chosen ? 0 : -1}
            onClick={() => onChoose(tab.key)}
          >
            {tab.icon}
            {tab.name}
          </button>
        ))}
      </div>
      <div className="tab-panel" role="tabpanel" id={`${base}-panel`} aria-labelledby={tabId(tabs[at]?.key ?? chosen)} tabIndex={0}>
        <Boundary at={`tab ${chosen}`} resetKey={chosen}>
          {children}
        </Boundary>
      </div>
    </>
  );
}

export interface SegOption {
  key: string;
  /** the words shown (or a drawn arrow, with `name` for its accessible name) */
  label: ReactNode;
  /** the accessible name when the label is a drawing ("The review date before"), Python's words */
  name?: string;
  /** a word said when it is pointed at, Python's */
  title?: string;
  /** cannot be chosen now (aria-disabled: it keeps the focus if it had it) */
  disabled?: boolean;
  /** a plain press beside the choices (‹ and › on Today): it is never "pressed" itself */
  press?: boolean;
}

/** A switch between a few choices (the review dates on Today, the period on For the partners): plain buttons with
    aria-pressed. Tab moves between them; no arrow key does anything (the clicker). */
export function Seg({ label, options, chosen, onChoose }: { label: string; options: SegOption[]; chosen: string | null; onChoose: (key: string) => void }) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map((option) => (
        <button
          key={option.key}
          type="button"
          aria-pressed={option.press ? undefined : option.key === chosen}
          aria-label={option.name}
          aria-disabled={option.disabled || undefined}
          title={option.title}
          onClick={() => {
            if (!option.disabled && (option.press || option.key !== chosen)) onChoose(option.key);
          }}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
