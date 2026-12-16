import { type AnchorHTMLAttributes, type ButtonHTMLAttributes, forwardRef, type ReactNode, useRef, useSyncExternalStore } from "react";
import { Link } from "react-router";

import { linkStore } from "../api";

/** primary: the one bright button of a screen. secondary: a hairline button. quiet: words alone, like a link.
    icon: a square button that shows its drawing only; its words are its name for a screen reader and its tooltip. */
export type ButtonKind = "primary" | "secondary" | "quiet" | "icon";
export type ButtonSize = "s" | "m" | "l";

/** The classes of a button of this kind and size (also for a link drawn as a button). ONE primary on a screen. */
export function btnClass(kind: ButtonKind = "secondary", size: ButtonSize = "m", extra?: string): string {
  return ["btn", kind === "primary" && "btn-primary", kind === "quiet" && "btn-quiet", kind === "icon" && "btn-icon", size === "s" && "btn-s", size === "l" && "btn-l", extra].filter(Boolean).join(" ");
}

/** Whether the service is not answering now (the frame's stopped notice is up). */
export function useStopped(): boolean {
  return useSyncExternalStore(linkStore.watch, () => linkStore.get().stopped);
}

export interface ButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "onClick" | "disabled" | "type" | "children"> {
  kind?: ButtonKind;
  size?: ButtonSize;
  /** the words on it, as Python wrote them */
  label: ReactNode;
  /** Python's busy words ("Adding to the list…"): shown in place of the label while the press is answered */
  busy?: string | null | false;
  icon?: ReactNode;
  /** what the press does; return the promise of the change and a second press waits for it */
  onPress?: () => unknown;
  /** a second press while the first is answered is ignored (default): a double-click, a bouncing mouse button or a
      clicker can press twice in an instant */
  once?: boolean;
  /** cannot be pressed now: drawn as an outline, still reachable with Tab (aria-disabled, never `disabled`) */
  disabled?: boolean;
  /** the press needs nothing from the service (Close, Reload this page): it is not held while the service stops */
  local?: boolean;
  /** submit a form (Enter in its field sends it); default button */
  submit?: boolean;
}

/** A button (BUILD-SPEC 2.7). Busy, disabled and held are aria-disabled, so the focus is never dropped (a11y (b)). */
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { kind = "secondary", size = "m", label, busy, icon, onPress, once = true, disabled, local, submit, className, ...rest },
  ref,
) {
  const held = useStopped() && !local;
  const pressing = useRef(false);
  const off = Boolean(disabled || busy || held);
  return (
    <button
      ref={ref}
      type={submit ? "submit" : "button"}
      className={btnClass(kind, size, [held && "is-held", className].filter(Boolean).join(" ") || undefined)}
      aria-disabled={off || undefined}
      aria-busy={busy ? true : undefined}
      onClick={(event) => {
        if (off || pressing.current) {
          event.preventDefault();
          return;
        }
        if (once) pressing.current = true;
        const result = onPress?.();
        if (!once) return;
        const release = () => {
          pressing.current = false;
        };
        if (result && typeof (result as Promise<unknown>).then === "function") (result as Promise<unknown>).then(release, release);
        // a press that returns nothing is held for half a second; by then its busy words, if any, hold it
        else window.setTimeout(release, 500);
      }}
      title={kind === "icon" && typeof label === "string" ? label : undefined}
      {...rest}
    >
      {icon}
      {kind === "icon" ? <span className="unseen">{busy || label}</span> : busy || label}
    </button>
  );
});

export interface LinkButtonProps extends Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href" | "children"> {
  kind?: ButtonKind;
  size?: ButtonSize;
  label: ReactNode;
  icon?: ReactNode;
  /** a page of the app ("/account/ACC-001?review=…") or a file to download ("/api/…") */
  href: string;
  /** a download: its words say so (Python's) */
  download?: boolean | string;
  /** for a page of the app: what the next page should know (the company the person came from) */
  state?: unknown;
}

/** A link drawn as a button: a page of the app goes through the router; a download is a plain link. */
export const LinkButton = forwardRef<HTMLAnchorElement, LinkButtonProps>(function LinkButton(
  { kind = "secondary", size = "m", label, icon, href, download, state, className, ...rest },
  ref,
) {
  const classes = btnClass(kind, size, className);
  if (download || href.startsWith("/api/") || /^[a-z]+:/i.test(href)) {
    return (
      <a ref={ref} className={classes} href={href} download={download === true ? "" : download || undefined} {...rest}>
        {icon}
        {label}
      </a>
    );
  }
  return (
    <Link ref={ref} className={classes} to={href} state={state} {...rest}>
      {icon}
      {label}
    </Link>
  );
});
