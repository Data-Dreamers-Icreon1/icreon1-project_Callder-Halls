// For the partners in look B, "Command deck" (November 30, 2026). One screen for a partner meeting; B's designer drew
// none, so it takes B's language: the deck at the top (the review date, the period, the headline as big figures over
// a cube for each company), then where the companies stand (each stage's name opens its companies in a box over the
// page; the demo presses "Proposal · 3"), what changed as move tags, the marketing programs in a table that may
// scroll sideways, the spend folded, and what is not known. Every count is one another page shows (RULES.md rule 27);
// every word, count and key is Python's (GET /api/partners, dashboard/views/partners_page.py).
import "./partners.css";

import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { get } from "../../api";
import type { PartnerLine, PartnerLines, PartnerMove, PartnersPage as Answer, ProgramBox, StageBox } from "../../types/partners";
import { Box, btnClass, Cover, DateStep, Deck, Empty, Figure, Fold, Icon, InfoTip, Kick, MoveChip, Said, ScrollRegion, Seg, Statement, Tag, useWords, Waiting } from "../../ui";
import { StageBar, ThirtySquares } from "../../ui/pictures";
import { StageChip } from "../pipeline/StageChip";

/** The address of a company's page on the review date shown. */
function companyHref(id: string, review: string) {
  return `/account/${encodeURIComponent(id)}?review=${encodeURIComponent(review)}`;
}

export function PartnersPage() {
  const { words } = useWords();
  const [search, setSearch] = useSearchParams();
  const review = search.get("review") ?? "";
  const period = search.get("period") ?? "";
  const query = new URLSearchParams({ ...(review ? { review } : {}), ...(period ? { period } : {}) }).toString();
  const page = useQuery({ queryKey: ["partners", review, period], queryFn: () => get<Answer>(`/api/partners${query ? `?${query}` : ""}`) });
  const [stageBox, setStageBox] = useState<string | null>(null);
  const [programBox, setProgramBox] = useState<string | null>(null);
  if (page.isPending) return <Waiting say={words?.counting} shape="table" />;
  if (page.isError)
    return (
      <Said tone="problem">
        <p>{page.error.message}</p>
      </Said>
    );
  const data = page.data;
  const choose = (key: string, value: string) => {
    const next = new URLSearchParams(search);
    next.set(key, value);
    setSearch(next);
  };
  const at = data.dates.findIndex((item) => item.review === data.review);
  const dateStep = (
    <DateStep
      label={data.date_label}
      date={data.review_short ?? data.dates[at]?.short ?? ""}
      before={{ name: data.labels.before, onPress: () => data.dates[at - 1] && choose("review", data.dates[at - 1].review), disabled: at <= 0 }}
      after={{ name: data.labels.after, onPress: () => data.dates[at + 1] && choose("review", data.dates[at + 1].review), disabled: at < 0 || at >= data.dates.length - 1 }}
      at={at}
      of={data.dates.length}
    />
  );
  const periods = <Seg label={data.period_label} options={data.periods.map((item) => ({ key: item.key, label: item.label }))} chosen={data.period} onChoose={(key) => choose("period", key)} />;
  if (data.empty) {
    return (
      <article className="partners pt">
        <Cover lines={data.cover} note={data.cover_note} links={data.cover_links} />
        <div className="pt-controls">
          <h1 className="pt-title">{data.title}</h1>
          {dateStep}
          {periods}
        </div>
        <Empty say={data.empty} />
      </article>
    );
  }
  const shownStage = data.stage_boxes.find((item) => item.stage === stageBox);
  const boxes = new Map(data.stage_boxes.map((item) => [item.stage, item]));
  const [signed, yes] = data.head.figures;
  return (
    <article className="partners pt">
      <Cover lines={data.cover} note={data.cover_note} links={data.cover_links} />
      {data.newer && (
        <Said tone="note">
          <p>{data.newer}</p>
        </Said>
      )}
      <div className="pt-deck">
        <Deck
          label={data.head.label}
          top={
            <>
              <h1 className="pt-title">{data.title}</h1>
              {dateStep}
              {periods}
            </>
          }
          end={
            <a className={btnClass("primary")} href={`/api/partners/sheet?${new URLSearchParams({ review: data.review, period: data.period }).toString()}`} download title={data.download_help}>
              <Icon name="down" />
              {data.download}
            </a>
          }
          hero={signed && <Figure n={signed.n} of={signed.of} short={signed.short} size="xl" />}
          figures={yes && <Figure n={yes.n} short={yes.short} />}
        >
          <div className="pt-answer">
            <p className="kick pt-as-of">{data.head.label}</p>
            <ThirtySquares squares={data.head.squares} />
            <p className="pt-headline">{data.head.headline}</p>
            <p className="pt-more">{data.head.more}</p>
            <p className="pt-aside">{data.head.aside}</p>
          </div>
        </Deck>
      </div>
      {data.moved && (
        <p className="pt-moved">
          <Icon name="info" />
          {data.moved}
        </p>
      )}

      <div className="pt-grid">
        <section className="pane pt-pane" aria-labelledby="pt-stages">
          <header className="pt-head">
            <Kick as="h2" id="pt-stages" icon={<Icon name="nav-pipeline" />}>
              {data.stages_title}
            </Kick>
            <InfoTip label={data.stages_title} align="end">
              {data.stage_press}
              <br />
              <b>{data.stages_head[2]}</b> {data.change_help}
              {/* from which date the change is counted: behind the ⓘ with the rest (December 5, 2026: "too much text") */}
              <br />
              {data.period_note}
            </InfoTip>
          </header>
          <Statement
            className="pt-stages"
            head={[{ name: data.stages_head[0] }, { name: data.stages_head[1], num: true }, { name: data.stages_head[2], num: true }]}
            rows={data.stages}
            rowKey={(row) => row.stage}
            cell={(row, column) => {
              if (column === 0) return <StageName row={row} box={boxes.get(row.stage)} onOpen={setStageBox} />;
              if (column === 1)
                return (
                  <span className="pt-count">
                    <StageBar share={row.share} />
                    <b>{row.n}</b>
                  </span>
                );
              return (
                <span className="pt-change" data-change={row.change_kind}>
                  <span aria-hidden="true">{row.change_kind === "up" ? "▲" : row.change_kind === "down" ? "▼" : ""}</span>
                  {row.change}
                </span>
              );
            }}
          />
        </section>

        <section className="pane pt-pane" aria-labelledby="pt-changed">
          <header className="pt-head">
            <Kick as="h2" id="pt-signed" icon={<Icon name="signed" />}>
              {data.signed.title}
            </Kick>
          </header>
          {data.signed.empty && <p className="pt-none">{data.signed.empty}</p>}
          <Lines lines={data.signed} review={data.review} />
          <header className="pt-head pt-head-next">
            <Kick as="h2" id="pt-changed" icon={<Icon name="changed" />}>
              {data.changed_title}
            </Kick>
          </header>
          {data.changed.map((group) => (
            <div key={group.title} className="pt-group">
              <h3 className="pt-group-title">{group.title}</h3>
              {group.empty && <p className="pt-none">{group.empty}</p>}
              <Lines lines={group} review={data.review} />
            </div>
          ))}
        </section>
      </div>

      {data.programs && (
        <section className="pane pt-pane pt-programs" aria-labelledby="pt-programs">
          <header className="pt-head">
            <Kick as="h2" id="pt-programs" icon={<Icon name="chart" />}>
              {data.programs.title}
            </Kick>
            <InfoTip label={data.programs.title} align="end">
              {data.programs.press}
            </InfoTip>
          </header>
          <ScrollRegion name={data.programs.title}>
            <Statement
              head={data.programs.head.map((name, index) => ({ name, num: index > 0 && index < 4 }))}
              rows={data.programs.rows}
              rowKey={(row) => row.id}
              cell={(row, column) => {
                if (column === 0)
                  return (
                    <button type="button" className="cell-press" onClick={() => setProgramBox(row.id)}>
                      {row.name}
                    </button>
                  );
                if (column === 1) return row.budget;
                if (column === 2) return row.touched ?? "–";
                if (column === 3) return row.moved ?? "–";
                return <Verdict kind={row.verdict_kind}>{row.verdict}</Verdict>;
              }}
            />
          </ScrollRegion>
          <p className="pt-note">{data.programs.note}</p>
        </section>
      )}

      {data.spend && (
        <Fold bar className="pt-spend" summary={data.spend.title} icon={<Icon name="money" />} count={<Tag inferred>{data.spend.tag}</Tag>}>
          <p className="pt-spend-line">{data.spend.line}</p>
          <ScrollRegion name={data.spend.title}>
            <Statement
              head={data.spend.head.map((name, index) => ({ name, num: index > 1 }))}
              rows={data.spend.rows}
              rowKey={(row) => row.id}
              cell={(row, column) => {
                if (column === 0)
                  return (
                    <Link className="pt-company" to={companyHref(row.id, data.review)}>
                      {row.name}
                    </Link>
                  );
                if (column === 1) return <StageChip stageKey={row.stage_key} short={row.label} />;
                if (column === 2) return row.programs;
                return row.share;
              }}
            />
          </ScrollRegion>
          {data.spend.notes.map((note) => (
            <p key={note} className="pt-note">
              {note}
            </p>
          ))}
        </Fold>
      )}

      <section className="pane pt-pane pt-unknown" aria-labelledby="pt-unknown">
        <header className="pt-head">
          <Kick as="h2" id="pt-unknown" icon={<Icon name="find" />}>
            {data.unknown_title}
          </Kick>
        </header>
        <ul className="pt-unknown-list">
          {data.unknown.map((line) => (
            <li key={line}>
              <span className="pt-q" aria-hidden="true">
                ?
              </span>
              {line}
            </li>
          ))}
        </ul>
      </section>

      <footer className="pt-foot">
        <p>{data.foot}</p>
      </footer>

      {shownStage && (
        <Box title={shownStage.title} open onClose={() => setStageBox(null)} closeLabel={words?.close ?? ""}>
          <BoxLines items={shownStage.items} review={data.review} none={data.none_of_yours} />
        </Box>
      )}
      {programBox && <Program id={programBox} review={data.review} none={data.none_of_yours} onClose={() => setProgramBox(null)} />}
    </article>
  );
}

/** A stage's name in the table: its chevron, a button that opens its companies when it holds some (its name is
    Python's "Proposal · 3"), the stage's long words beside it when they differ. */
function StageName({ row, box, onOpen }: { row: Answer["stages"][number]; box?: StageBox; onOpen: (stage: string) => void }) {
  const short = box?.short ?? row.label;
  const chip = <StageChip stageKey={row.stage_key} short={short} />;
  return (
    <span className="pt-stage">
      {box ? (
        <button type="button" className="pt-press" aria-label={box.button} onClick={() => onOpen(box.stage)}>
          {chip}
          <Icon name="chev-right" />
        </button>
      ) : (
        chip
      )}
      {row.label !== short && <span className="pt-stage-long">{row.label}</span>}
    </span>
  );
}

/** A change's tag: the two stages of the sentence, or the one it came onto the list at. */
function Move({ move }: { move?: PartnerMove }) {
  if (!move) return null;
  if (move.from) return <MoveChip move={{ from: move.from, to: move.to }} />;
  return <StageChip stageKey={move.to_key} short={move.to} />;
}

function Lines({ lines, review }: { lines: PartnerLines; review: string }) {
  if (!lines.shown.length) return null;
  return (
    <>
      <ul className="pt-lines">
        {lines.shown.map((item) => (
          <Line key={item.id} item={item} review={review} />
        ))}
      </ul>
      {lines.more.length > 0 && (
        <Fold quiet summary={lines.more_label}>
          <ul className="pt-lines">
            {lines.more.map((item) => (
              <Line key={item.id} item={item} review={review} />
            ))}
          </ul>
        </Fold>
      )}
    </>
  );
}

/** One company's line: what moved as a tag, then its name (a link to the company: the whole line opens it) and the
    rest of Python's sentence after it, so the sentence reads whole. */
function Line({ item, review }: { item: PartnerLine; review: string }) {
  return (
    <li className="pt-line">
      <span className="pt-line-tag">
        <Move move={item.move} />
      </span>
      <p className="pt-line-say">
        <Link className="pt-company" to={companyHref(item.id, review)}>
          {item.name}
        </Link>{" "}
        {item.text}
      </p>
      <Icon name="chev-right" className="pt-line-go" />
    </li>
  );
}

function BoxLines({ items, review, none }: { items: PartnerLine[]; review: string; none: string }) {
  if (!items.length) return <p className="pt-none">{none}</p>;
  return (
    <ul className="pt-box-lines">
      {items.map((item) => (
        <li key={item.id}>
          <p>
            <Link className="pt-company" to={companyHref(item.id, review)}>
              {item.name}
            </Link>{" "}
            {item.text}
          </p>
          <Icon name="chev-right" className="pt-line-go" />
        </li>
      ))}
    </ul>
  );
}

/** A verdict with its drawing, by Python's key; the word is always beside it. */
function Verdict({ kind, children }: { kind: string; children: ReactNode }) {
  const glyph: Record<string, string> = { increase: "▲", continue: "▶", reduce: "▼", stop: "■", insufficient: "?" };
  return (
    <span className="pt-verdict" data-verdict={kind || undefined}>
      <span aria-hidden="true">{glyph[kind] ?? ""}</span>
      {children}
    </span>
  );
}

function Program({ id, review, none, onClose }: { id: string; review: string; none: string; onClose: () => void }) {
  const { words } = useWords();
  const box = useQuery({ queryKey: ["program", id, review], queryFn: () => get<ProgramBox>(`/api/partners/programs/${encodeURIComponent(id)}?review=${encodeURIComponent(review)}`) });
  return (
    <Box title={box.data?.title ?? words?.counting ?? ""} open onClose={onClose} closeLabel={words?.close ?? ""}>
      {box.isError && (
        <Said tone="problem">
          <p>{box.error.message}</p>
        </Said>
      )}
      {box.data && (
        <>
          <p className="pt-note">{box.data.said}</p>
          <BoxLines items={box.data.items} review={review} none={none} />
        </>
      )}
    </Box>
  );
}
