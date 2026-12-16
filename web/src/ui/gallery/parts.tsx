// Development only: the gallery's own layout parts (a section, its states), and its two views: the theme the page is
// in (as a page will be drawn), or both themes at once, the dark deck over its light twin (a part of a page may carry
// its own data-theme: every colour is a token).
import { createContext, type ReactNode, useContext } from "react";

import { Band } from "../Band";

/** "" in the page's own theme; in the view of both themes "-dark" and "-light": a suffix for the ids a part must
    have only once on a page (a lane's id, the part an action opens). */
const TwinContext = createContext("");
export const BothContext = createContext(false);

export function useTwin(): string {
  return useContext(TwinContext);
}

/** One part of the gallery: its name, the props of the component it shows (as a page developer writes them), and its
    states. In the view of both themes it is drawn twice. */
export function Section({ id, name, props, children }: { id: string; name: string; props?: string; children: ReactNode }) {
  const both = useContext(BothContext);
  return (
    <Band id={`g-${id}`} name={name} className="g-band">
      {props && <pre className="g-props">{props}</pre>}
      {both ? (
        <div className="g-twins">
          {(["dark", "light"] as const).map((theme) => (
            <TwinContext.Provider value={`-${theme}`} key={theme}>
              <div className="g-twin" data-theme={theme}>
                <p className="g-twin-name">{theme}</p>
                {children}
              </div>
            </TwinContext.Provider>
          ))}
        </div>
      ) : (
        children
      )}
    </Band>
  );
}

export function States({ children }: { children: ReactNode }) {
  return <div className="g-states">{children}</div>;
}

export function State({ name, children, full }: { name: string; children: ReactNode; full?: boolean }) {
  return (
    <div className={full ? "g-state g-full" : "g-state"}>
      <p className="g-name">{name}</p>
      <div>{children}</div>
    </div>
  );
}
