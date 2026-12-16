import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { get } from "./api";
import { EndedLines, OpenLines } from "./pages/handover/Way";
import type { WayCompany } from "./types/handover";
import type { DealRecord, Fact, ForecastData, ProofData, ToneLine } from "./types/proof";
import { type StateItem, StateLine } from "./ui/Band";
import { Kick, Pane, Pill, Tile } from "./ui/Deck";
import { Figure, OddsLine } from "./ui/Figure";
import { Fold, Said } from "./ui/Fold";
import { Icon, IconOf, isIcon } from "./ui/Icons";
import { Tag } from "./ui/Mark";
import { Tenths } from "./ui/pictures/Small";
import { ScrollRegion } from "./ui/ScrollRegion";
import { Tabs } from "./ui/Tabs";

// Background and proof in look B (November 30, 2026): the one fold at the foot of a company's page, a tall bar with its
// drawing, Python's words and the number of tabs it holds. Open, it shows the labels the top leaves out (tone, files,
// fee, owner), what the added files changed, and a tab for each part, picked by Python's key. Nothing in it is needed to
// act, so it is read from the service only when the person opens it.
//
// The Forecast is not a tab (Prithvi, November 30, 2026: "take it to the top where I can see it"): it is the last of the
// actions at the top of the page, and ForecastPart reads it from the service when that action is opened. It is the
// chance as ten cubes and its figure ("About 7 in 10"); how it was made is folded under it. It decides nothing.

export function Proof({ id, review, at, title, count, chips }: { id: string; review: string; at?: { tab: string; record: string }; title?: string; count?: number; chips?: StateItem[] }) {
  // an address that names a tab (a search result's: ?tab=history&record=) opens the fold on that tab
  const [opened, setOpened] = useState(Boolean(at?.tab));
  return (
    <Fold bar summary={<span className="co-proof-words">{title}</span>} icon={<Icon name="sheet" />} count={count} defaultOpen={Boolean(at?.tab)} onOpen={() => setOpened(true)} className="co-proof">
      {opened && <ProofTabs id={id} review={review} at={at} chips={chips ?? []} />}
    </Fold>
  );
}

function ProofTabs({ id, review, at, chips }: { id: string; review: string; at?: { tab: string; record: string }; chips: StateItem[] }) {
  const proof = useQuery({ queryKey: ["proof", id, review], queryFn: () => get<ProofData>(`/api/accounts/${encodeURIComponent(id)}/proof?review=${encodeURIComponent(review)}`) });
  const [picked, setTab] = useState<number | null>(null);
  if (proof.isPending) return <p className="quiet co-proof-wait">Reading the record…</p>;
  if (proof.isError)
    return (
      <Said tone="problem" quiet>
        <p>{proof.error.message}</p>
      </Said>
    );
  const data = proof.data;
  // the tab the address names, by Python's key for it, until the person picks another
  // each tab's key, in the tabs' order (dashboard/views/proof.py, KEYS); an older answer without keys: the eleven
  const keys = data.keys?.length === data.tabs.length ? data.keys : KEYS.slice(0, data.tabs.length);
  const named = at?.tab ? keys.indexOf(at.tab) : -1;
  const tab = Math.min(picked ?? (named >= 0 ? named : 0), keys.length - 1);
  return (
    <div className="co-proof-body">
      {(chips.length > 0 || data.fresh.length > 0) && (
        <div className="co-proof-top">
          <StateLine items={chips} />
          {data.fresh.map((line) => (
            <p key={line} className="sentence co-fresh">
              {line}
            </p>
          ))}
        </div>
      )}
      {/* ui/Tabs: one Tab stop, the arrows move between the tabs; each panel is picked by Python's key */}
      <Tabs label={data.title} tabs={keys.map((key, index) => ({ key, name: data.tabs[index], icon: <IconOf name={data.tab_icons?.[index]} /> }))} chosen={keys[tab]} onChoose={(key) => setTab(keys.indexOf(key))}>
        <div className="co-panel">
          {keys[tab] === "time_line" && <TimeLine data={data.time_line} />}
          {keys[tab] === "people" && <People data={data.people} />}
          {keys[tab] === "tone" && <Tone data={data.tone} />}
          {keys[tab] === "priority" && <Priority data={data.priority} />}
          {keys[tab] === "how" && <How data={data.how} />}
          {keys[tab] === "history" && <History data={data.history} record={at?.record} />}
          {keys[tab] === "deals" && <Deals data={data.deals} />}
          {keys[tab] === "facts" && <FactsTab data={data.facts} />}
          {keys[tab] === "team" && <Team data={data.team} />}
          {keys[tab] === "spend" && <Spend data={data.spend} />}
          {keys[tab] === "way" && data.way && <Way data={data.way} />}
        </div>
      </Tabs>
    </div>
  );
}

const KEYS = ["time_line", "people", "tone", "priority", "how", "history", "deals", "facts", "team", "spend", "way"];

/** "Way of working" (dashboard/way.py, way.company): this company's open sale against its leader's own way, and each of
    its finished sales with what the forecast said before it ended. Every sentence and label is Python's. */
function Way({ data }: { data: WayCompany }) {
  return (
    <div className="proof-way">
      <h3 className="co-h">{data.title}</h3>
      {data.empty && <p className="sentence">{data.empty}</p>}
      {data.open_title && <Kick as="h4">{data.open_title}</Kick>}
      {data.open.map((item) => (
        <div key={`${item.id}-${item.opportunity}`} className="proof-way-part">
          <OpenLines item={item} labels={data.labels} />
        </div>
      ))}
      {data.ended_title && <Kick as="h4">{data.ended_title}</Kick>}
      {data.ended_lede && <p className="quiet">{data.ended_lede}</p>}
      {data.ended.map((sale) => (
        <div key={`${sale.id}-${sale.opportunity}`} className="proof-way-part">
          <EndedLines sale={sale} labels={data.labels} />
        </div>
      ))}
      <p className="quiet proof-way-not">{data.not}</p>
    </div>
  );
}

function TimeLine({ data }: { data: ProofData["time_line"] }) {
  if (data.empty) return <p className="sentence">{data.empty}</p>;
  return (
    <>
      <h3 className="co-h">{data.title}</h3>
      <ol className="co-path">
        {(data.stages ?? []).map((item, index) => (
          <li key={index}>
            <span className="co-when">{item.date}</span>
            <b>{item.stage}</b>
          </li>
        ))}
      </ol>
      <ul className="co-lines">
        {(data.events ?? []).map((item, index) => (
          <li key={index}>
            <IconOf name={item.icon} className="co-kind" />
            <span className="co-when">{item.date}</span>
            <span>
              {item.summary} {item.note && <Tag>{item.note}</Tag>}
            </span>
          </li>
        ))}
      </ul>
    </>
  );
}

function People({ data }: { data: ProofData["people"] }) {
  if (data.empty) return <p className="sentence">{data.empty}</p>;
  const pills = (people: { name: string; role: string; tags: string }[]) => (
    <ul className="pills">
      {people.map((person) => (
        <Pill key={`${person.name}-${person.role}`} name={person.name} role={person.role}>
          {person.tags && <Tag>{person.tags}</Tag>}
        </Pill>
      ))}
    </ul>
  );
  return (
    <div className="co-stack">
      <Kick as="h3" icon={<Icon name="people" />}>
        {data.deciders_title}
      </Kick>
      {pills(data.deciders ?? [])}
      {data.deciders_empty && <p className="quiet">{data.deciders_empty}</p>}
      {data.others_title && (
        <>
          <Kick as="h3" icon={<Icon name="person" />}>
            {data.others_title}
          </Kick>
          {pills(data.others ?? [])}
        </>
      )}
    </div>
  );
}

function ToneText({ line }: { line: ToneLine }) {
  return (
    <li className="co-tone-line">
      <p className="co-msg-head">
        <span>{line.when}</span>
        <Tag>{line.tone}</Tag>
        {line.probable && <Tag inferred>{line.probable}</Tag>}
      </p>
      <q className="quote">{line.parts.map(([text, kind], index) => (kind ? <b key={index} className={`co-word co-word-${kind}`}>{text}</b> : <span key={index}>{text}</span>))}</q>
    </li>
  );
}

function Tone({ data }: { data: ProofData["tone"] }) {
  if (data.empty) return <p className="sentence">{data.empty}</p>;
  return (
    <>
      <h3 className="co-h">{data.title}</h3>
      <p className="sentence">{data.summary}</p>
      <ul className="co-tone">
        {(data.lines ?? []).map((line, index) => (
          <ToneText key={index} line={line} />
        ))}
      </ul>
      <p className="quiet">{data.caveat}</p>
      {data.all_title && (
        <Fold quiet summary={data.all_title}>
          <ul className="co-tone">
            {(data.all ?? []).map((line, index) => (
              <ToneText key={index} line={line} />
            ))}
          </ul>
        </Fold>
      )}
    </>
  );
}

function Priority({ data }: { data: ProofData["priority"] & { attention?: string } }) {
  return (
    <div className="co-two-cols">
      <div className="co-stack">
        <h3 className="co-h">{data.title}</h3>
        <Figure n={data.score} short={data.band} size="l" />
        {data.attention && <p className="quiet">{data.attention}</p>}
        <ul className="co-points">
          {data.components.map((item, index) => (
            <li key={index} data-minus={item.minus || undefined}>
              <span className="co-pts">{item.points}</span>
              <span>
                {item.text}
                <span className="co-bar" aria-hidden="true">
                  <i style={{ width: `${item.share}%` }} />
                </span>
              </span>
            </li>
          ))}
        </ul>
      </div>
      <div className="co-stack">
        <h3 className="co-h">{data.profile_title}</h3>
        {data.activity_title && <Kick as="h4">{data.activity_title}</Kick>}
        {data.activity.map((line) => (
          <p key={line} className="sentence">
            {line}
          </p>
        ))}
        <Kick as="h4">{data.details_title}</Kick>
        {data.icp_text && <p className="sentence">{data.icp_text}</p>}
        {data.profile.map((line) => (
          <p key={line} className="sentence">
            {line}
          </p>
        ))}
        <p className="quiet">{data.keep}</p>
      </div>
    </div>
  );
}

function How({ data }: { data: ProofData["how"] }) {
  return (
    <div className="co-stack">
      {data.draft && (
        <Pane className="co-draft-pane">
          <Kick as="h3" icon={<Icon name="spark" className="ai" />}>
            {data.draft.title}
          </Kick>
          <p className="quiet">{data.draft.label}</p>
          <p className="sentence">{data.draft.summary}</p>
          <ul className="co-list">
            {data.draft.reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </Pane>
      )}
      {data.rejected && <p className="quiet">{data.rejected}</p>}
      {data.parts.length > 0 && (
        <>
          <h3 className="co-h">{data.title}</h3>
          <p className="quiet sentence">{data.lede}</p>
          {data.parts.map((part) => (
            <Tile key={part.title} pad className="co-trace">
              <h4 className="co-trace-title">{part.title}</h4>
              {part.rule && <p className="quiet">{part.rule}</p>}
              {part.records.map((record, index) => (
                <p key={index} className="co-rec">
                  <span className="co-when">{record.when}</span> <b>{record.label}</b> {record.quote} <span className="quiet">· {record.basis}</span>{" "}
                  {record.tags.map((tag) => (
                    <Tag key={tag}>{tag}</Tag>
                  ))}
                </p>
              ))}
              {[part.empty, part.more, part.alone].filter(Boolean).map((line) => (
                <p key={line} className="quiet">
                  {line}
                </p>
              ))}
              {part.sources_title && (
                <Fold quiet summary={part.sources_title}>
                  {part.sources.map((line) => (
                    <p key={line} className="quiet">
                      {line}
                    </p>
                  ))}
                </Fold>
              )}
            </Tile>
          ))}
        </>
      )}
      {data.none && <p className="quiet">{data.none}</p>}
    </div>
  );
}

function History({ data, record }: { data: ProofData["history"]; record?: string }) {
  // the record a search result's address names: brought into view once, and marked as the one asked for
  const found = useRef<HTMLLIElement>(null);
  useEffect(() => {
    found.current?.focus({ preventScroll: true }); // the record asked for gets the focus, not the page (finding A23)
    found.current?.scrollIntoView({ block: "center" }); // in braces: a newer browser's scrollIntoView returns a promise
  }, [record]);
  let first = true;
  return (
    <>
      <Kick as="h3" icon={<Icon name="proposal" />}>
        {data.opps_title}
      </Kick>
      {data.opps_empty && <p className="quiet">{data.opps_empty}</p>}
      {data.opps.map((line) => (
        <p key={line} className="sentence co-opp">
          {line}
        </p>
      ))}
      <h3 className="co-h">{data.title}</h3>
      {data.empty && <p className="quiet">{data.empty}</p>}
      <ul className="co-lines">
        {data.events.map((item, index) => {
          const asked = Boolean(record) && String(item.record_id ?? "") === record;
          const ref = asked && first ? found : undefined;
          if (asked) first = false;
          return (
            <li key={index} ref={ref} tabIndex={ref ? -1 : undefined} className={asked ? "asked-for" : undefined} aria-current={asked ? "true" : undefined}>
              <IconOf name={item.icon} className="co-kind" />
              <span className="co-when">{item.date}</span>
              <span>
                {item.summary}{" "}
                {item.tags.map((tag) => (
                  <Tag key={tag}>{tag}</Tag>
                ))}
              </span>
            </li>
          );
        })}
      </ul>
    </>
  );
}

/** Deal by deal: each deal on the deal file by the review date, what the CRM says of it (its claim, not evidence)
    and the records that name it, newest first. Every line opens to its row as it is in the file. */
function Deals({ data }: { data: ProofData["deals"] }) {
  return (
    <div className="co-stack">
      <h3 className="co-h">{data.title}</h3>
      {data.lede && <p className="quiet sentence">{data.lede}</p>}
      {data.crm_note && <p className="quiet sentence">{data.crm_note}</p>}
      {data.empty && <p className="sentence">{data.empty}</p>}
      {data.deals.map((deal) => (
        <Tile key={deal.id} pad className="co-deal">
          <section aria-label={deal.name}>
            <h4 className="co-deal-name">
              {deal.name} <span className="quiet">{deal.id}</span>
            </h4>
            <dl className="co-facts">
              {deal.facts.map((fact) => (
                <div key={fact.label}>
                  <dt>{fact.label}</dt>
                  <dd>{fact.value}</dd>
                </div>
              ))}
            </dl>
            <details className="co-record crm-says">
              <summary>
                <b>{deal.crm.label}</b> {deal.crm.stage} <span className="quiet">{deal.crm.when}</span>
              </summary>
              <FileRow source={deal.crm.source} fields={deal.crm.fields} />
            </details>
            {deal.records_title && <Kick as="h5">{deal.records_title}</Kick>}
            {deal.records_empty && <p className="quiet">{deal.records_empty}</p>}
            <DealRecords records={deal.records} />
          </section>
        </Tile>
      ))}
      {data.others_title && (
        <Tile pad className="co-deal">
          <section aria-label={data.others_title}>
            <h4 className="co-deal-name">{data.others_title}</h4>
            <p className="quiet">{data.others_note}</p>
            {data.others.map((group) => (
              <div key={group.id}>
                <Kick as="h5">{group.line}</Kick>
                <DealRecords records={group.records} />
              </div>
            ))}
          </section>
        </Tile>
      )}
    </div>
  );
}

function DealRecords({ records }: { records: DealRecord[] }) {
  if (!records.length) return null;
  return (
    <ul className="co-deal-records">
      {records.map((record, index) => (
        <li key={index}>
          <details className="co-record">
            <summary>
              <span className="co-when">{record.date}</span> {isIcon(record.icon) ? <IconOf name={record.icon} label={record.kind} className="co-kind" /> : <span className="quiet">{record.kind}</span>} {record.said}{" "}
              {record.tags.map((tag) => (
                <Tag key={tag}>{tag}</Tag>
              ))}
            </summary>
            <FileRow source={record.source} fields={record.fields} />
          </details>
        </li>
      ))}
    </ul>
  );
}

/** Where a line came from, and the row as it is in the file: text, never markup. */
function FileRow({ source, fields }: { source: string; fields: [string, string][] }) {
  return (
    <div className="co-file-row">
      <p className="quiet">{source}</p>
      <dl className="record-row-fields">
        {fields.map(([name, value]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function FactList({ items, none }: { items: Fact[]; none: string }) {
  if (!items.length) return none ? <p className="quiet">{none}</p> : null;
  return (
    <ul className="co-list">
      {items.map((item) => (
        <li key={item.text}>
          {item.text} {item.times && <span className="quiet">{item.times}</span>}
        </li>
      ))}
    </ul>
  );
}

function FactsTab({ data }: { data: ProofData["facts"] }) {
  return (
    <div className="co-stack">
      <Kick as="h3" icon={<Icon name="check" />}>
        {data.known_title}
      </Kick>
      <FactList items={data.known} none={data.none} />
      <p className="quiet">{data.caveat}</p>
      <Kick as="h3" icon={<Icon name="info" />}>
        {data.inferred_title}
      </Kick>
      <FactList items={data.inferred} none={data.none} />
    </div>
  );
}

/** The company's share of the marketing budgets: an estimate by a written rule, said so beside its title. */
function Spend({ data }: { data: ProofData["spend"] }) {
  return (
    <div className="co-stack">
      <h3 className="co-h co-h-tag">
        {data.title} <Tag inferred>{data.tag}</Tag>
      </h3>
      {data.empty ? (
        <p className="sentence">{data.empty}</p>
      ) : (
        <>
          <p className="sentence">{data.line}</p>
          <ScrollRegion name={data.title}>
            <table className="counts-table co-table">
              <thead>
                <tr>
                  {data.head.map((name, index) => (
                    <th key={name} className={index ? "num" : undefined}>
                      {name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row) => (
                  <tr key={row.id}>
                    <td>{row.name}</td>
                    <td className="num">{row.budget}</td>
                    <td className="num">{row.reached}</td>
                    <td className="num">{row.share}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr>
                  <td colSpan={3}>{data.tag}</td>
                  <td className="num">{data.total}</td>
                </tr>
              </tfoot>
            </table>
          </ScrollRegion>
        </>
      )}
      {data.notes.map((note) => (
        <p key={note} className="quiet sentence">
          {note}
        </p>
      ))}
    </div>
  );
}

/** Python's sentence after its figure ("that ABC Corp signs by May 29, 2027."), with the day it names drawn strong:
    the sentence is `<figure_label> that <company> signs by <by>.`, drawn in its own order in two sizes. */
function After({ line, figure, by }: { line: string; figure: string; by: string }) {
  if (!figure || !line.startsWith(figure)) return <p className="co-by">{line}</p>;
  const rest = line.slice(figure.length).trim();
  const cut = by ? rest.lastIndexOf(by) : -1;
  if (cut < 0) return <p className="co-by">{rest}</p>;
  return (
    <p className="co-by">
      {rest.slice(0, cut)}
      <b>{by}</b>
      {rest.slice(cut + by.length)}
    </p>
  );
}

/** The Forecast action's part: read from the service only when it is opened (the forecast learns on first use), then
    drawn by Forecast. */
export function ForecastPart({ id, review }: { id: string; review: string }) {
  const found = useQuery({ queryKey: ["forecast", id, review], queryFn: () => get<ForecastData>(`/api/accounts/${encodeURIComponent(id)}/forecast?review=${encodeURIComponent(review)}`) });
  if (found.isPending) return <p className="quiet co-proof-wait">Reading the record…</p>;
  if (found.isError)
    return (
      <Said tone="problem" quiet>
        <p>{found.error.message}</p>
      </Said>
    );
  return (
    <div className="co-panel co-panel-flush co-forecast-part">
      <Forecast data={found.data} />
    </div>
  );
}

/** The forecast: learned from past sales, labelled a forecast that may be wrong. The chance as ten cubes and its
    figure, the day it speaks of, and what raised (or lowered) it in a few words; what moved it in full, the person's
    own companies added up, how it was made and how it did on companies it had not seen, folded under "How it was
    made". It decides nothing. */
export function Forecast({ data }: { data: ForecastData }) {
  const chance = data.n !== null && data.n !== undefined && data.of ? { n: data.n, of: data.of } : null;
  return (
    <div className="co-forecast">
      <h3 className="unseen">{data.title}</h3>
      <div className="co-fc-left">
        <Tag inferred size="l" icon={<Icon name="info" />}>
          {data.tag_short || data.tag}
        </Tag>
        {data.empty ? (
          <p className="sentence">{data.empty}</p>
        ) : (
          <>
            {chance && <Tenths chance={chance} />}
            {data.figure_label ? <OddsLine text={data.figure_label} n={data.n} /> : null}
            <After line={data.line} figure={data.figure_label ?? ""} by={data.by ?? ""} />
          </>
        )}
        {data.which && <p className="quiet sentence">{data.which}</p>}
      </div>
      <div className="co-fc-right">
        {data.moved.length > 0 && (
          <>
            <Kick as="h4" icon={<Icon name="trend-up" />}>
              {data.moved_title_short || data.moved_title}
            </Kick>
            {data.moved.map((item) => (
              <Tile key={item.text} className="tile-l">
                <span className="tile-glyph" aria-hidden="true">
                  {item.glyph}
                </span>
                <span title={item.text}>{item.short || item.text}</span>
              </Tile>
            ))}
          </>
        )}
        {data.how_title && (
          <Fold quiet summary={data.how_title} className="co-how">
            <div className="co-stack">
              {data.both && <p className="sentence">{data.both}</p>}
              {data.moved.length > 0 && (
                <>
                  <Kick as="h5">{data.moved_title}</Kick>
                  <ul className="co-list">
                    {data.moved.map((item) => (
                      <li key={item.text}>
                        {item.text} <span className="quiet">({item.effect})</span>
                      </li>
                    ))}
                  </ul>
                </>
              )}
              {data.moved_note && <p className="quiet sentence">{data.moved_note}</p>}
              {data.unseen.map((line) => (
                <p key={line} className="quiet sentence">
                  {line}
                </p>
              ))}
              {data.totals.length > 0 && (
                <>
                  <Kick as="h5">{data.totals_title}</Kick>
                  {data.totals.map((line) => (
                    <p key={line} className="sentence">
                      {line}
                    </p>
                  ))}
                </>
              )}
              <p className="quiet sentence">{data.not}</p>
              {data.forward && <p className="quiet sentence">{data.forward}</p>}
              {data.how.map((line) => (
                <p key={line} className="quiet sentence">
                  {line}
                </p>
              ))}
            </div>
          </Fold>
        )}
      </div>
    </div>
  );
}

function Team({ data }: { data: ProofData["team"] }) {
  return (
    <div className="co-stack">
      {data.lines.map((line) => (
        <p key={line} className="sentence">
          {line}
        </p>
      ))}
      <FactList items={data.facts} none="" />
    </div>
  );
}
