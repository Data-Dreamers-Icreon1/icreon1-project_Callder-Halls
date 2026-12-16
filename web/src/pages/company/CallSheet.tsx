import { useQuery } from "@tanstack/react-query";
import { useId, useRef, useState } from "react";

import { get } from "../../api";
import type { AccountPage, SheetData } from "../../types/company";
import { Button, LinkButton } from "../../ui/Button";
import { InfoTip, Who } from "../../ui/Chips";
import { Kick, Pane, Pill, Tile } from "../../ui/Deck";
import { Drawer } from "../../ui/Drawer";
import { Said } from "../../ui/Fold";
import { Icon, type MarkKind } from "../../ui/Icons";
import { MarkWord, Tag } from "../../ui/Mark";

// Prepare the call in look B: the call sheet as a drawer (shots4/dir-b/company-1440.png), drawn from the sheet as data
// (GET /api/accounts/<id>/sheet, dashboard/views/sheet.py): the same person, the same check and the same contents as
// the sheet that prints. "Download the call sheet" saves that sheet (call.download_href); "Print" prints it from a
// frame of it that is made only for the press. Every word is Python's; the drawer only arranges them.

const NEEDS: MarkKind[] = ["act", "push", "find", "last_call", "rest"];

export function CallSheet({ page, open, onClose, id }: { page: AccountPage; open: boolean; onClose: () => void; id: string }) {
  const call = page.call;
  const sheet = useQuery({ queryKey: ["sheet", page.id, page.review], queryFn: () => get<SheetData>(call.sheet ?? ""), enabled: open && Boolean(call.sheet) });
  const data = sheet.data;
  return (
    <Drawer
      title={data?.title ?? call.short ?? call.download}
      icon={<Icon name="sheet" />}
      open={open}
      onClose={onClose}
      closeLabel={page.labels?.close ?? ""}
      className="co-sheet"
      foot={
        data?.rules ? (
          <>
            <Icon name="info" />
            {data.rules}
          </>
        ) : undefined
      }
    >
      <div id={id} className="co-sheet-in">
        {/* the two buttons come with the page itself, so they are there the moment the drawer opens */}
        <div className="btn-row">
          {call.download_href && <LinkButton kind="primary" size="l" icon={<Icon name="down" />} label={call.download} href={call.download_href} download />}
          {call.href && <Print href={call.href} label={call.print_short ?? ""} name={data?.print.label} />}
        </div>
        {sheet.isPending && <p className="quiet">{call.note}</p>}
        {sheet.isError && (
          <Said tone="problem" quiet>
            <p role="alert">{sheet.error.message}</p>
          </Said>
        )}
        {data && <Contents data={data} />}
      </div>
    </Drawer>
  );
}

/** Print: the sheet that prints, in a frame made for the press (no script runs in it), printed by the browser. */
function Print({ href, label, name }: { href: string; label: string; name?: string }) {
  const frame = useRef<HTMLIFrameElement>(null);
  const [press, setPress] = useState(0);
  return (
    <>
      <Button size="l" icon={<Icon name="print" />} label={label} aria-label={name} title={name} local onPress={() => setPress((n) => n + 1)} />
      {press > 0 && (
        <iframe
          key={press}
          ref={frame}
          className="co-print-frame"
          title={name ?? label}
          src={href}
          sandbox="allow-same-origin allow-modals"
          tabIndex={-1}
          aria-hidden="true"
          onLoad={() => frame.current?.contentWindow?.print()}
        />
      )}
    </>
  );
}

function Contents({ data }: { data: SheetData }) {
  const step = data.step;
  const kind = NEEDS.includes(data.need.kind as MarkKind) ? (data.need.kind as MarkKind) : "rest";
  const ids = useId();
  return (
    <>
      <p className="co-meta">
        <span>{data.prepared}</span>
        <span>{data.as_of}</span>
      </p>
      {data.cover.map((line) => (
        <p key={line} className="co-meta co-cover">
          {line}
        </p>
      ))}
      <Pane kind={kind} className="co-sheet-step" as="section" label={step.label}>
        <p className="kick" data-kind={kind}>
          <MarkWord kind={kind}>{data.need.word}</MarkWord>
        </p>
        <p className="h3">{step.step}</p>
        <Who who={step.who} role={step.role} initials={step.initials} channel={step.channel} />
      </Pane>

      {data.own && (
        <section className="co-sheet-part" aria-labelledby={`${ids}-own`}>
          <Kick as="h3" id={`${ids}-own`} icon={<Icon name="note" />}>
            {data.own.title}
          </Kick>
          {data.own.line && <p className="quiet">{data.own.line}</p>}
          <ul className="co-sheet-own">
            {data.own.notes.map((note) => (
              <li key={note.id || note.text}>
                {note.text} <span className="quiet">{note.date}</span> {note.tag && <Tag inferred>{note.tag}</Tag>}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="co-sheet-part" aria-labelledby={`${ids}-ask`}>
        <Kick as="h3" id={`${ids}-ask`} icon={<Icon name="info" />}>
          {data.questions.short}
        </Kick>
        {data.questions.items.length > 0 ? (
          <ol className="asks">
            {data.questions.items.map((question) => (
              <li key={question}>{question}</li>
            ))}
          </ol>
        ) : (
          data.questions.empty && <p className="quiet">{data.questions.empty}</p>
        )}
        {data.questions.also.length > 0 && (
          <p className="co-also">
            <InfoTip label={data.questions.notes_label || data.questions.also_title} text={data.questions.notes_label || data.questions.also_title}>
              {data.questions.also_title && <b className="co-also-line">{data.questions.also_title}</b>}
              {data.questions.also.map((line) => (
                <span key={line} className="co-also-line">
                  {line}
                </span>
              ))}
            </InfoTip>
          </p>
        )}
      </section>

      <section className="co-sheet-part" aria-labelledby={`${ids}-rec`}>
        <Kick as="h3" id={`${ids}-rec`} icon={<Icon name="quote" />}>
          {data.records.short}
        </Kick>
        {data.records.items.map((record, index) => (
          <Tile key={`${record.line}-${index}`} pad>
            <p className="tile-line">
              <span>{record.line}</span>
              <Tag>{record.basis_short}</Tag>
            </p>
            {record.quote && <q className="quote">{record.quote}</q>}
          </Tile>
        ))}
        {[data.records.more, data.records.empty].filter(Boolean).map((line) => (
          <p key={line} className="quiet">
            {line}
          </p>
        ))}
      </section>

      <section className="co-sheet-part" aria-labelledby={`${ids}-people`}>
        <Kick as="h3" id={`${ids}-people`} icon={<Icon name="people" />} n={data.people.items.length || undefined}>
          {data.people.short}
        </Kick>
        {data.people.items.length > 0 && (
          <ul className="pills">
            {data.people.items.map((person) => (
              <Pill key={`${person.name}-${person.role}`} name={person.name} role={person.role} initials={person.initials}>
                {person.tags.map((tag) => (
                  <Tag key={tag}>{tag}</Tag>
                ))}
              </Pill>
            ))}
          </ul>
        )}
        {[data.people.more, data.people.empty].filter(Boolean).map((line) => (
          <p key={line} className="quiet">
            {line}
          </p>
        ))}
      </section>

      <section className="co-sheet-part" aria-labelledby={`${ids}-msg`}>
        <Kick as="h3" id={`${ids}-msg`} icon={<Icon name="mail" />}>
          {data.messages.short}
        </Kick>
        {data.messages.items.map((message, index) => (
          <div key={`${message.line}-${index}`} className="co-msg">
            <p className="co-msg-head">
              <span>{message.when_short}</span>
              <span>{message.who}</span>
              <span className="tone-word" data-tone={message.tone_kind || undefined}>
                {message.tone}
              </span>
            </p>
            <p className="co-msg-body">{message.body}</p>
          </div>
        ))}
        {[data.messages.empty, data.messages.summary, data.messages.caveat].filter(Boolean).map((line) => (
          <p key={line} className="quiet">
            {line}
          </p>
        ))}
      </section>
    </>
  );
}
