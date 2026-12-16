import type { CSSProperties } from "react";

/** The pieces of a build: one per real step Python names (GET /api/busy `steps` {n, of}); before n done (green), n
    now (lit, a light passing along it), after it to come. Each piece's name under it when Python sends `names`. */
export function BusyTrack({ steps, names }: { steps: { n: number; of: number }; names?: string[] }) {
  const pieces = Array.from({ length: Math.max(0, steps.of) }, (_, index) => index + 1);
  return (
    <div className="busy-track-wrap" aria-hidden="true">
      <div className="busy-track">
        <BusyPieces steps={steps} />
      </div>
      {names && names.length === pieces.length && (
        <ol className="busy-names" style={{ "--pieces": pieces.length } as CSSProperties}>
          {names.map((name, index) => (
            <li key={name} className={index + 1 < steps.n ? "is-done" : index + 1 === steps.n ? "is-now" : undefined}>
              {name}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

/** The pieces alone (the frame's busy line on the window's top edge uses them too). */
export function BusyPieces({ steps }: { steps: { n: number; of: number } }) {
  return (
    <>
      {Array.from({ length: Math.max(0, steps.of) }, (_, index) => {
        const at = index + 1;
        return <i key={at} className={at < steps.n ? "is-done" : at === steps.n ? "is-now" : undefined} />;
      })}
    </>
  );
}
