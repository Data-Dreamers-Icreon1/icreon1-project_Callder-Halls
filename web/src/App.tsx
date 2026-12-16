import { useQueryClient } from "@tanstack/react-query";
import { lazy, type ReactNode, Suspense, useEffect, useRef } from "react";
import { createBrowserRouter, Navigate, type RouteObject, ScrollRestoration } from "react-router";

import { CompanyPage } from "./pages/company";
import { HandoverPage } from "./pages/handover";
import { MarketingPage } from "./pages/marketing";
import { NotYetPage } from "./pages/notyet";
import { OverviewPage } from "./pages/overview";
import { PartnersPage } from "./pages/partners";
import { PipelinePage } from "./pages/pipeline";
import { SearchPage } from "./pages/search";
import { SignInPage } from "./pages/signin";
import { TodayPage } from "./pages/today";
import { FoldersPage } from "./pages/folders";
import { arrivalSeen, arrivedJustNow, useSession } from "./session";
import { followDefault } from "./theme";
import type { SignedIn } from "./types/session";
import { BusyLine, useLink } from "./ui/Bars";
import { Said, Waiting } from "./ui/Fold";
import { BareFrame, Frame, LiveRegions } from "./ui/Frame";
import { Symbols } from "./ui/Icons";

/** Load the page again when it runs another script than the one the service's page loads now. Only for the built
    pages (a script under /assets/); the development server's own script is left alone. */
function fresh(theirs: string | undefined) {
  if (!theirs) return;
  const mine = document.querySelector('script[type="module"][src]')?.getAttribute("src") ?? "";
  if (!mine.startsWith("/assets/") || mine === theirs) return;
  try {
    if (window.sessionStorage.getItem("calder-loaded-again") === theirs) return;
    window.sessionStorage.setItem("calder-loaded-again", theirs);
  } catch {
    return; // no storage to remember that it was tried: never risk loading again and again
  }
  window.location.reload();
}

/** The whole app: the sign-in screen until the service says who is signed in, then that person's pages in the frame.
    Drawn once at the top: the marks' sprite, the two live regions, the busy line, and the router's scroll keeper. */
function Root() {
  const session = useSession();
  const client = useQueryClient();
  const { back } = useLink();
  const answered = useRef(false);
  // when the service answers again after it stopped, every page reads its data again (and the session: a restart
  // ends every sign-in, and then the sign-in screen shows with its sentence)
  useEffect(() => {
    if (back && !answered.current) void client.invalidateQueries();
    answered.current = back;
  }, [back, client]);

  // A tab left open from an earlier copy still runs that copy's script: it draws the old pages against the new
  // service (seen December 6, 2026). The service names the script its page loads now; when this page runs another
  // one, it loads itself again, once for each script the service names (no loop if that does not help).
  const script = session.data?.copy?.script;
  useEffect(() => fresh(script), [script]);

  // Python's first default for the theme (config/today.yaml), for a browser whose person has not chosen one
  const theme = session.data?.theme?.default;
  useEffect(() => followDefault(theme), [theme]);

  let body: ReactNode;
  if (session.isPending) {
    body = (
      <BareFrame>
        <Waiting shape="today" />
      </BareFrame>
    );
  } else if (session.isError) {
    body = (
      <BareFrame>
        <Said tone="problem">
          <p>{session.error.message}</p>
        </Said>
      </BareFrame>
    );
  } else if (!session.data.signed_in) {
    body = <SignInPage session={session.data} />;
  } else if (session.data.folder?.ask) {
    // an account leader is asked which data to work on, once after each sign-in and again from the frame's chip
    body = <FoldersPage session={session.data} />;
  } else {
    body = <Frame session={session.data} />;
  }
  return (
    <>
      <Symbols />
      <LiveRegions />
      <BusyLine />
      <ScrollRestoration />
      {body}
    </>
  );
}

/** The session of the person signed in (the routes below are drawn only inside the frame, once someone is). */
function useSignedIn(): SignedIn {
  return useSession().data as SignedIn;
}

/** "/" and any address that is not a page of this person's: their first page. Just after signing in at "/" the first
    page is pushed, so Back stays in the prototype; otherwise the address is replaced. */
function Home() {
  const session = useSignedIn();
  const push = arrivedJustNow();
  useEffect(() => arrivalSeen(), []);
  const home = session.pages[0] ? `/${session.pages[0].slug}` : null;
  return home ? <Navigate to={home} replace={!push} /> : null;
}

/** A page of the person's role: its name in the window's title; another role's page opens their first page. */
function Page({ slug, children }: { slug: string; children: (page: SignedIn["pages"][number]) => ReactNode }) {
  const session = useSignedIn();
  const page = session.pages.find((item) => item.slug === slug);
  useEffect(() => {
    if (page) document.title = `${page.name} · ${session.firm.name}`;
  }, [page, session.firm.name]);
  useEffect(() => arrivalSeen(), []);
  return page ? <>{children(page)}</> : <Home />;
}

/** The handover page belongs to no role's menu: who may open it is Python's to say (way.may_see), on every request. */
function Handover() {
  const session = useSignedIn();
  useEffect(() => {
    document.title = session.firm.name;
  }, [session.firm.name]);
  return <HandoverPage />;
}

/** Search across the person's companies belongs to no role's menu: Find a company's "See all" opens it, and Python
    says on every request whose records are read (a role with no companies is told so). */
function Search() {
  const session = useSignedIn();
  return <SearchPage firm={session.firm.name} />;
}

// Development only (npm run dev): every component in every state, and a part that breaks on purpose.
const GalleryFrame = import.meta.env.DEV ? lazy(() => import("./ui/gallery/Gallery").then((module) => ({ default: module.GalleryFrame }))) : null;
const Gallery = import.meta.env.DEV ? lazy(() => import("./ui/gallery/Gallery")) : null;
function Breaks(): ReactNode {
  throw new Error("This part was made to break, to show the error boundary.");
}

const pages: RouteObject[] = [
  { index: true, element: <Home /> },
  { path: "today", element: <Page slug="today">{() => <TodayPage />}</Page> },
  { path: "account", element: <Page slug="account">{() => <CompanyPage />}</Page> },
  { path: "account/:id", element: <Page slug="account">{() => <CompanyPage />}</Page> },
  { path: "pipeline", element: <Page slug="pipeline">{() => <PipelinePage />}</Page> },
  { path: "partners", element: <Page slug="partners">{() => <PartnersPage />}</Page> },
  { path: "overview", element: <Page slug="overview">{() => <OverviewPage />}</Page> },
  { path: "marketing", element: <Page slug="marketing">{() => <MarketingPage />}</Page> },
  { path: "open-data", element: <Page slug="open-data">{(page) => <NotYetPage page={page} />}</Page> },
  { path: "handover/:leader", element: <Handover /> },
  { path: "search", element: <Search /> },
  ...(import.meta.env.DEV ? [{ path: "__broken", element: <Breaks /> }] : []),
  { path: "*", element: <Home /> },
];

const routes: RouteObject[] = [
  ...(Gallery && GalleryFrame
    ? [
        {
          path: "/__gallery",
          element: (
            <Suspense fallback={null}>
              <Symbols />
              <LiveRegions />
              <BusyLine />
              <GalleryFrame />
            </Suspense>
          ),
          children: [
            {
              index: true,
              element: (
                <Suspense fallback={null}>
                  <Gallery />
                </Suspense>
              ),
            },
          ],
        },
      ]
    : []),
  { path: "/", element: <Root />, children: pages },
];

export const router = createBrowserRouter(routes);
