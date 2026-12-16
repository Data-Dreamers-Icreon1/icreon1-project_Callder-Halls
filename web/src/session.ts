// Who is signed in. The service decides; the page asks it, and asks again after a sign-in or a sign-out.

import { MutationCache, QueryCache, QueryClient, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { get, post, Problem, remove } from "./api";
import type { Session, SignedIn, SignedOut } from "./types/session";

export const SESSION = ["session"] as const;

// A sign-in that happened just now, on the sign-in screen at "/": the first page is then pushed after it, so Back on
// the first page goes back to "/" (which opens the first page again) and does not leave the prototype (hard case 9).
let arrived = false;
export const arrivedJustNow = () => arrived;
export const arrivalSeen = () => {
  arrived = false;
};

function signInAgain(client: QueryClient, error: unknown) {
  if (!(error instanceof Problem) || error.status !== 401) return;
  // a wrong passcode on the sign-in screen is a 401 too: nobody is signed in there, so there is nothing to end
  if (client.getQueryData<Session>(SESSION)?.signed_in === false) return;
  void client.invalidateQueries({ queryKey: SESSION });
}

export function makeClient(): QueryClient {
  const client: QueryClient = new QueryClient({
    // a page whose sign-in has ended (the service restarted, or someone signed out elsewhere) shows the sign-in again:
    // when it reads something, and also when a button is pressed on a page that was already drawn
    queryCache: new QueryCache({ onError: (error) => signInAgain(client, error) }),
    mutationCache: new MutationCache({ onError: (error) => signInAgain(client, error) }),
    defaultOptions: {
      queries: {
        // A page is drawn at once from what was read before, and asks again every time it is opened, and when its
        // tab is shown again: so a page pressed in the menu after the service stopped says so at once (the read
        // finds no service), and a second tab left open brings itself up to date (found November 26, 2026).
        staleTime: 0,
        refetchOnWindowFocus: true,
        // a read that finds no service waits for it (api.ts); a problem the service sent is shown as it is
        retry: false,
      },
    },
  });
  return client;
}

export function useSession() {
  // the session is asked once, and again when a call says the sign-in ended (signInAgain), after the service
  // answers again (api.ts), and when the tab is shown again (a restart while the tab was away)
  return useQuery({ queryKey: SESSION, queryFn: () => get<Session>("/api/session"), staleTime: Infinity, refetchOnWindowFocus: "always" });
}

/** Everything that was read for the person before is dropped: the next person starts with nothing of theirs. */
function forget(client: QueryClient) {
  client.removeQueries({ predicate: (query) => query.queryKey[0] !== SESSION[0] });
}

export function useSignIn() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { person: string; passcode: string }) => post<SignedIn>("/api/session", body),
    onSuccess: (session) => {
      forget(client);
      arrived = true;
      client.setQueryData(SESSION, session);
    },
  });
}

export function useSignOut() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => remove<SignedOut>("/api/session"),
    onSuccess: (session) => {
      forget(client);
      client.setQueryData(SESSION, session);
    },
  });
}
