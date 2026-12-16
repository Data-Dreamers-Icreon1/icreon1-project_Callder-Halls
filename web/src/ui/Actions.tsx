import { type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from "react";

import { Boundary } from "./Broken";
import { Button } from "./Button";
import { Icon } from "./Icons";

export interface ActionItem {
  /** Python's key ("call", "ask", "write") */
  key: string;
  label: string;
  /** its whole name when `label` is Python's short word ("Write back" for "Write back what happened") */
  name?: string;
  icon?: ReactNode;
}

/** The id of the part an action opens (the page gives the Part the same id). */
export const partId = (key: string) => `part-${key}`;

/** The company's actions, in Python's order: tall buttons, in a column inside a step card and in a row elsewhere.
    Pressing one opens its part and closes another; pressing it again keeps it open (a double-click leaves it open).
    The open one is marked (a blue wash and edge). While nothing is open the first (or `primary`) is the one bright
    button, with a chevron; when a part is open, the bright button is inside it. */
export function Actions({ actions, open, onOpen, primary }: { actions: ActionItem[]; open: string | null; onOpen: (key: string) => void; primary?: string }) {
  const solid = primary ?? actions[0]?.key;
  return (
    <div className="acts">
      {actions.map((action) => (
        <Button
          key={action.key}
          kind={!open && action.key === solid ? "primary" : "secondary"}
          label={
            !open && action.key === solid ? (
              <>
                {action.label}
                <Icon name="chev-right" className="acts-go" />
              </>
            ) : (
              action.label
            )
          }
          icon={action.icon}
          aria-label={action.name}
          aria-expanded={open === action.key}
          aria-controls={partId(action.key)}
          local
          once={false}
          onPress={() => onOpen(action.key)}
        />
      ))}
    </div>
  );
}

/** A part opens downward (240 ms) and what is under it glides; with less movement it is there at once. */
export function Reveal({ children }: { children: ReactNode }) {
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const frame = window.requestAnimationFrame(() => setShown(true));
    return () => window.cancelAnimationFrame(frame);
  }, []);
  return (
    <div className={shown ? "reveal is-open" : "reveal"}>
      <div className="reveal-in">{children}</div>
    </div>
  );
}

export interface PartProps {
  /** the action's key: the part's id is partId(key), which its action button controls */
  actionKey: string;
  /** the part's heading, Python's words */
  title: string;
  /** "Close", Python's words (labels.close or words.close) */
  closeLabel: string;
  onClose: () => void;
  /** what stands in the part's bar beside its heading: its one solid button, Python's note */
  bar?: ReactNode;
  /** where the focus goes when it opens: its heading (Prepare the call, Ask AI) or nowhere, when the page puts it
      somewhere itself (Write back: the note box) */
  focus?: "heading" | "none";
  children: ReactNode;
}

/** The part an action opens, under the actions. Its bar ends with "Close"; Escape with the focus inside closes it;
    closing gives the focus back to its action button. It has its own error boundary. */
export function Part({ actionKey, title, closeLabel, onClose, bar, focus = "heading", children }: PartProps) {
  const id = partId(actionKey);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    // Reveal keeps the part hidden until its next frame, and the page grows while it opens: the heading takes the
    // focus once it is shown, and the part is brought into the window once it has opened
    let inner = 0;
    const outer = window.requestAnimationFrame(() => {
      inner = window.requestAnimationFrame(() => {
        if (focus === "heading") heading.current?.focus({ preventScroll: true });
      });
    });
    const opened = window.setTimeout(() => heading.current?.closest(".part")?.scrollIntoView({ block: "nearest" }), 300);
    return () => {
      window.cancelAnimationFrame(outer);
      window.cancelAnimationFrame(inner);
      window.clearTimeout(opened);
    };
  }, [focus]);
  const close = () => {
    const opener = document.querySelector<HTMLElement>(`[aria-controls="${id}"]`);
    onClose();
    opener?.focus();
  };
  const onKey = (event: KeyboardEvent) => {
    if (event.key !== "Escape" || event.defaultPrevented) return;
    event.preventDefault();
    close();
  };
  return (
    <Reveal>
      <section className="part" id={id} aria-labelledby={`${id}-title`} onKeyDown={onKey}>
        <div className="part-bar">
          <h3 className="part-title" id={`${id}-title`} tabIndex={-1} ref={heading}>
            {title}
          </h3>
          {bar}
          <Button className="part-close" kind="quiet" label={closeLabel} local once={false} onPress={close} />
        </div>
        <Boundary at={`part ${actionKey}`}>{children}</Boundary>
      </section>
    </Reveal>
  );
}
