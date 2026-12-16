// Overview, for management (/overview), in look B, "Command deck" (November 30, 2026). B drew no Overview; this is
// B's language carried onto it: the practice as big thin figures on the deck, the stage table by review date (the
// shared StageHistory, in a ScrollRegion), then and now, what each company needs now in the rules' own labels (a
// colour by Python's key and the word beside it, never one of Today's marks), each account leader's line, the
// programs' verdicts as a mark and a word, and the summary in words folded at the foot.
// Every count, order and word is Python's (GET /api/overview, dashboard/views/overview.py); this page only draws.
import "./overview.css";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";

import { get } from "../../api";
import type { LeaderRow, OverviewPage as Answer, ThenNowRow } from "../../types/overview";
import { Deck, Empty, Figure, Fold, Icon, InfoTip, Pane, Said, ScrollRegion, Statement, useWords, Waiting } from "../../ui";
import { StageHistory } from "../../ui/pictures";
import { Verdict } from "../marketing/Verdict";
import { ReviewDate } from "./ReviewDate";

export function OverviewPage() {
  const { words } = useWords();
  const [search, setSearch] = useSearchParams();
  const review = search.get("review") ?? "";
  const page = useQuery({
    queryKey: ["overview", review],
    queryFn: () => get<Answer>(`/api/overview${review ? `?review=${encodeURIComponent(review)}` : ""}`),
    // another review date: the page stays as it is (and the select keeps the focus) until the new answer comes
    placeholderData: keepPreviousData,
  });
  if (page.isPending) return <Waiting say={words?.counting} shape="table" />;
  if (page.isError) {
    return (
      <Said tone="problem">
        <p>{page.error.message}</p>
      </Said>
    );
  }
  const data = page.data;
  const choose = (key: string, value: string) => {
    const next = new URLSearchParams(search);
    next.set(key, value);
    if (key === "review") next.delete("earlier");
    setSearch(next, { replace: key !== "review" });
  };
  const head = (
    <header className="ov-head">
      <div className="ov-title">
        <h1>{data.heading}</h1>
        {data.goal && <p className="ov-goal sentence">{data.goal}</p>}
      </div>
      <ReviewDate label={data.date_label} value={data.review} dates={data.dates} onChoose={(value) => choose("review", value)} />
      {data.moved && (
        <p className="ov-moved">
          <Icon name="calendar" />
          {data.moved}
        </p>
      )}
    </header>
  );
  if (data.empty) {
    return (
      <section className="ov">
        {head}
        <Empty say={data.empty} />
      </section>
    );
  }
  const lit = data.stages.bars.findIndex((bar) => bar.review === data.review);
  return (
    <section className="ov" aria-busy={page.isPlaceholderData || undefined}>
      {head}

      <Deck label={data.heading} hero={<Figure n={data.figure.n} short={data.figure.short} size="xl" />}>
        <ul className="ov-figures">
          {data.tiles.map((tile) => (
            <li key={tile.key}>
              <Figure n={tile.figure} short={tile.short} tone={tile.kind === "act" ? "act" : undefined} info={tile.help || undefined} infoLabel={tile.label} />
            </li>
          ))}
        </ul>
      </Deck>

      <Pane as="section" labelledBy="ov-stages" className="ov-part">
        <h2 className="ov-h" id="ov-stages">
          <Icon name="chart" />
          {data.stages.title}
        </h2>
        <ScrollRegion name={data.stages.title} role="group">
          <StageHistory
            head={data.stages.table.head}
            rows={data.stages.table.rows.map((row) => ({ label: row.label, counts: row.counts, heights: row.heights }))}
            total={data.stages.table.total}
            at={lit >= 0 ? lit : undefined}
          />
        </ScrollRegion>
      </Pane>

      <div className="ov-columns">
        <div className="ov-column">
          <ThenNow then_now={data.then_now} wanted={search.get("earlier")} onChoose={(value) => choose("earlier", value)} />
          <Pane as="section" labelledBy="ov-needs" className="ov-part">
            <h2 className="ov-h" id="ov-needs">
              <Icon name="list" />
              {data.attention.title}
            </h2>
            <ul className="ov-needs">
              {data.attention.rows.map((row) => (
                <li key={row.label} data-kind={row.kind || "rest"}>
                  <span className="ov-need-word">
                    {row.label}
                    {row.line && <InfoTip label={row.label}>{row.line}</InfoTip>}
                  </span>
                  <span className="ov-need-bar" aria-hidden="true">
                    <i style={{ width: `${row.width}%` }} />
                  </span>
                  <b className={row.n ? "ov-need-n" : "ov-need-n zero"}>{row.n}</b>
                </li>
              ))}
            </ul>
          </Pane>
        </div>

        <div className="ov-column">
          <Pane as="section" labelledBy="ov-leaders" className="ov-part ov-leaders">
            <h2 className="ov-h" id="ov-leaders">
              <Icon name="people" />
              {data.leaders.title}
            </h2>
            <ScrollRegion name={data.leaders.title} role="group">
              <Statement
                className="ov-leader-lines"
                head={data.leaders.head.map((name, index) => ({ name, num: index > 0 }))}
                rows={data.leaders.rows}
                rowKey={(row) => row.owner}
                cell={(row, column) => (column ? <LeaderCount n={row.cells[column]} act={data.leaders.head_keys?.[column] === "act"} /> : <LeaderName row={row} review={data.review} pipeline={data.leaders.pipeline} />)}
              />
            </ScrollRegion>
            {data.leaders.note && <p className="ov-note sentence">{data.leaders.note}</p>}
          </Pane>

          <Pane as="section" labelledBy="ov-programs" className="ov-part">
            <h2 className="ov-h" id="ov-programs">
              <Icon name="pie" />
              {data.programs.title}
            </h2>
            <Statement
              className="ov-programs"
              head={data.programs.head.map((name, index) => ({ name, num: index === 1 }))}
              rows={data.programs.rows}
              rowKey={(row) => row.id}
              cell={(row, column) => (column === 0 ? row.name : column === 1 ? row.budget : <Verdict kind={row.verdict_kind} word={row.verdict} />)}
            />
            {/* the sentence that the figures are associations: always on the page (rule 4) */}
            {data.programs.note && <p className="ov-note ov-association sentence">{data.programs.note}</p>}
          </Pane>
        </div>
      </div>

      {data.words.lines.length > 0 && (
        <Fold bar className="ov-words" summary={data.words.title} icon={<Icon name="sheet" />}>
          {data.words.lines.map((line) => (
            <p key={line} className="sentence">
              {line}
            </p>
          ))}
        </Fold>
      )}
    </section>
  );
}

/** A leader's name: their handover page for management (Python's address, BUILD-SPEC 3.6 and 3.8); with no handover
    page (No owner named) Pipeline with that owner chosen, as before; else the name alone. */
function LeaderName({ row, review, pipeline }: { row: LeaderRow; review: string; pipeline: boolean }) {
  const name = row.cells[0];
  if (row.href) {
    return (
      <Link className="ov-leader" to={row.href}>
        {name}
      </Link>
    );
  }
  if (pipeline) {
    return (
      <Link className="ov-leader" to={`/pipeline?${new URLSearchParams({ review, owner: row.owner }).toString()}`}>
        {name}
      </Link>
    );
  }
  return <span className="ov-leader">{name}</span>;
}

/** A leader's count; the column Python keys "act" in the Act blue, a nought quiet. */
function LeaderCount({ n, act }: { n: string | number; act: boolean }) {
  if (!n) return <span className="zero">{n}</span>;
  return act ? (
    <span className="ov-act" data-kind="act">
      {n}
    </span>
  ) : (
    <>{n}</>
  );
}

/** Then and now: the stages on this date beside an earlier one. Choosing the earlier date is the one thing on the
    page that moves: the rows stay where they are and their bars travel to the new counts (still for a person who
    asked for less movement). The change's drawing follows Python's `change_kind`; its words are Python's. */
function ThenNow({ then_now, wanted, onChoose }: { then_now: Answer["then_now"]; wanted: string | null; onChoose: (value: string) => void }) {
  const table = then_now.tables.find((item) => item.earlier === wanted) ?? then_now.tables.find((item) => item.earlier === then_now.chosen);
  const count = (n: number, width: number, now?: boolean) => (
    <span className={now ? "ov-count is-now" : "ov-count"}>
      <span className="ov-count-bar" aria-hidden="true">
        <i style={{ width: `${width}%` }} />
      </span>
      <span className={n ? undefined : "zero"}>{n}</span>
    </span>
  );
  const change = (row: ThenNowRow) => (
    <span className="ov-change" data-change={row.change_kind}>
      {row.change_kind !== "same" && <Icon name={row.change_kind === "up" ? "chev-up" : "chev-down"} />}
      {row.change}
    </span>
  );
  return (
    <Pane as="section" labelledBy="ov-then-now" className="ov-part">
      <div className="ov-part-head">
        <h2 className="ov-h" id="ov-then-now">
          <Icon name="clock" />
          {then_now.title}
        </h2>
        {then_now.options.length > 0 && (
          <ReviewDate label={then_now.choose} value={table?.earlier ?? ""} dates={then_now.options.map((option) => ({ review: option.review, words: option.label }))} onChoose={onChoose} />
        )}
      </div>
      {then_now.none && <p className="ov-note">{then_now.none}</p>}
      {table && (
        <div aria-live="polite">
          <Statement
            className="ov-then-now"
            head={table.head.map((name, index) => ({ name, num: index > 0 }))}
            rows={table.rows}
            rowKey={(row) => row.stage}
            cell={(row, column) => (column === 0 ? row.label : column === 1 ? count(row.then, row.then_width) : column === 2 ? count(row.now, row.now_width, true) : change(row))}
          />
        </div>
      )}
    </Pane>
  );
}
