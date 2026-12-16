import { Fragment, type ReactNode, useId } from "react";

import { InfoTip } from "./Chips";

export interface StatementHead {
  /** the column's heading, Python's words */
  name: string;
  /** figures: right-aligned, equal-width numerals */
  num?: boolean;
  /** what the column means, Python's sentence: read after the heading by a screen reader, and seen under the table */
  help?: string;
  /** hidden in a narrow window (under 760 px), when Python's page says the column can go */
  narrow?: boolean;
}

export type Cell = string | number | null | undefined;

/** A table set like a statement: words left, figures right in equal-width numerals, a double rule under a total.
    rows: the cells in the head's order; `cell` draws a cell itself (a link, a press, a mark) when it returns
    something. Nothing is counted, sorted or worded here. */
export function Statement<Row extends readonly Cell[] | Record<string, unknown>>({
  caption,
  head,
  rows,
  total,
  cell,
  rowKey,
  className,
  tips,
}: {
  caption?: ReactNode;
  head: StatementHead[];
  rows: Row[];
  /** the total row's cells, drawn under a double rule */
  total?: Cell[];
  cell?: (row: Row, column: number) => ReactNode | undefined;
  rowKey?: (row: Row, index: number) => string;
  className?: string;
  /** each column's help behind an ⓘ beside its name, not under the table (look B: no help line repeated) */
  tips?: boolean;
}) {
  const id = useId();
  const plain = (row: Row, column: number): ReactNode => {
    const drawn = cell?.(row, column);
    if (drawn !== undefined) return drawn;
    return Array.isArray(row) ? (row[column] as Cell) : null;
  };
  const helps = head.filter((column) => column.help);
  const classes = (column: StatementHead) => [column.num && "num", column.narrow && "hide-narrow"].filter(Boolean).join(" ") || undefined;
  return (
    <>
      <table className={className ? `statement ${className}` : "statement"}>
        {caption && <caption>{caption}</caption>}
        <thead>
          <tr>
            {head.map((column, index) => (
              <th key={`${index}-${column.name}`} scope="col" className={classes(column)}>
                {column.name}
                {column.help && (tips ? <InfoTip label={column.name}>{column.help}</InfoTip> : <span className="unseen">: {column.help}</span>)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={rowKey ? rowKey(row, index) : index}>
              {head.map((column, at) => (
                <td key={`${at}-${column.name}`} className={classes(column)}>
                  {plain(row, at)}
                </td>
              ))}
            </tr>
          ))}
          {total && (
            <tr className="total">
              {head.map((column, at) => (
                <td key={`${at}-${column.name}`} className={classes(column)}>
                  {total[at]}
                </td>
              ))}
            </tr>
          )}
        </tbody>
      </table>
      {!tips && helps.length > 0 && (
        <div className="statement-help quiet" id={`${id}-help`}>
          {helps.map((column) => (
            <Fragment key={column.name}>
              <p>
                <b>{column.name}</b> {column.help}
              </p>
            </Fragment>
          ))}
        </div>
      )}
    </>
  );
}
