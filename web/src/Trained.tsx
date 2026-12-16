import { useQuery } from "@tanstack/react-query";

import { get } from "./api";
import { InfoTip } from "./ui/Chips";
import { Figure } from "./ui/Figure";
import { Fold, Said } from "./ui/Fold";
import { Tag } from "./ui/Mark";
import { ScrollRegion } from "./ui/ScrollRegion";

/** The Trained model, an action at the top of a company's page after Forecast (GET /api/accounts/{id}/trained;
    dashboard/trained.py): this company's written and learned points, the test on companies the model never saw as
    two numbers, and the table part by part, folded. Few words: what explains stands behind an ⓘ. It decides nothing.
    Every number and word is Python's. Side branch trained-model, not joined to the main project. */
interface Figured {
  key: string;
  n: number;
  of?: number;
  short: string;
}

export interface TrainedData {
  title: string;
  tag: string;
  info: string;
  info_label: string;
  empty: string;
  figures: Figured[];
  company_note: string;
  test_title: string;
  test: Figured[];
  test_info: string;
  test_info_label: string;
  table_title: string;
  table_info: string;
  table_info_label: string;
  columns: string[];
  rows: { key: string; part: string; written: string; learned: string; few: boolean }[];
}

export function TrainedPart({ id, review }: { id: string; review: string }) {
  const found = useQuery({ queryKey: ["trained", id, review], queryFn: () => get<TrainedData>(`/api/accounts/${encodeURIComponent(id)}/trained?review=${encodeURIComponent(review)}`) });
  if (found.isPending) return <p className="quiet co-proof-wait">Reading the record…</p>;
  if (found.isError)
    return (
      <Said tone="problem" quiet>
        <p>{found.error.message}</p>
      </Said>
    );
  const data = found.data;
  return (
    <div className="co-panel co-panel-flush co-trained">
      <div className="co-stack">
        {/* the part's own heading already says the title: here only the tag and its ⓘ */}
        <p className="co-h-tag">
          <Tag inferred>{data.tag}</Tag>
          {data.info && <InfoTip label={data.info_label}>{data.info}</InfoTip>}
        </p>
        {data.empty ? (
          <p className="sentence">{data.empty}</p>
        ) : (
          <>
            {data.figures.length > 0 && (
              <div className="co-trained-figs">
                {data.figures.map((figure) => (
                  <Figure key={figure.key} n={figure.n} short={figure.short} size="l" />
                ))}
              </div>
            )}
            {data.company_note && <p className="quiet sentence">{data.company_note}</p>}
            <h4 className="co-h">
              {data.test_title} <InfoTip label={data.test_info_label}>{data.test_info}</InfoTip>
            </h4>
            <div className="co-trained-figs">
              {data.test.map((figure) => (
                <Figure key={figure.key} n={figure.n} of={figure.of} short={figure.short} size="l" />
              ))}
            </div>
            <Fold quiet summary={data.table_title} className="co-how">
              {/* the ⓘ above the table, so its note opens over the table and is never cut by the fold's edge */}
              <p className="quiet sentence">
                <InfoTip label={data.table_info_label}>{data.table_info}</InfoTip>
              </p>
              <ScrollRegion name={data.table_title}>
                <table className="counts-table co-table">
                  <thead>
                    <tr>
                      {data.columns.map((name, index) => (
                        <th key={name} className={index ? "num" : undefined}>
                          {name}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.rows.map((row) => (
                      <tr key={row.key}>
                        <td>{row.part}</td>
                        <td className="num">{row.written}</td>
                        <td className={row.few ? "num quiet" : "num"}>{row.learned}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </ScrollRegion>
            </Fold>
          </>
        )}
      </div>
    </div>
  );
}
