import { createContext, useContext } from "react";

import type { FindWords, Words } from "../types/session";
import { FALLBACK } from "./fallback";

/** What the frame knows from the session, for the shared components: the frame's words (absent until the service
    sends them), Find a company's words, and the way back from a part that could not be drawn. */
export interface FrameWords {
  words?: Words;
  find?: FindWords | null;
  /** the role's way back (session.words.back_to, else the session's own `back`, else the build-time fallback) */
  back: { label: string; href: string };
}

export const WordsContext = createContext<FrameWords>({ back: FALLBACK.backTo });

export function useWords(): FrameWords {
  return useContext(WordsContext);
}
