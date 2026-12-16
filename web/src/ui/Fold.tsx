import { type ReactNode, useEffect, useRef } from "react";

import { announce } from "./announce";
import { Icon } from "./Icons";

/** One line that opens (details / summary). The summary holds words only, never a link or a button. `bar`: the tall
    bar of look B ("Background and proof"): a pane of its own, with a drawing before its words (`icon`), a count at
    its right (`count`: how many parts it holds, Python's number) and a chevron that turns when it opens. */
export function Fold({
  summary,
  quiet,
  bar,
  icon,
  count,
  defaultOpen,
  onOpen,
  children,
  className,
  id,
}: {
  summary: ReactNode;
  quiet?: boolean;
  bar?: boolean;
  icon?: ReactNode;
  count?: ReactNode;
  defaultOpen?: boolean;
  onOpen?: () => void;
  children: ReactNode;
  className?: string;
  id?: string;
}) {
  const classes = ["fold", quiet && "fold-quiet", bar && "fold-bar", className].filter(Boolean).join(" ");
  return (
    <details
      className={classes}
      id={id}
      open={defaultOpen || undefined}
      onToggle={(event) => {
        if ((event.currentTarget as HTMLDetailsElement).open) onOpen?.();
      }}
    >
      <summary>
        {icon}
        {summary}
        {bar && count !== undefined && count !== null && count !== "" && <span className="fold-count">{count}</span>}
        {bar && <Icon name="chev-down" className="fold-mark" />}
      </summary>
      <div className="fold-body">{children}</div>
    </details>
  );
}

/** A message: one sentence with its word. done (green edge), problem (brick edge), note (rule edge). It is not a live
    region itself: when it is drawn it writes its first sentence into the frame's live region (a problem into
    #live-alert), unless `quiet` (a note that is part of the page, such as "a record newer than this date"). */
export function Said({ tone, children, quiet, className }: { tone: "done" | "problem" | "note"; children: ReactNode; quiet?: boolean; className?: string }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (quiet || (tone === "note" && quiet !== false)) return;
    const first = box.current?.querySelector("p")?.textContent ?? box.current?.textContent ?? "";
    announce(first.trim(), tone === "problem" ? "alert" : "polite");
  }, [tone, quiet]);
  const classes = ["said", tone === "problem" && "said-problem", tone === "note" && "said-note", className].filter(Boolean).join(" ");
  return (
    <div className={classes} ref={box}>
      <Icon name={tone === "done" ? "check" : tone === "problem" ? "alert" : "info"} />
      <div>{children}</div>
    </div>
  );
}

/** One calm sentence and the one thing to do next (the page's h1 stays the page's name). */
export function Empty({ say, more, action }: { say: ReactNode; more?: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty">
      <p className="empty-say">{say}</p>
      {more && <p className="empty-more">{more}</p>}
      {action}
    </div>
  );
}

/** A command to type, drawn as a line of code (the data admin's way to the earlier dashboard). */
export function CodeLine({ children }: { children: ReactNode }) {
  return <code className="code-line">{children}</code>;
}

/** A wait keeps the page's shape: ruled lines where the sentences will be, and Python's sentence. It stays unseen for
    0.4 s, so a quick answer never flashes it. */
export function Waiting({ say, shape = "table" }: { say?: string; shape?: "today" | "company" | "table" }) {
  const lines = shape === "today" ? 6 : shape === "company" ? 5 : 8;
  return (
    <div className={`waiting waiting-${shape}`}>
      <p className="waiting-say" role="status">
        {say}
      </p>
      {Array.from({ length: lines }, (_, index) => (
        <div className="waiting-line" key={index} aria-hidden="true">
          <div>{index % 3 === 0 && <i />}</div>
          <div>
            <i />
            <i />
          </div>
        </div>
      ))}
    </div>
  );
}
