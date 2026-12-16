// Marketing, for management and the marketing leader (/marketing), in look B, "Command deck" (November 30, 2026).
// B drew no Marketing; this is B's language carried onto it: the page's name with the review date, the sentence that
// the figures are associations always under it (rule 4), the measures as tiles with a big thin figure, their Known or
// Inferred tag (rule 2) and the line of what the number is not (two lines, the whole of it a press away: N11); the
// 30-day and 330-day counts; each program as a line with its verdict as a mark and a word, its budget and its two
// counts as figures, its name opening the companies it touched in a box over the page; the evidence folded.
// Every count, order and word is Python's (GET /api/marketing, dashboard/views/marketing.py); this page only draws.
import "./marketing.css";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useLayoutEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router";

import { get } from "../../api";
import type { MarketingPage as Answer, MarketingTile, ProgramRow, TouchedBox } from "../../types/marketing";
import { Box, Empty, Fold, Icon, Kick, Pane, Said, ScrollRegion, Seg, Statement, Tag, Tile, useWords, Waiting } from "../../ui";
import { ReviewDate } from "../overview/ReviewDate";
import { Verdict } from "./Verdict";

export function MarketingPage() {
  const { words } = useWords();
  const [search, setSearch] = useSearchParams();
  const review = search.get("review") ?? "";
  const page = useQuery({
    queryKey: ["marketing", review],
    queryFn: () => get<Answer>(`/api/marketing${review ? `?review=${encodeURIComponent(review)}` : ""}`),
    // another review date: the page stays as it is until the new one comes
    placeholderData: keepPreviousData,
  });
  const [program, setProgram] = useState<string | null>(null);
  if (page.isPending) return <Waiting say={words?.counting} shape="table" />;
  if (page.isError) {
    return (
      <Said tone="problem">
        <p>{page.error.message}</p>
      </Said>
    );
  }
  const data = page.data;
  const choose = (value: string) => {
    const next = new URLSearchParams(search);
    next.set("review", value);
    setSearch(next);
  };
  const { measures, programs } = data;
  const opens = new Set(programs?.choices.map((item) => item.id) ?? []);
  const cell = (row: ProgramRow, column: number) => {
    switch (column) {
      case 0:
        return opens.has(row.id) ? (
          <button type="button" className="cell-press m-open" aria-haspopup="dialog" onClick={() => setProgram(row.id)}>
            {row.name}
          </button>
        ) : (
          <span className="m-name">{row.name}</span>
        );
      case 1:
        return <span className="m-fig">{row.budget}</span>;
      case 2:
        return <Verdict kind={row.verdict_kind} word={row.verdict} />;
      case 3:
        return <span className={row.d30 ? "m-fig" : "m-fig zero"}>{row.d30 ?? "–"}</span>;
      case 4:
        return <span className={row.d330 ? "m-fig" : "m-fig zero"}>{row.d330 ?? "–"}</span>;
      case 5:
        return row.cost;
      default:
        return row.signed;
    }
  };
  return (
    <section className="mk" aria-busy={page.isPlaceholderData || undefined}>
      <header className="mk-head">
        <div className="mk-title">
          <h1>{data.title}</h1>
          {/* whose companies these are: the whole practice, never one leader's 30 */}
          {data.scope && (
            <p className="mk-association mk-scope">
              <Icon name="people" />
              {data.scope}
            </p>
          )}
          {/* the sentence that the figures are associations: always on the page, under its name (rule 4) */}
          {data.association && (
            <p className="mk-association">
              <Icon name="info" />
              {data.association}
            </p>
          )}
        </div>
        <ReviewDate label={data.date_label} value={data.review} dates={data.dates} onChoose={choose} />
        {data.moved && (
          <p className="mk-moved">
            <Icon name="calendar" />
            {data.moved}
          </p>
        )}
      </header>

      {data.no_measures && <Empty say={data.no_measures} />}
      {measures && (
        <>
          <Tiles tiles={measures.tiles} />
          {measures.note && <p className="mk-note sentence">{measures.note}</p>}

          <Pane as="section" labelledBy="mk-windows" className="mk-part">
            <h2 className="mk-h" id="mk-windows">
              <Icon name="calendar" />
              {measures.windows_title}
            </h2>
            {measures.windows.map((window) => (
              <section className="mk-window" key={window.days} aria-labelledby={`mk-window-${window.days}`}>
                <Kick as="h3" id={`mk-window-${window.days}`} icon={<Icon name="clock" />}>
                  {window.title}
                </Kick>
                {window.tiles.length ? <Tiles tiles={window.tiles} /> : <p className="mk-note">{window.empty}</p>}
              </section>
            ))}
            {measures.windows_note && <p className="mk-note sentence">{measures.windows_note}</p>}
          </Pane>
        </>
      )}

      {data.no_programs && <Empty say={data.no_programs} />}
      {programs && (
        <>
          <Pane as="section" labelledBy="mk-programs" className="mk-part">
            <div className="mk-part-head">
              <h2 className="mk-h" id="mk-programs">
                <Icon name="pie" />
                {programs.title}
              </h2>
              {programs.touched_press && (
                <p className="mk-press">
                  <Icon name="people" />
                  {programs.touched_press}
                </p>
              )}
            </div>
            <ScrollRegion name={programs.title} role="group">
              <Statement
                className="m-programs"
                tips
                head={programs.head.map((item, index) => ({ name: item.name, help: item.help || undefined, num: index === 1 || index > 2 }))}
                rows={programs.rows}
                rowKey={(row) => row.id}
                cell={cell}
              />
            </ScrollRegion>
            {programs.credit && <p className="mk-note sentence">{programs.credit}</p>}
          </Pane>

          {programs.evidence.length > 0 && (
            <Fold bar className="mk-evidence" summary={programs.evidence_title} icon={<Icon name="chart" />}>
              <ul className="mk-evidence-list">
                {programs.evidence.map((item) => (
                  <li key={item.id}>
                    <Tile head={item.name} aside={<Verdict kind={item.verdict_kind} word={item.verdict} />}>
                      <div className="mk-evidence-body">
                        <p className="mk-evidence-meta">
                          <span className="m-fig">{item.budget}</span>
                          <span>{item.level}</span>
                        </p>
                        <p className="mk-evidence-text">{item.text}</p>
                      </div>
                    </Tile>
                  </li>
                ))}
              </ul>
            </Fold>
          )}
        </>
      )}
      {program && <Touched id={program} review={data.review} closeLabel={words?.close ?? ""} onClose={() => setProgram(null)} />}
    </section>
  );
}

/** Measures as tiles: the label with its Known / Inferred / Unknown tag (dashed when it is not Known), the number it
    leads with as a big thin figure, the rules' sentence, and the line that says what the number is not. */
function Tiles({ tiles }: { tiles: MarketingTile[] }) {
  return (
    <ul className="m-tiles">
      {tiles.map((item) => (
        <li key={item.key} className={item.big ? "m-tile" : "m-tile m-words"}>
          <p className="m-label">
            <span>{item.label}</span>
            <Tag inferred={item.kind_key !== "known"}>{item.kind}</Tag>
          </p>
          {item.big && <p className="m-big">{item.big}</p>}
          <p className="m-value">{item.value}</p>
          {item.detail && <Detail text={item.detail} />}
        </li>
      ))}
    </ul>
  );
}

/** The line under a tile's sentence. Two lines are shown; when that cuts it, the line is a button that opens it in
    full and closes it again (a click, Enter or Space), so the rest is not only in a tooltip under the pointer (N11).
    Its words are Python's whole sentence either way, so a screen reader always reads all of it. */
function Detail({ text }: { text: string }) {
  const [open, setOpen] = useState(false);
  const [cut, setCut] = useState(false);
  const line = useRef<HTMLParagraphElement>(null);
  useLayoutEffect(() => {
    const measure = () => {
      const drawn = line.current;
      if (drawn && !open) setCut(drawn.scrollHeight > drawn.clientHeight + 1);
    };
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, [open, text]);
  const press = cut || open;
  return (
    <p
      className="m-detail"
      ref={line}
      role={press ? "button" : undefined}
      tabIndex={press ? 0 : undefined}
      aria-expanded={press ? open : undefined}
      onClick={press ? () => setOpen(!open) : undefined}
      onKeyDown={
        press
          ? (event) => {
              if (event.key !== "Enter" && event.key !== " ") return;
              event.preventDefault();
              setOpen(!open);
            }
          : undefined
      }
    >
      {text}
    </p>
  );
}

/** The companies one program touched, in a box over the page: the last 330 days first, and the other periods a
    press away (B's switch). All three periods come in one reply, so a press only shows another list. */
function Touched({ id, review, closeLabel, onClose }: { id: string; review: string; closeLabel: string; onClose: () => void }) {
  const box = useQuery({
    queryKey: ["marketing-program", id, review],
    queryFn: () => get<TouchedBox>(`/api/marketing/programs/${encodeURIComponent(id)}?review=${encodeURIComponent(review)}`),
  });
  const [picked, setPicked] = useState<string | null>(null);
  const data = box.data;
  const shown = data?.periods.find((item) => item.key === (picked ?? data.period));
  return (
    <Box title={data?.title ?? "…"} open onClose={onClose} closeLabel={closeLabel} className="mk-box">
      {box.isError && (
        <Said tone="problem">
          <p>{box.error.message}</p>
        </Said>
      )}
      {data && shown && (
        <div className="mk-touched">
          <Seg label={data.periods_label} options={data.periods.map((item) => ({ key: item.key, label: item.label }))} chosen={shown.key} onChoose={setPicked} />
          {shown.empty ? (
            <p className="mk-note">{shown.empty}</p>
          ) : (
            <ScrollRegion name={data.title} role="group">
              <Statement className="m-touched" head={data.head.map((name, index) => ({ name, num: index === 4 }))} rows={shown.rows} rowKey={(row, index) => `${index}-${row.name}`} cell={(row, column) => [row.name, row.stage, row.first, row.last, row.touches][column]} />
            </ScrollRegion>
          )}
          <p className="mk-note">{shown.said}</p>
        </div>
      )}
    </Box>
  );
}
