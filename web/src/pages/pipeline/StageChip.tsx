// A stage as one small chevron, drawn by Python's stage key (Pipeline's lines, For the partners' tables and tags).
// Kept beside Pipeline, the page that drew it first; a candidate for web/src/ui/ at the join.
import "./stage-chip.css";

import { Icon } from "../../ui";

/** `short`: the word drawn ("Interested"); `full`: Python's long label ("Identified — interested"), said to a screen
    reader and shown when pointed at, when it differs. Reached stages are quiet, the open pursuit's stages washed in
    the accent, Verbal win underlined in it, Signed with its tick; Stalled and Closed lost are off the way to a
    signature, so they are plain outlined chips, not chevrons. */
export function StageChip({ stageKey, short, full }: { stageKey: string; short: string; full?: string }) {
  const long = Boolean(full && full !== short);
  return (
    <span className="sg-chip" data-stage={stageKey || undefined} title={long ? full : undefined}>
      {stageKey === "signed" && <Icon name="done-ring" />}
      <span aria-hidden={long || undefined}>{short}</span>
      {long && <span className="unseen">{full}</span>}
    </span>
  );
}
