// Talking to the Python service. Every reply is JSON; a problem is one sentence the page shows as it is.
//
// The link to the service is watched here too (BUILD-SPEC 2.9), for the frame to draw:
//  - stopped: a call could not reach the service at all (status 0). From then on the page asks the service every
//    5 seconds; reads wait (the page stays as it was, in grey, under the notice) and changes are refused at once.
//    When it answers again the notice says so for 2 seconds and every page reads its data again.
//  - the time of the last answer (its Date header): "What you see below is the page as it was at 7:49 PM."
//  - notice: any answer that carries `notice` (this copy was updated while it was running) sets the updated bar,
//    which stays until the page is reloaded.

export class Problem extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "Problem";
  }
}

// Said when the service cannot be reached at all, so it has no sentence of its own to send. It names the way the
// prototype is really started (the starter, which is start.sh), because this is read in the middle of a demo.
export const NOT_ANSWERING =
  "The prototype is not answering. Start it again: double-click the starter you opened it with, or run bash start.sh in the project folder. Then reload this page and sign in. Nothing that was added is lost.";

// ------------------------------------------------------------------------------------------- the link

export interface Link {
  /** a call could not reach the service, and it has not answered since */
  stopped: boolean;
  /** it answered again a moment ago (the notice says so for 2 seconds) */
  back: boolean;
  /** when the service last answered, from its Date header (null before any answer) */
  answeredAt: Date | null;
  /** "This copy was updated while it was running. …": from the first answer that carried it, until a reload */
  notice: string | null;
}

const RETRY_MS = 5000; // the stopped page asks again this often (session.words.retry says so)
const BACK_MS = 2000; // "The prototype is answering again." stays this long

let link: Link = { stopped: false, back: false, answeredAt: null, notice: null };
const watchers = new Set<() => void>();
const waiting = new Set<() => void>(); // reads that wait for the service to answer again
let retry = 0;
let backTimer = 0;

function set(next: Partial<Link>) {
  link = { ...link, ...next };
  watchers.forEach((watch) => watch());
}

/** For useSyncExternalStore: the link as it is now, and a way to be told when it changes. */
export const linkStore = {
  get: () => link,
  watch(watcher: () => void) {
    watchers.add(watcher);
    return () => watchers.delete(watcher);
  },
};

function answered(reply: Response) {
  const date = reply.headers.get("Date");
  const at = date ? new Date(date) : new Date();
  if (link.stopped) {
    window.clearInterval(retry);
    retry = 0;
    window.clearTimeout(backTimer);
    backTimer = window.setTimeout(() => set({ back: false }), BACK_MS);
    set({ stopped: false, back: true, answeredAt: Number.isNaN(at.getTime()) ? link.answeredAt : at });
    const reads = [...waiting];
    waiting.clear();
    reads.forEach((go) => go());
  } else if (!Number.isNaN(at.getTime())) {
    link = { ...link, answeredAt: at }; // no redraw for the time alone: it is read when the notice is drawn
  }
}

function lost() {
  if (link.stopped) return;
  window.clearTimeout(backTimer);
  set({ stopped: true, back: false });
  // ask again every 5 seconds; the session needs no sign-in, so any answer at all means the service is back (its
  // body is read to the end, so the request is finished: a request left open keeps a browser test waiting)
  retry = window.setInterval(() => {
    void fetch("/api/session", { credentials: "same-origin", headers: { Accept: "application/json" }, cache: "no-store" })
      .then(async (reply) => {
        await reply.text().catch(() => "");
        answered(reply);
      })
      .catch(() => undefined);
  }, RETRY_MS);
}

/** Wait until the service answers again (at once when it is not stopped). */
function untilBack(): Promise<void> {
  if (!link.stopped) return Promise.resolve();
  return new Promise((go) => waiting.add(go));
}

// ------------------------------------------------------------------------------------------- the calls

async function call<T>(method: "GET" | "POST" | "DELETE", path: string, body?: unknown): Promise<T> {
  const form = body instanceof FormData;
  const headers: Record<string, string> = { Accept: "application/json" };
  // a change carries X-Calder: the service refuses any change without it, so another site cannot make one
  if (method !== "GET") headers["X-Calder"] = "1";
  if (method !== "GET" && !form) headers["Content-Type"] = "application/json";
  let reply: Response;
  for (;;) {
    try {
      reply = await fetch(path, {
        method,
        credentials: "same-origin",
        headers,
        body: body === undefined ? undefined : form ? body : JSON.stringify(body),
      });
      break;
    } catch {
      lost();
      // a change is refused at once (its button is armed again and says why); a read waits until the service
      // answers, so the page stays as it was under the notice instead of turning into a problem
      if (method !== "GET") throw new Problem(0, NOT_ANSWERING);
      await untilBack();
    }
  }
  answered(reply);
  const data: unknown = await reply.json().catch(() => null);
  if (data && typeof data === "object" && "notice" in data && typeof data.notice === "string" && data.notice && link.notice === null) {
    set({ notice: data.notice });
  }
  if (!reply.ok) {
    const said = data && typeof data === "object" && "problem" in data && typeof data.problem === "string" ? data.problem : NOT_ANSWERING;
    throw new Problem(reply.status, said);
  }
  return data as T;
}

export const get = <T>(path: string) => call<T>("GET", path);
export const post = <T>(path: string, body: unknown) => call<T>("POST", path, body);
export const remove = <T>(path: string) => call<T>("DELETE", path);
/** Files, sent as a form; the browser sets the form's own content type. */
export const upload = <T>(path: string, form: FormData) => call<T>("POST", path, form);

/** A read that may find nothing at its address on this copy (a route another branch adds): null for a 404, never a
    problem, and never a reason to say the service stopped unless it really did. */
export async function getIfThere<T>(path: string): Promise<T | null> {
  try {
    return await get<T>(path);
  } catch (error) {
    if (error instanceof Problem && error.status === 404) return null;
    throw error;
  }
}
