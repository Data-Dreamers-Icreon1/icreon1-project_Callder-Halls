import { useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router";

import { SESSION, useSignOut } from "../session";
import { chooseTheme, useTheme } from "../theme";
import type { SignedIn, ThemeWords } from "../types/session";
import { announce, LIVE_ALERT, LIVE_POLITE } from "./announce";
import { StoppedAsOf, StoppedBar, UpdatedBar, useLink, CopyLine } from "./Bars";
import { Boundary } from "./Broken";
import { Button } from "./Button";
import { InfoTip } from "./Chips";
import { BarsContext, CoverBar, type FrameBars } from "./CoverBar";
import { FALLBACK } from "./fallback";
import { FindCompany, KeysCard } from "./FindCompany";
import { Said } from "./Fold";
import { Icon, NavMark } from "./Icons";
import { useKeys } from "./keys";
import { type FrameWords, WordsContext } from "./words";

/** The two live regions of the app (BUILD-SPEC 2.4): empty at first, never removed. A component writes Python's
    sentence into them with announce() (ui/announce.ts). */
export function LiveRegions() {
  return (
    <>
      <div id={LIVE_POLITE} className="unseen" role="status" />
      <div id={LIVE_ALERT} className="unseen" role="alert" />
    </>
  );
}

/** The firm's mark in the header: three bars rising, grey, amber and the Act blue (look B). A drawing beside the
    firm's name, hidden from a screen reader. The header is dark in both themes, so its colours are its own. */
function FirmMark() {
  return (
    <span className="firm-mark" aria-hidden="true">
      <svg width="20" height="20" viewBox="0 0 20 20" focusable="false">
        <rect x="1" y="12" width="5" height="6" rx="1.4" fill="#93a0b2" />
        <rect x="7.5" y="7" width="5" height="11" rx="1.4" fill="#ffb547" />
        <rect x="14" y="2" width="5" height="16" rx="1.4" fill="#56c7ff" />
      </svg>
    </span>
  );
}

/** The theme switch (look B: the dark deck, or its light twin for a projector): one button, named for what a press
    does and drawn as where it leads (a sun to the light twin, a moon back to the deck). The press changes the page
    at once, keeps the choice in this browser (theme.ts) and says Python's sentence. Nothing is drawn until the
    session sends the words. */
export function ThemeSwitch({ words }: { words?: ThemeWords }) {
  const theme = useTheme();
  if (!words) return null;
  const toLight = theme === "dark";
  return (
    <Button
      kind="icon"
      className="theme-switch"
      icon={<Icon name={toLight ? "sun" : "moon"} />}
      label={toLight ? words.to_light : words.to_dark}
      local
      once={false}
      onPress={() => {
        chooseTheme(toLight ? "light" : "dark");
        announce(toLight ? words.light_on : words.dark_on);
      }}
    />
  );
}

/** The frame of every page (BUILD-SPEC 2.4), top to bottom: the skip links; the frame's line (the firm, the menu,
    Find a company, who is signed in and Sign out, always last); the stopped notice; the bars under the frame (cover,
    updated); the page, inside the error boundary; the foot (the line said on every page, and which copy this is).
    Every word is the session's; a word it does not send yet is not drawn. */
export function Frame({ session }: { session: SignedIn }) {
  const words = session.words;
  const signOut = useSignOut();
  const client = useQueryClient();
  const { pathname, search } = useLocation();
  const main = useRef<HTMLElement>(null);
  const first = useRef(true);
  const link = useLink();
  const [bars, setBars] = useState<FrameBars | null>(null);
  const [finding, setFinding] = useState(false);
  const [keysOpen, setKeysOpen] = useState(false);
  const find = session.find ?? null;

  useKeys({ find: find ? () => setFinding(true) : undefined, card: words?.keys?.length ? () => setKeysOpen(true) : undefined });

  // after moving to another page the keyboard and a screen reader start at the top of that page, without scrolling
  // (the scroll is the router's); unless the page has put the focus somewhere in it (Back to a list: the row)
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    const page = main.current;
    if (page && !page.contains(document.activeElement)) page.focus({ preventScroll: true });
  }, [pathname]);

  // while the service is stopped the page is the page as it was: nothing in it can be pressed, typed in or reached
  useEffect(() => {
    main.current?.toggleAttribute("inert", link.stopped);
  }, [link.stopped]);

  const shared = useMemo<FrameWords>(
    () => ({ words, find, back: words?.back_to ?? (session.back ? { label: session.back.label, href: `/${session.back.slug}` } : FALLBACK.backTo) }),
    [words, find, session.back],
  );

  return (
    <WordsContext.Provider value={shared}>
      <BarsContext.Provider value={setBars}>
        {words && bars?.list && (
          <a
            className="skip"
            href="#band-first"
            onClick={(event) => {
              // the list takes the focus (the next Tab is its first company) and the address keeps no "#"
              event.preventDefault();
              const list = document.getElementById("band-first");
              list?.focus({ preventScroll: true });
              list?.scrollIntoView({ block: "start" });
            }}
          >
            {words.skip_list}
          </a>
        )}
        {words && (
          <a className="skip" href="#page">
            {words.skip_page}
          </a>
        )}
        <header className="frame">
          <div className="shell frame-in">
            <p className="wordmark">
              <FirmMark />
              <b>{session.firm.name}</b>
              <span>{session.firm.line}</span>
            </p>
            {session.pages.length > 1 && (
              <nav className="menu" aria-label={words?.menu}>
                {session.pages.map((page) => (
                  <NavLink key={page.slug} to={`/${page.slug}`}>
                    <NavMark slug={page.slug} />
                    {page.name}
                  </NavLink>
                ))}
              </nav>
            )}
            <div className="frame-end">
              {find && (
                <button className="find-open" type="button" aria-label={find.label} onClick={() => setFinding(true)}>
                  <Icon name="find" />
                  <span>{find.label}</span>
                  <kbd>{find.key}</kbd>
                </button>
              )}
              {session.folder?.may && (
                // which data this is, and the way back to the choice (the service keeps what was chosen until then)
                <button className="frame-folder" type="button" data-own={session.folder.key ? "" : undefined} title={session.folder.switch} aria-label={session.folder.label} onClick={() => client.setQueryData(SESSION, { ...session, folder: { ...session.folder, ask: true } })}>
                  <Icon name="data" />
                  <b>{session.folder.name}</b>
                </button>
              )}
              <ThemeSwitch words={session.theme} />
              <p className="who" title={session.person.role || undefined}>
                {session.person.initials && (
                  <span className="avatar avatar-me" aria-hidden="true">
                    {session.person.initials}
                  </span>
                )}
                <b>{session.person.name}</b>
                <span>{session.person.role}</span>
                <Button kind="icon" className="sign-out" icon={<Icon name="sign-out" />} label={words?.sign_out ?? FALLBACK.signOut} onPress={() => signOut.mutate()} disabled={signOut.isPending} />
              </p>
            </div>
          </div>
        </header>
        <StoppedBar words={words} />
        <StoppedAsOf words={words} />
        <div className="shell frame-bars">
          <CoverBar bars={bars} />
          <UpdatedBar />
          {signOut.isError && (
            <Said tone="problem">
              <p>{signOut.error.message}</p>
            </Said>
          )}
        </div>
        <main id="page" tabIndex={-1} ref={main} className={link.stopped ? "shell is-stale" : "shell"}>
          <Boundary at="page" resetKey={pathname + search}>
            <Outlet />
          </Boundary>
        </main>
        <div className="shell">
          <footer className="foot">
            {/* the line said on every page is not repeated on every page: it stands behind its ⓘ (the owner's ask);
                until the session names the ⓘ, the line is drawn as it was */}
            {words?.about ? (
              <InfoTip label={words.about} text={words.about} up>
                {session.always}
              </InfoTip>
            ) : (
              <p className="foot-always">{session.always}</p>
            )}
            {words?.keys?.length && words.keys_button ? <Button size="s" local className="foot-keys" icon={<Icon name="keys" />} label={words.keys_button} aria-haspopup="dialog" onPress={() => setKeysOpen(true)} /> : null}
            <CopyLine line={session.copy?.line} />
          </footer>
        </div>
        <FindCompany open={finding} onClose={() => setFinding(false)} label={find?.label ?? ""} />
        {words?.keys?.length ? <KeysCard open={keysOpen} onClose={() => setKeysOpen(false)} words={words} /> : null}
      </BarsContext.Provider>
    </WordsContext.Provider>
  );
}

/** The frame with the firm's name and line only (the sign-in screen, and a page drawn before anyone is known), the
    theme switch when the session's words for it are given, the stopped notice, and the copy line at the foot. */
export function BareFrame({ firm, copy, words, theme, children }: { firm?: { name: string; line: string }; copy?: string; words?: SignedIn["words"]; theme?: ThemeWords; children: ReactNode }) {
  return (
    <>
      <header className="frame frame-bare">
        <div className="shell frame-in">
          {firm && (
            <p className="wordmark">
              <FirmMark />
              <b>{firm.name}</b>
              <span>{firm.line}</span>
            </p>
          )}
          <div className="frame-end">
            <ThemeSwitch words={theme} />
          </div>
        </div>
      </header>
      <StoppedBar words={words} />
      <div className="shell">{children}</div>
      {copy && (
        <div className="shell">
          <footer className="foot foot-bare">
            <CopyLine line={copy} />
          </footer>
        </div>
      )}
    </>
  );
}
