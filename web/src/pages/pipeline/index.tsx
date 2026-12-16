// Pipeline in look B, "Command deck" (November 30, 2026). B's designer drew no Pipeline; it takes B's language: the
// deck at the top (the review date, the three views as big figures, the stages as a strip of chevrons with their
// counts), then one line a company in a dense table: its need's band and word, the stage as a chevron, the points,
// the trend and the confidence, the tone, the heartbeat line with the days quiet, the fee and the next step. Every
// word, count, order and key is Python's (GET /api/pipeline, dashboard/views/pipeline.py); this page only draws them.
// The filters live in the address, so Back and a reload keep them; a box shows its new value at once while the
// narrowed lines come.
import "./pipeline.css";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Link, useLocation, useSearchParams } from "react-router";

import { get } from "../../api";
import type { PipelineColumn, PipelinePage as Answer, PipelineRow } from "../../types/pipeline";
import { Check, Cover, DateStep, Deck, Empty, Figure, Icon, IconOf, InfoTip, MarkWord, MoveChip, Pulse, Said, useWords, Waiting } from "../../ui";
import { remember, useCameBack } from "../../ui/Row";
import { StageChip } from "./StageChip";

/** The address of a company's page on the review date shown. */
function companyHref(id: string, review: string) {
  return `/account/${encodeURIComponent(id)}?review=${encodeURIComponent(review)}`;
}

export function PipelinePage() {
  const { words } = useWords();
  const [search, setSearch] = useSearchParams();
  const [typed, setTyped] = useState(search.get("q") ?? "");
  // the stage of the company pointed at or focused in the table, lit in the strip of stages
  const [hot, setHot] = useState<string | null>(null);
  const asked = new URLSearchParams();
  for (const key of ["review", "q", "view", "act_now", "files", "owner", "stage"]) {
    const value = search.get(key);
    if (value) asked.set(key, value);
  }
  const address = `/api/pipeline${asked.size ? `?${asked}` : ""}`;
  const page = useQuery({ queryKey: ["pipeline", address], queryFn: () => get<Answer>(address), placeholderData: keepPreviousData });

  // the search goes into the address as it is typed, without a step in the history for each letter
  useEffect(() => {
    if ((search.get("q") ?? "") === typed) return;
    const next = new URLSearchParams(search);
    if (typed) next.set("q", typed);
    else next.delete("q");
    setSearch(next, { replace: true });
  }, [typed, search, setSearch]);

  const set = (changes: Record<string, string | null>, push = false) => {
    const next = new URLSearchParams(search);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    setSearch(next, { replace: !push });
  };

  if (page.isPending) return <Waiting say={words?.reading_list} shape="table" />;
  if (page.isError)
    return (
      <Said tone="problem">
        <p>{page.error.message}</p>
      </Said>
    );
  const data = page.data;
  if (data.empty) {
    return (
      <article className="pl">
        <Cover lines={data.cover} note={data.cover_note} links={data.cover_links} />
        <h1 className="pl-title">{data.title ?? data.empty}</h1>
        <Empty say={data.empty} />
      </article>
    );
  }
  const at = data.dates.findIndex((item) => item.review === data.review);
  const step = (by: -1 | 1) => {
    const to = data.dates[at + by];
    if (to) set({ review: to.review }, true);
  };
  const owner = data.owner;
  return (
    <article className="pl" aria-busy={page.isPlaceholderData}>
      <Cover lines={data.cover} note={data.cover_note} links={data.cover_links} />
      {data.newer && (
        <Said tone="note">
          <p>{data.newer}</p>
        </Said>
      )}
      <div className="pl-deck">
        <Deck
          label={data.title}
          top={
            <>
              <h1 className="pl-title">{data.title}</h1>
              <DateStep
                label={data.date_label}
                date={data.review_short}
                before={{ name: data.labels.before, onPress: () => step(-1), disabled: at <= 0 }}
                after={{ name: data.labels.after, onPress: () => step(1), disabled: at < 0 || at >= data.dates.length - 1 }}
                at={at}
                of={data.dates.length}
              />
            </>
          }
          end={
            <>
              {owner && (
                <span className="pl-pick">
                  <Icon name="people" />
                  <select
                    key={`owner-${search.get("owner")}`}
                    aria-label={owner.label}
                    title={owner.label}
                    defaultValue={owner.options.includes(search.get("owner") ?? "") ? (search.get("owner") as string) : owner.chosen}
                    onChange={(event) => set({ owner: event.target.value === owner.options[0] ? null : event.target.value })}
                  >
                    {owner.options.map((option) => (
                      <option key={option}>{option}</option>
                    ))}
                  </select>
                </span>
              )}
              <label className="pl-find">
                <Icon name="find" />
                <input type="search" className="input" value={typed} placeholder={data.search.placeholder} aria-label={data.search.label} autoComplete="off" spellCheck={false} onChange={(event) => setTyped(event.target.value)} />
              </label>
            </>
          }
          hero={
            <div className="pl-views" role="group">
              {data.views.map((view) => (
                <button
                  key={view.key}
                  type="button"
                  className="pl-view"
                  aria-pressed={view.on}
                  onClick={() => {
                    if (!view.on) set({ view: view.key === data.views[0]?.key ? null : view.key, act_now: null });
                  }}
                >
                  <Figure n={view.n} short={view.short} size="l" tone={view.key === "act" ? "act" : undefined} />
                </button>
              ))}
            </div>
          }
        >
          <Stages stages={data.stages} hot={hot} onPress={(key) => set({ stage: key }, true)} />
        </Deck>
      </div>
      {data.stage_filter && (
        <p className="pl-stage-on" role="status">
          <span>{data.stage_filter.words}</span>
          <button type="button" className="btn btn-quiet btn-s" onClick={() => set({ stage: null }, true)}>
            {data.stage_filter.clear}
          </button>
        </p>
      )}
      {data.files && (
        <div className="pl-checks">
          <Check label={data.files.label} checked={search.get("files") === "true"} onChange={(on) => set({ files: on ? "true" : null })} />
        </div>
      )}
      {data.none ? (
        <Empty say={data.none} />
      ) : (
        <section className="pl-pane" aria-label={data.title}>
          <Table data={data} onHot={setHot} />
          <p className="pl-shown">{data.shown}</p>
        </section>
      )}
    </article>
  );
}

/** The stages as a strip of chevrons, each with its count as a figure over it, in Python's order; Stalled and Closed
    lost (by their keys) stand apart after a hairline, as plain figures: they are off the way to a signature. Each is a
    button: pressed, the table shows that stage's companies (Python filters; pressed again, every stage). The stage of
    the company pointed at or focused in the table is lit (hot), so a line shows where it stands. */
function Stages({ stages, hot, onPress }: { stages: Answer["stages"]; hot: string | null; onPress: (key: string | null) => void }) {
  const off = new Set(["stalled", "lost"]);
  const ahead = stages.filter((stage) => !off.has(stage.stage_key));
  const aside = stages.filter((stage) => off.has(stage.stage_key));
  const item = (stage: Answer["stages"][number]) => (
    <li key={stage.stage} className="pl-sg" data-stage={stage.stage_key} data-on={stage.on || undefined} data-hot={hot === stage.stage_key || undefined}>
      <button type="button" className="pl-sg-press" aria-pressed={Boolean(stage.on)} title={stage.press} onClick={() => onPress(stage.on ? null : stage.stage_key)}>
        <span className="pl-sg-n">{stage.n}</span>
        <span className="pl-sg-shape">
          <span aria-hidden={stage.label !== stage.short || undefined}>{stage.short}</span>
          {stage.label !== stage.short && <span className="unseen">{stage.label}</span>}
        </span>
      </button>
    </li>
  );
  return (
    <div className="pl-stages">
      <ol className="pl-stage-strip">{ahead.map(item)}</ol>
      {aside.length > 0 && <ul className="pl-stage-aside">{aside.map(item)}</ul>}
    </div>
  );
}

/** The table: Python's columns in Python's order, each drawn by its key. One line a company; the whole line opens it
    (a stretched link, its Open at the right edge: j and k walk them). */
function Table({ data, onHot }: { data: Answer; onHot: (key: string | null) => void }) {
  const keys = data.column_keys;
  const shorts = new Map(data.stages.map((stage) => [stage.stage_key, stage.short]));
  const extra = keys.filter((key) => key === "owner" || key === "files").length;
  return (
    <div className="pl-table" role="table" aria-label={data.title} data-extra={extra || undefined}>
      <div role="rowgroup">
        <div className="pl-row pl-head" role="row">
          {data.columns.map((name, index) => (
            <span key={name} role="columnheader" className={`pl-c pl-${keys[index] || "x"}`}>
              <span className="pl-head-word">{name}</span>
              {data.help[name] && (
                <InfoTip label={name} align={index > data.columns.length / 2 ? "end" : "start"}>
                  {data.help[name]}
                </InfoTip>
              )}
            </span>
          ))}
          <span role="columnheader" className="pl-c pl-go">
            <span className="unseen">{data.labels.open}</span>
          </span>
        </div>
      </div>
      <div role="rowgroup">
        {data.rows.map((row) => (
          <Line key={row.id} row={row} data={data} shorts={shorts} onHot={onHot} />
        ))}
      </div>
    </div>
  );
}

function Line({ row, data, shorts, onHot }: { row: PipelineRow; data: Answer; shorts: Map<string, string>; onHot: (key: string | null) => void }) {
  const link = useRef<HTMLAnchorElement>(null);
  const { pathname } = useLocation();
  const back = useCameBack(row.id, link);
  const name = row.cells[data.columns[data.column_keys.indexOf("company")]] ?? "";
  const cell = (key: PipelineColumn, column: string): ReactNode => {
    const words = row.cells[column] ?? "";
    switch (key) {
      case "company":
        return (
          <>
            <b className="pl-name">{words}</b>
            <MoveChip move={row.move} />
          </>
        );
      case "stage":
        return <StageChip stageKey={row.stage_key} short={shorts.get(row.stage_key) ?? words} full={words} />;
      case "need":
        return <MarkWord kind={row.need.kind}>{row.need.word}</MarkWord>;
      case "points":
        return (
          <span className="pl-pts">
            <span className="pl-pts-n">{words}</span>
            <span className="pl-pts-bar" aria-hidden="true">
              <i style={{ width: `${row.share}%` }} />
            </span>
          </span>
        );
      case "trend":
        return (
          <span className="pl-tr" data-trend={row.trend_kind || undefined}>
            {row.trend_glyph && (
              <span className="pl-glyph" aria-hidden="true">
                {row.trend_glyph}
              </span>
            )}
            {words}
          </span>
        );
      case "confidence":
        return (
          <span className="pl-cf">
            <IconOf name={row.icons?.[column]} />
            {words}
          </span>
        );
      case "quiet":
        if (row.quiet_days === null || row.quiet_days === undefined) return <span className="pl-qt-word">{words}</span>;
        return (
          <span className={row.quiet ? "pl-qt is-long" : "pl-qt"} title={words}>
            <span className="pl-pulse">
              <Pulse points={row.pulse} quiet={row.quiet_days} days={data.pulse_labels.days} />
            </span>
            <span className="pl-qt-n">
              <span aria-hidden="true">{row.quiet_short || row.quiet_days}</span>
              <span className="unseen">
                {row.quiet_days} {row.quiet_label}
              </span>
            </span>
          </span>
        );
      case "step":
        return <span className="pl-st">{words}</span>;
      default:
        return words;
    }
  };
  return (
    <div
      className={back ? "pl-row pl-line is-back" : "pl-row pl-line"}
      role="row"
      data-kind={row.kind}
      onMouseEnter={() => onHot(row.stage_key)}
      onMouseLeave={() => onHot(null)}
      onFocus={() => onHot(row.stage_key)}
      onBlur={() => onHot(null)}
    >
      {data.columns.map((column, index) => {
        const key = data.column_keys[index] || "x";
        return (
          <span key={column} role="cell" className={`pl-c pl-${key}`} data-l={key === "company" || key === "step" ? undefined : column}>
            {cell(data.column_keys[index], column)}
          </span>
        );
      })}
      <span role="cell" className="pl-c pl-go">
        <Link ref={link} className="pl-open" to={companyHref(row.id, data.review)} state={{ from: row.id }} aria-label={row.open_name ?? name} data-row-open="" onClick={() => remember(pathname, row.id)}>
          <span className="unseen">{data.labels.open}</span>
          <Icon name="chev-right" />
        </Link>
      </span>
    </div>
  );
}
