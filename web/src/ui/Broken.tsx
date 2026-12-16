import { Component, type ErrorInfo, type ReactNode, useEffect, useRef } from "react";

import { LinkButton } from "./Button";
import { FALLBACK } from "./fallback";
import { Icon } from "./Icons";
import { type FrameWords, WordsContext } from "./words";

/** Where a part could not be drawn (look B: a lane with the problem's band and its drawing): one sentence and the way
    back (the frame stays; nothing on the list changed). */
export function Broken({ say, back }: { say: string; back: { label: string; href: string } }) {
  const sentence = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    sentence.current?.focus({ preventScroll: true });
  }, []);
  return (
    <div className="broken" role="alert">
      <p className="broken-say" tabIndex={-1} ref={sentence}>
        <Icon name="alert" />
        <span>{say}</span>
      </p>
      <LinkButton href={back.href} label={back.label} />
    </div>
  );
}

interface BoundaryProps {
  /** where it stands (for the window's log only): "page", "tab forecast", "part call", "box", "picture week map" */
  at: string;
  /** when this changes the boundary tries again (the frame passes the address) */
  resetKey?: string;
  children: ReactNode;
}

/** Never a blank page (BUILD-SPEC 2.8): a part that throws while it is drawn is replaced by Broken, with the session's
    words (session.words.broken, back_to) or the build-time fallbacks. The frame wraps the page in one; each tab
    panel, open part, box and data picture has its own, so a broken picture leaves its page. */
export class Boundary extends Component<BoundaryProps, { error: Error | null }> {
  static contextType = WordsContext;
  declare context: FrameWords;
  state = { error: null as Error | null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    // said in the window where the prototype's browser console is read; the page says its own sentence
    console.warn(`A part of the page could not be drawn (${this.props.at}): ${error.message}`, info.componentStack ?? "");
  }

  componentDidUpdate(before: BoundaryProps) {
    if (this.state.error && before.resetKey !== this.props.resetKey) this.setState({ error: null });
  }

  render() {
    if (!this.state.error) return this.props.children;
    const words = this.context?.words;
    return <Broken say={words?.broken ?? FALLBACK.broken} back={words?.back_to ?? this.context?.back ?? FALLBACK.backTo} />;
  }
}
