import type { ReactNode } from "react";

import type { MarkKind } from "./Icons";

export type { MarkKind } from "./Icons";

/** One of the six marks of look B (act a target, push a double chevron, find a magnifier, last_call a circular
    arrow, changed a triangle, rest a pause), in its need's colour. Never alone: the word beside it is what is read
    (the mark is hidden from a screen reader). The symbols are drawn once by <Symbols />. */
export function Mark({ kind, className }: { kind: MarkKind; className?: string }) {
  return (
    <svg className={className ? `mark ${className}` : "mark"} data-kind={kind} aria-hidden="true" focusable="false">
      <use href={`#n-${kind}`} />
    </svg>
  );
}

/** An attention word with its mark: "◐ Verify". The word is Python's; the pencil comes from data-kind. */
export function MarkWord({ kind, children, className }: { kind: MarkKind; children: ReactNode; className?: string }) {
  return (
    <span className={className ? `mark-word ${className}` : "mark-word"} data-kind={kind}>
      <Mark kind={kind} />
      {children}
    </span>
  );
}

/** Any other word in a thin frame. Dashed when it is inferred, an estimate, a draft or a forecast. `size="l"`: the
    forecast's own tag ("Forecast · may be wrong"), set larger on a raised ground. */
export function Tag({ children, inferred, icon, size }: { children: ReactNode; inferred?: boolean; icon?: ReactNode; size?: "s" | "l" }) {
  return (
    <span className={["tag", inferred && "tag-inferred", size === "l" && "tag-l"].filter(Boolean).join(" ")}>
      {icon}
      {children}
    </span>
  );
}
