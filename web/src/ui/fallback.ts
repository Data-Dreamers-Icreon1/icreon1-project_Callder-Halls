// The only words written in React, and the only place they are written (BUILD-SPEC 2.8). Every other word on every
// page comes from the service. These are used before the service has said its own (the session's `words`), or when
// it cannot be asked at all. The sentence for a service that does not answer is the other one: NOT_ANSWERING in
// web/src/api.ts, kept there because tests/test_server.py reads it.

export const FALLBACK = {
  /** what an error boundary says where a part could not be drawn (session.words.broken) */
  broken: "This part could not be drawn. Nothing on the list was changed.",
  /** the way back from it (session.words.back_to; after the session is read, its `back` is used first) */
  backTo: { label: "Back to Today", href: "/today" },
  /** The frame's way out. The specification's list of words (section 4.1) has no word for it; until the session
      sends words.sign_out, the frame keeps the word it has always had, so a person can always sign out. */
  signOut: "Sign out",
} as const;
