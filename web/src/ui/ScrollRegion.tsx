import { type ReactNode, useEffect, useRef, useState } from "react";

/** A table that scrolls sideways inside its own box when the window is narrow. While it scrolls, the box is a Tab
    stop with a name (Python's title of the table), so the arrows can scroll it: a box that only a finger or a mouse
    wheel can scroll hides its right-hand columns from a keyboard. While everything fits it is no Tab stop at all.
    Inside a part of the page that already carries the same name (a section named by its heading) it is a "group":
    two regions of one name cannot be told apart in a screen reader's list of the page's parts. */
export function ScrollRegion({ name, children, role = "region" }: { name: string; children: ReactNode; role?: "region" | "group" }) {
  const box = useRef<HTMLDivElement>(null);
  const [scrolls, setScrolls] = useState(false);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const look = () => setScrolls(el.scrollWidth > el.clientWidth + 1);
    look();
    const watch = new ResizeObserver(look);
    watch.observe(el);
    if (el.firstElementChild) watch.observe(el.firstElementChild);
    return () => watch.disconnect();
  }, []);
  return (
    <div className="table-scroll" ref={box} {...(scrolls ? { tabIndex: 0, role, "aria-label": name } : {})}>
      {children}
    </div>
  );
}
