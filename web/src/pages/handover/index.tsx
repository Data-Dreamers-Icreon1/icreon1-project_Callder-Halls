// The handover page in look B, /handover/:leader?review= (GET /api/handover/{leader}, dashboard/views/handover_page.py):
// the owner's answer to "what if Daniel leaves or is off sick". Top to bottom, as Python sends it: the deck (the
// leader's name large, the two figures, each need's companies by name, each name a link down to its card, the
// download and Print), "How <leader> works" (dashboard/way.py: the book as figures, the way as short lines with its
// "Too few to say", each open company against it, the finished sales, what the records do not say), then each open
// company as a card in its need's lane (stage strip, next step, the person, the heartbeat line and the days quiet, a
// colleague's note; its questions, people and messages folded). Who may open it is Python's answer (way.may_see):
// anyone else gets Python's one sentence and the way back. Nothing is counted, grouped, ordered or worded here.
import "./handover.css";

import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router";

import { getIfThere } from "../../api";
import type { HandoverCompany, HandoverGroup, HandoverPage as Handover, WayPage } from "../../types/handover";
import { Button, LinkButton } from "../../ui/Button";
import { InfoTip, Who } from "../../ui/Chips";
import { DateStep, Deck, Kick } from "../../ui/Deck";
import { Figure, NeedBand, StageStrip } from "../../ui/Figure";
import { Fold, Said, Waiting } from "../../ui/Fold";
import { Download, Icon } from "../../ui/Icons";
import { Mark, Tag } from "../../ui/Mark";
import { Pulse } from "../../ui/Pulse";
import { useWords } from "../../ui/words";
import { useFrameBars } from "../../ui/CoverBar";
import { EndedLines, OpenLines, Section, Stated, StatedList } from "./Way";

/** Print shows the whole sheet: every fold of the page is opened for the printer and closed again after (a closed
    <details> prints its summary only). The same for Ctrl+P and for the page's own Print. */
function usePrintOpen() {
  useEffect(() => {
    let opened: HTMLDetailsElement[] = [];
    const before = () => {
      opened = [...document.querySelectorAll<HTMLDetailsElement>(".handover details:not([open])")];
      opened.forEach((fold) => (fold.open = true));
    };
    const after = () => {
      opened.forEach((fold) => (fold.open = false));
      opened = [];
    };
    window.addEventListener("beforeprint", before);
    window.addEventListener("afterprint", after);
    return () => {
      window.removeEventListener("beforeprint", before);
      window.removeEventListener("afterprint", after);
    };
  }, []);
}

export function HandoverPage() {
  const { leader = "" } = useParams();
  const [search] = useSearchParams();
  const review = search.get("review");
  const place = useLocation();
  const go = useNavigate();
  const frame = useWords();
  const address = `/api/handover/${encodeURIComponent(leader)}${review ? `?review=${encodeURIComponent(review)}` : ""}`;
  const page = useQuery({ queryKey: ["handover", leader, review], queryFn: () => getIfThere<Handover>(address) });
  const data = page.data;
  useFrameBars(data?.cover?.length ? { cover: data.cover, cover_note: data.cover_note || undefined, cover_links: data.cover_links?.length ? data.cover_links : undefined } : null);
  useEffect(() => {
    if (data) document.title = `${data.title} · ${data.leader} · ${data.firm}`;
  }, [data]);
  usePrintOpen();
  if (page.isPending) return <Waiting shape="table" say={frame.words?.reading_list} />;
  // a refusal, or no leader at this address: Python's one sentence, and the way back to the person's first page
  const back = frame.back;
  if (page.isError || !data)
    return (
      <section className="handover-refused">
        {page.isError && (
          <Said tone="problem">
            <p>{page.error.message}</p>
          </Said>
        )}
        <p>
          <Link className="handover-back" to={back.href}>
            <Icon name="back" />
            {back.label}
          </Link>
        </p>
      </section>
    );
  // A name at the top leads down to that company's part of this page (Python's address, "#handover-co-1"): the
  // router scrolls there and Back comes up again; the part's heading takes the focus, so the next Tab goes on there.
  // a name at the top leads to its company's part: a part inside a closed fold (Hold) is opened first
  const reach = (href: string) => {
    const part = document.getElementById(href.slice(1));
    const fold = part?.closest("details");
    if (fold && !fold.open) fold.open = true;
    part?.focus({ preventScroll: true });
  };
  // the review date's stepper walks Python's own list of dates, one at a time (the list is oldest first)
  const at = data.dates.findIndex((day) => day.review === data.review);
  const step = (by: number) => {
    const day = data.dates[at + by];
    if (!day) return;
    const next = new URLSearchParams(search);
    next.set("review", day.review);
    go({ search: `?${next.toString()}` });
  };
  const dates = data.date_labels;
  const figures = data.figures ?? [];
  return (
    <article className="handover">
      <div className="handover-top">
        <Link className="handover-back" to={data.back.href}>
          <Icon name="back" />
          {data.back.label}
        </Link>
        {dates && data.review_short && data.dates.length > 1 && at >= 0 && (
          <div className="handover-date">
            <DateStep label={dates.date} date={data.review_short} before={{ name: dates.before, onPress: () => step(-1), disabled: at <= 0 }} after={{ name: dates.after, onPress: () => step(1), disabled: at >= data.dates.length - 1 }} />
          </div>
        )}
      </div>
      <section className="handover-sheet" aria-labelledby="handover-name">
        <div className="handover-deck">
          <Deck
            label={data.title}
            top={
              <Kick icon={<Icon name="sheet" />}>
                {data.title}
              </Kick>
            }
            end={
              <>
                <LinkButton kind="primary" href={data.download.href} label={data.download.label} icon={<Download />} download />
                <Button kind="secondary" label={data.print} icon={<Icon name="print" />} onPress={() => window.print()} once={false} local />
              </>
            }
            hero={
              <div className="handover-who">
                <h1 id="handover-name" className="title-xl">
                  {data.leader}
                </h1>
                <p className="handover-meta">
                  <span>{data.firm}</span>
                  <span>
                    {data.leader_label} <b>{data.leader}</b>
                  </span>
                  <span>
                    {data.as_of_label} <b>{data.as_of}</b>
                  </span>
                  {/* less text (December 12, 2026): who the sheet is for stands behind an ⓘ; print keeps the sentence */}
                  {data.note && <InfoTip label={data.title}>{data.note}</InfoTip>}
                </p>
                <p className="handover-note print-only">{data.note}</p>
                {data.for && (
                  <p className="handover-for">
                    <Tag inferred icon={<Icon name="people" />}>
                      {data.for}
                    </Tag>
                  </p>
                )}
              </div>
            }
            figures={
              figures.length ? (
                <>
                  {figures.map((figure) => (
                    <Figure key={figure.key} n={figure.n} short={figure.short} size={figure.key === "open" ? "l" : "m"} info={figure.info} infoLabel={figure.short} />
                  ))}
                </>
              ) : undefined
            }
          >
            {data.summary.length > 0 && (
              <ul className="handover-summary">
                {data.summary.map((line) => (
                  <li key={line.kind} data-kind={line.kind}>
                    <p className="handover-summary-need">
                      <Mark kind={line.kind} />
                      {line.n !== undefined && <b>{line.n}</b>}
                      <span>{line.word}</span>
                      <span className="unseen">{line.count}</span>
                    </p>
                    <ul className="handover-names">
                      {line.companies.map((company) => (
                        <li key={company.href}>
                          <Link to={{ search: place.search, hash: company.href }} onClick={() => reach(company.href)}>
                            {company.name}
                          </Link>
                        </li>
                      ))}
                    </ul>
                  </li>
                ))}
              </ul>
            )}
          </Deck>
        </div>
        {data.way && <Way way={data.way} links={data.links} />}
        {data.groups.map((group) => (
          <Group key={group.kind} group={group} data={data} />
        ))}
        <div className="handover-foot">
          <p>{data.on_record}</p>
          <p>{data.foot}</p>
        </div>
      </section>
    </article>
  );
}

/** "How Daniel works", on one panel: its title large and what it is not under it (where it is read from behind its
    ⓘ); the way: the book as figures, then each part as a tile of short lines (Daniel beside the practice, "Too few
    to say" drawn apart by Python's key), each with its check against chance; each open company against it and each
    finished sale, one line each that opens to its statements and the way to its page; what the records do not say;
    how it was made (folded). Every statement keeps its label (On the record, Inferred, Not known). */
function Way({ way, links }: { way: WayPage; links: Handover["links"] }) {
  const open = (id: string) =>
    links[id] && (
      <Link className="handover-open" to={links[id].href}>
        {links[id].name}
        <Icon name="chev-right" />
      </Link>
    );
  return (
    <section className="pane handover-way" aria-labelledby="handover-way-title">
      {/* folded (December 5, 2026: "too much text"): the page opens on the leader's open companies, and how the leader
          works, some 1,500 words of figures, opens on a press of its heading; printing opens it (usePrintOpen) */}
      <details className="fold fold-bar handover-way-fold">
        <summary>
          <h2 id="handover-way-title">{way.title}</h2>
          <Icon name="chev-down" className="fold-mark" />
        </summary>
        <div className="fold-body">
      <div className="handover-way-sub">
        <p className="handover-not">{way.not}</p>
        <InfoTip label={way.labels[way.basis.kind] ?? way.basis.kind} text={way.labels[way.basis.kind] ?? way.basis.kind} align="end">
          <Stated line={way.basis} labels={way.labels} />
        </InfoTip>
      </div>

      {/* each part's heading, and beside it the ⓘ that holds its lede (a button is never inside the heading) */}
      <div className="handover-part">
        <h3>{way.way.title}</h3>
        {way.way.chance_note && <InfoTip label={way.way.title}>{way.way.chance_note}</InfoTip>}
      </div>
      <div className="handover-sections">
        {way.way.sections.map((section) => (
          <Section key={section.key} section={section} labels={way.labels} />
        ))}
      </div>

      <div className="handover-part">
        <h3>{way.open.title}</h3>
        <InfoTip label={way.open.title}>{[way.open.lede, way.open.companies.length > 0 ? way.open.note : ""].filter(Boolean).join(" ")}</InfoTip>
      </div>
      {way.open.empty && <p className="way-empty">{way.open.empty}</p>}
      {way.open.count && <p className="handover-count">{way.open.count}</p>}
      <div className="handover-rows">
        {way.open.companies.map((item) => (
          <Fold
            key={`${item.id}-${item.opportunity}`}
            className="handover-more"
            summary={
              <>
                <b>{item.name}</b>
                <span className="quiet">{item.lines[0]?.text}</span>
              </>
            }
          >
            <OpenLines item={item} labels={way.labels} />
            {open(item.id)}
          </Fold>
        ))}
      </div>

      <div className="handover-part">
        <h3>{way.ended.title}</h3>
        <InfoTip label={way.ended.title}>{[way.ended.lede, way.ended.sales.length > 0 ? way.ended.low : ""].filter(Boolean).join(" ")}</InfoTip>
      </div>
      {way.ended.empty && <p className="way-empty">{way.ended.empty}</p>}
      {way.ended.tally.length > 0 && (
        <div className="handover-tally">
          <Kick as="h4">{way.ended.tally_title}</Kick>
          <StatedList lines={way.ended.tally} labels={way.labels} />
        </div>
      )}
      <div className="handover-rows">
        {way.ended.sales.map((sale) => (
          <Fold
            key={`${sale.id}-${sale.opportunity}`}
            className="handover-more"
            summary={
              <>
                <b>{sale.name}</b>
                <span className="quiet">{sale.ended.text}</span>
              </>
            }
          >
            <EndedLines sale={sale} labels={way.labels} />
            {open(sale.id)}
          </Fold>
        ))}
      </div>

      <div className="handover-part">
        <h3>{way.unknown.title}</h3>
      </div>
      <div className="handover-unknown">
        <StatedList lines={way.unknown.lines} labels={way.labels} />
      </div>

      <Fold className="handover-how" summary={way.how.title} icon={<Icon name="info" />}>
        {way.how.lines.map((line) => (
          <p key={line} className="way-note">
            {line}
          </p>
        ))}
      </Fold>
        </div>
      </details>
    </section>
  );
}

/** One of Today's needs as a lane, with the leader's open companies under it as cards, as the sheet holds them. */
function Group({ group, data }: { group: HandoverGroup; data: Handover }) {
  const line = data.summary.find((item) => item.kind === group.kind);
  return (
    <div className="handover-group">
      {/* less text (December 12, 2026): the companies that need nothing this week are folded behind their count, as on
          Today; a name at the top opens the fold (reach), and print opens every fold (usePrintOpen) */}
      <NeedBand
        kind={group.kind}
        id={`handover-${group.kind}`}
        word={line?.word ?? group.heading}
        count={group.kind === "rest" ? null : (line?.n ?? group.count)}
        info={group.line}
        infoLabel={line?.word ?? group.heading}
        fold={group.kind === "rest" ? (line?.count ?? group.count) : undefined}
      >
        {group.companies.map((company) => (
          <Company key={company.id} company={company} data={data} />
        ))}
      </NeedBand>
    </div>
  );
}

function Company({ company, data }: { company: HandoverCompany; data: Handover }) {
  const { labels } = data;
  const link = data.links[company.id];
  // the id of this part, which the company's name at the top of the page leads to (Python's)
  const mark = data.anchors[company.id];
  const marks = data.marks?.[company.id];
  const pulse = data.pulse_labels;
  return (
    <section className="handover-co" aria-labelledby={mark}>
      <div className="handover-co-top">
        <h3 id={mark} tabIndex={-1}>
          {company.name}
        </h3>
        {link && (
          <Link className="btn btn-s handover-co-open" to={link.href} aria-label={link.name}>
            {labels.open}
            <Icon name="chev-right" />
          </Link>
        )}
      </div>
      {marks && marks.stage_strip.length > 0 && (
        <div className="handover-co-stage">
          <StageStrip stages={marks.stage_strip} label={marks.stage} />
        </div>
      )}
      {company.newer && <p className="handover-newer">{company.newer}</p>}
      <div className="handover-co-body">
        <div className="handover-co-step">
          <Kick>{labels.step}</Kick>
          <p className="handover-step">{company.step}</p>
          <p className="handover-co-who">
            <span className="unseen">{labels.who}</span>
            {company.who ? <Who who={company.who} role={marks?.role} initials={marks?.initials} channel={company.channel} size="m" /> : <span>{company.channel}</span>}
          </p>
          {/* less text (December 12, 2026): the reason in a few words, as the company's own page says it; the whole
              sentence stands behind its ⓘ, and print keeps it */}
          {marks?.reason_short ? (
            <>
              <p className="handover-why handover-why-short">
                {marks.reason_short} <InfoTip label={labels.why}>{company.why || labels.no_why}</InfoTip>
              </p>
              <p className="handover-why print-only">
                <b>{labels.why}</b> {company.why || labels.no_why}
              </p>
            </>
          ) : (
            <p className="handover-why">
              <b>{labels.why}</b> {company.why || labels.no_why}
            </p>
          )}
        </div>
        {marks && pulse && marks.pulse && (
          <div className="handover-co-rail">
            <Pulse size="l" points={marks.pulse} quiet={marks.quiet} days={pulse.days} axis={[pulse.from, pulse.to]} label={marks.pulse_name} />
            <Figure n={marks.quiet} short={marks.quiet_label} size="m" info={pulse.quiet_info} infoLabel={pulse.quiet} />
          </div>
        )}
      </div>
      {company.note && (
        <div className="handover-co-note">
          <Kick icon={<Icon name="quote" />}>{labels.note}</Kick>
          <p className="handover-note-head">{company.note.head}</p>
          <q className="handover-said">{company.note.body}</q>
        </div>
      )}
      <Fold className="handover-co-more" summary={labels.more ?? labels.questions} icon={<Icon name="list" />}>
        <ul className="handover-labels">
          {company.labels.map((label, index) => (
            <li key={`${index}-${label}`}>{label}</li>
          ))}
        </ul>
        <div className="handover-cols">
          <div>
            <Kick as="h4">{labels.questions}</Kick>
            <ul className="handover-list handover-ask">
              {company.questions.map((question) => (
                <li key={question}>{question}</li>
              ))}
              {company.more_questions_words && <li className="quiet">{company.more_questions_words}</li>}
              {company.questions.length === 0 && <li className="quiet">{labels.no_questions}</li>}
            </ul>
            <Kick as="h4">{labels.people}</Kick>
            <ul className="handover-list">
              {company.people.map((person) => (
                <li key={`${person.name}-${person.role}`}>
                  <b>{person.name}</b> <span className="handover-role">{person.role}</span> {person.tags && <Tag>{person.tags}</Tag>}
                </li>
              ))}
              {company.more_people_words && <li className="quiet">{company.more_people_words}</li>}
              {company.people.length === 0 && <li className="quiet">{labels.no_people}</li>}
            </ul>
          </div>
          <div>
            <Kick as="h4">{labels.messages}</Kick>
            <ul className="handover-list">
              {company.messages.map((message, index) => (
                <li key={index}>
                  <span className="handover-when">
                    {message.when} <Tag>{message.tone}</Tag> {message.probable && <Tag inferred>{message.probable}</Tag>}
                  </span>
                  <q className="handover-said">{message.body}</q>
                </li>
              ))}
              {company.messages.length === 0 && <li className="quiet">{company.no_message}</li>}
            </ul>
            {company.tone_shown && <p className="handover-caveat">{labels.tone_caveat}</p>}
            {!company.note && (
              <>
                <Kick as="h4">{labels.note}</Kick>
                <ul className="handover-list">
                  <li className="quiet">{company.no_note}</li>
                </ul>
              </>
            )}
          </div>
        </div>
      </Fold>
    </section>
  );
}
