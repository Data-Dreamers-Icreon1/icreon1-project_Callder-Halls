import { useEffect, useSyncExternalStore } from "react";

import { type Link, linkStore, NOT_ANSWERING } from "../api";
import type { Busy, Words } from "../types/session";
import { announce } from "./announce";
import { Button } from "./Button";
import { Icon } from "./Icons";
import { BusyPieces } from "./pictures/BusyTrack";
import { busyStore } from "./useBusy";

export function useLink() {
  return useSyncExternalStore(linkStore.watch, linkStore.get);
}

// before the session's words are read: the fallback sentence, its first sentence set as the heading
const FIRST = NOT_ANSWERING.slice(0, NOT_ANSWERING.indexOf(". ") + 1);
const REST = NOT_ANSWERING.slice(FIRST.length).trim();

const CLOCK = new Intl.DateTimeFormat("en-US", { hour: "numeric", minute: "2-digit" });

/** The time of the last answer, in hours and minutes: the one thing the page words itself (BUILD-SPEC 2.9). */
function asOf(sentence: string, at: Date | null): string {
  return at ? sentence.replace("{time}", CLOCK.format(at)) : "";
}

/** (`show`: the gallery's way to draw a state without stopping the service.)
    The service stopped (design-visual's F-stopped): a notice across the window under the frame, sticky, with the
    sentence and the way to start it again, one solid "Reload this page", and that the page asks again by itself.
    The section (role alert) is always in the page and empty until the service stops, so what it says is announced.
    When the service answers again it says so with a green edge for 2 seconds and goes. Before the session's words
    are read, the sentence is NOT_ANSWERING (api.ts) and there is no button (no word for it yet). */
export function StoppedBar({ words, show }: { words?: Words; show?: Pick<Link, "stopped" | "back"> }) {
  const live = useLink();
  const link = show ?? live;
  const on = link.stopped || link.back;
  return (
    <section className={link.back ? "stopped-bar is-back" : "stopped-bar"} role="alert" aria-labelledby={on ? "stopped-head" : undefined}>
      {link.stopped && (
        <div className="stopped-in">
          <Icon name="plug" />
          <div className="stopped-say">
            {words ? (
              <>
                <h2 id="stopped-head">{words.stopped.head}</h2>
                <p>{words.stopped.text}</p>
              </>
            ) : (
              <>
                <h2 id="stopped-head">{FIRST}</h2>
                <p>{REST}</p>
              </>
            )}
          </div>
          {words && (
            <div className="try">
              <Button kind="primary" size="l" icon={<Icon name="redo" />} label={words.reload} local once={false} onPress={() => window.location.reload()} />
              <p>{words.retry}</p>
            </div>
          )}
        </div>
      )}
      {!link.stopped && link.back && words?.back && (
        <div className="stopped-in">
          <Icon name="check" />
          <h2 id="stopped-head">{words.back}</h2>
        </div>
      )}
    </section>
  );
}

/** Above the page while the service is stopped: "What you see below is the page as it was at 7:49 PM. …" */
export function StoppedAsOf({ words, show }: { words?: Words; show?: Pick<Link, "stopped" | "answeredAt"> }) {
  const live = useLink();
  const link = show ?? live;
  if (!link.stopped || !words?.as_of) return null;
  const said = asOf(words.as_of, link.answeredAt);
  return said ? <p className="shell stopped-as-of">{said}</p> : null;
}

/** "This copy was updated while it was running. Close its window and start it again." from the first answer that
    carried it, until the page is reloaded. */
export function UpdatedBar({ show }: { show?: string }) {
  const live = useLink().notice;
  const notice = show ?? live;
  useEffect(() => {
    if (notice) announce(notice, "alert");
  }, [notice]);
  if (!notice) return null;
  return (
    <div className="bar bar-updated">
      <b>{notice}</b>
    </div>
  );
}

/** The 3 px line on the window's top edge while the list is built again and no receipt is in sight: one piece per
    step Python names (done, now, to come). Decoration only: the receipt says it in words. */
export function BusyLine({ show }: { show?: Busy }) {
  const live = useSyncExternalStore(busyStore.watch, busyStore.get);
  const { answer, inSight } = show ? { answer: show, inSight: 0 } : live;
  const on = Boolean(answer?.busy && answer.steps && inSight === 0);
  return (
    <div className={on ? "busy-line is-on" : "busy-line"} aria-hidden="true">
      {answer?.steps && <BusyPieces steps={answer.steps} />}
    </div>
  );
}

/** Which copy is running: one quiet line at the foot of every page and under the sign-in form. */
export function CopyLine({ line }: { line?: string }) {
  return line ? <p className="copy-line">{line}</p> : null;
}
