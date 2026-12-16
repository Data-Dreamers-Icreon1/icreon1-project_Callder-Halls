import { useRef } from "react";

/** A press that is sent once. A second press while the first is still being answered is ignored: a double-click,
 * a slide clicker or an impatient second press would otherwise store a note twice or add a package twice
 * (found in the browser test of November 26, 2026). The service also refuses the same note twice. */
export function useOnce() {
  const busy = useRef(false);
  return (run: (done: () => void) => void) => {
    if (busy.current) return;
    busy.current = true;
    run(() => {
      busy.current = false;
    });
  };
}
