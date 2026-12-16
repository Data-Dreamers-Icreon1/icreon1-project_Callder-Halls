// The shapes the Python service sends (server/app.py, dashboard/views/). Every word, number, group and order in
// them was decided in Python; the pages only draw them. One file a page (Package F split web/src/types.ts on
// November 27, 2026); each page package owns its own file. This one is the session and the frame (Package F).
//
// A field marked "not sent yet" is in the specification (reports4/BUILD-SPEC.md section 4) and Package P is adding
// it: until it comes, the page draws nothing in its place.

export interface Firm {
  name: string;
  line: string;
}

/** A page of the role that is still only in the earlier dashboard (the data admin's Open data), in Python's words. */
export interface NotYet {
  say: string;
  more: string;
  how: string;
  where: string;
}

export interface PageLink {
  name: string;
  slug: string;
  /** not sent yet (section 4.1, `pages[].not_yet`) */
  not_yet?: NotYet | null;
}

export interface Person {
  id: string;
  name: string;
  first_name: string;
  role: string;
  /** "DR": the round mark beside the name in the frame's line */
  initials?: string;
}

/** The theme switch of the frame (dashboard/views/frame.py, `theme`): look B is a dark deck with a light twin for a
    projector. `default` is what a browser shows until its person chooses (config/today.yaml, look > theme); the
    switch is named for what a press does, and says its result in a sentence. */
export interface ThemeWords {
  default: "dark" | "light";
  to_light: string;
  to_dark: string;
  light_on: string;
  dark_on: string;
}

/** One line of the keys card: the keys pressed together, and what they do. */
export interface KeyLine {
  keys: string[];
  does: string;
}

/** The frame's words (section 4.1, `words`; not sent yet). Sent with every session answer, signed in or out. */
export interface Words {
  skip_list: string;
  skip_page: string;
  menu: string;
  close: string;
  /** the name of the ⓘ behind which a part's explanation stands ("About this") */
  about_this?: string;
  /** not in the specification's list: the frame's "Sign out" (see ui/fallback.ts) */
  sign_out?: string;
  /** the name of the ⓘ at the foot of every page, behind which the line said on every page stands (`always`) */
  about?: string;
  reading_today: string;
  reading_company: string;
  reading_list: string;
  reading_record: string;
  counting: string;
  being_built: string;
  changed_marked: string;
  broken: string;
  back_to: { label: string; href: string };
  stopped: { head: string; text: string };
  reload: string;
  retry: string;
  /** a sentence with one {time}: the page fills in the time of the last answer it had */
  as_of: string;
  back: string;
  keys_title: string;
  /** the button at the foot of every page that opens the keys card */
  keys_button?: string;
  /** the switch's words; "" for a person with no single key to switch off */
  keys_switch: string;
  keys: KeyLine[];
}

/** Find a company in the frame (section 4.1, `find`; not sent yet). null for a role with no companies. */
export interface FindWords {
  label: string;
  key: string;
}

/** Which copy of the prototype is running (spf3-service): one quiet line at the foot of every page. */
export interface CopyLine {
  line: string;
  /** the address of the script the service's built page loads now ("/assets/index-….js"); see App.tsx, fresh() */
  script?: string;
}

/** Whether the AI is asked anything new on this copy (section 4.1, `ai`; not sent yet). */
export interface AiMode {
  mode: "live" | "saved" | "off";
  line: string;
}

export interface SignedIn {
  signed_in: true;
  firm: Firm;
  /** which data the person works on (dashboard/folders.py): "" the existing data, else one of their own folders;
      ask: the page asks first, once after each sign-in; may: the person may choose at all */
  folder?: { key: string; name: string; switch: string; label: string; ask: boolean; may: boolean };
  person: Person;
  pages: PageLink[];
  /** the way back from a company's page, in the service's words */
  back: { label: string; slug: string } | null;
  may: Record<"write" | "ask" | "add" | "start_again" | "export", boolean>;
  always: string;
  always_short: string;
  /** not sent yet */
  words?: Words;
  /** not sent yet; null for the marketing leader and the data admin */
  find?: FindWords | null;
  /** sent by spf3-service's branch (not joined here yet) */
  copy?: CopyLine;
  /** not sent yet */
  ai?: AiMode;
  /** sent by spf3-service's branch in any answer once the files changed under a running copy */
  notice?: string;
  theme?: ThemeWords;
}

export interface SignInScreen {
  title: string;
  who: string;
  passcode: string;
  button: string;
  people: { id: string; name: string; role: string }[];
  four: { lead: string; questions: string[]; foot: string } | null;
  note: string;
  /** not sent yet (section 4.1, `sign_in.caps`, `.space`, `.busy`) */
  caps?: string;
  space?: string;
  busy?: string;
}

export interface SignedOut {
  signed_in: false;
  firm: Firm;
  sign_in: SignInScreen;
  /** sent by spf3-service's branch after a restart: "Sign in again: this copy was restarted." */
  why?: string;
  copy?: CopyLine;
  words?: Words;
  notice?: string;
  theme?: ThemeWords;
}

export type Session = SignedIn | SignedOut;

/** GET /api/busy (spf3-speed): what is being built while a change builds the list again. `names` and `still` are
    added by Package P (not sent yet). */
export interface Busy {
  busy: boolean;
  what?: string;
  since?: string;
  seconds?: number;
  step?: string;
  steps?: { n: number; of: number };
  dates?: { n: number; of: number } | null;
  line?: string;
  seconds_line?: string;
  later?: string;
  names?: string[];
  still?: string;
}

/** Cover for leave, beside a page's own `cover` lines (section 4.6; `cover_note` and `cover_links` not sent yet). */
export interface CoverWords {
  cover?: string[];
  cover_note?: string;
  cover_links?: { label: string; href: string }[];
}
