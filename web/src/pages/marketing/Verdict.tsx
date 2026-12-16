import "./verdict.css";

import { Icon, type IconName } from "../../ui";

// A marketing program's verdict in look B (Marketing and Overview, November 30, 2026): a drawing and the verdict's
// word, coloured by Python's key (`verdict_kind`: increase, continue, reduce, stop, insufficient). The word is
// Python's and is always drawn beside the colour; the drawing is decoration (hidden from a screen reader).
const DRAWING: Record<string, IconName> = {
  increase: "trend-up",
  continue: "trend-flat",
  reduce: "trend-down",
  stop: "stop",
  insufficient: "confidence-0",
};

export function Verdict({ kind, word }: { kind: string; word: string }) {
  const drawing = DRAWING[kind];
  return (
    <span className="verdict" data-verdict={kind || undefined}>
      {drawing && <Icon name={drawing} />}
      {word}
    </span>
  );
}
