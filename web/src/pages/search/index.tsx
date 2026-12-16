// The page /search?q=&review= (asked by Prithvi on November 28, 2026), in look B (November 30, 2026): every record of
// the person's own companies that holds the words asked for, grouped by company, newest first. It is what "See all" in
// Find a company opens. The question stands on a deck at the top (the field, what was looked for, the count); each
// company is a pane with its need's bar and word, its records as B's record rows (the record's drawing, its day, its
// kind, the rules' sentence). Every word, count, group and order is Python's (GET /api/search,
// dashboard/views/search.py); nothing is worked out here.
import "./search.css";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { type FormEvent, useEffect, useState } from "react";
import { useSearchParams } from "react-router";

import { get } from "../../api";
import { announce, Button, Empty, Icon, InfoTip, RecordGroupList, Said, type SearchAnswer, searchApi, Waiting } from "../../ui";

export function SearchPage({ firm }: { firm: string }) {
  const [search, setSearch] = useSearchParams();
  const asked = search.get("q") ?? "";
  const review = search.get("review");
  const [typed, setTyped] = useState(asked);
  useEffect(() => setTyped(asked), [asked]);
  const page = useQuery({ queryKey: ["search", asked, review], queryFn: () => get<SearchAnswer>(searchApi(asked, review)), placeholderData: keepPreviousData });
  const title = page.data?.page_title;
  useEffect(() => {
    if (title) document.title = `${title} · ${firm}`;
  }, [title, firm]);

  // "Nothing found…" is drawn large under the form, outside the live block: said through the app's live region
  const none = page.data?.none;
  useEffect(() => {
    if (none) announce(none);
  }, [none, asked]);

  if (page.isPending) return <Waiting shape="table" />;
  if (page.isError)
    return (
      <Said tone="problem">
        <p>{page.error.message}</p>
      </Said>
    );
  const data = page.data;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const next = new URLSearchParams(search);
    next.set("q", typed.trim());
    setSearch(next);
  };
  return (
    <article className="search-page sr" aria-busy={page.isPlaceholderData}>
      <section className="sr-deck" aria-labelledby="sr-title">
        <div className="sr-top">
          <h1 id="sr-title">{data.page_title}</h1>
          {data.scope && (
            <InfoTip label={data.page_title} align="end">
              {data.scope}
            </InfoTip>
          )}
        </div>
        <form className="search-form" role="search" aria-label={data.page_title} onSubmit={submit}>
          <div className="find-field">
            <Icon name="find" />
            <input className="input" type="search" aria-label={data.field} autoComplete="off" spellCheck={false} value={typed} onChange={(event) => setTyped(event.target.value)} />
          </div>
          <Button kind="primary" label={data.button} submit />
        </form>
        <div className="search-said" aria-live="polite">
          {data.count && <p className="search-count">{data.count}</p>}
          {data.looked && <p className="sr-looked">{data.looked}</p>}
          {data.note && <p className="sr-note">{data.note}</p>}
        </div>
      </section>
      {data.hint && <Empty say={data.hint} />}
      {data.none && <Empty say={data.none} />}
      {data.groups.length > 0 && (
        <div className="sr-groups">
          {data.groups.map((group) => (
            <RecordGroupList key={group.id} group={group} />
          ))}
        </div>
      )}
    </article>
  );
}
