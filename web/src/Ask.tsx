import { useMutation, useQuery } from "@tanstack/react-query";
import { type FormEvent, useEffect, useId, useRef, useState } from "react";

import { get, post } from "./api";
import type { AskAnswer, AskBox } from "./types/company";
import { announce } from "./ui/announce";
import { Button } from "./ui/Button";
import { Cite, Cited } from "./ui/Cite";
import { Kick } from "./ui/Deck";
import { InfoTip } from "./ui/Chips";
import { Check } from "./ui/Field";
import { Fold, Said } from "./ui/Fold";
import { focusIfLost } from "./ui/focus";
import { Ai, Icon, withAi } from "./ui/Icons";
import { useWords } from "./ui/words";
import { Tag } from "./ui/Mark";

/** Ask AI. A saved answer shows with no call. A new question is sent only when the person has
    ticked the box that shows the cost, or pressed the one button with the cost on it: that press is the yes. */
export function Ask({ id, review }: { id: string; review: string }) {
  const address = `/api/accounts/${encodeURIComponent(id)}/ask`;
  const box = useQuery({ queryKey: ["ask", id, review], queryFn: () => get<AskBox>(`${address}?review=${encodeURIComponent(review)}`) });
  const [agree, setAgree] = useState(false);
  const [typed, setTyped] = useState("");
  const [answer, setAnswer] = useState<AskAnswer | null>(null);
  const field = useId();
  const { words: frame } = useWords();
  const asking = useMutation({
    mutationFn: ({ question, live }: { question: string; live: boolean }) => post<AskAnswer>(address, { question, review, live }),
    onSuccess: setAnswer,
  });
  if (box.isPending) return <p className="quiet">Reading the record…</p>;
  if (box.isError) {
    return (
      <Said tone="problem" quiet>
        <p role="alert">{box.error.message}</p>
      </Said>
    );
  }
  const words = box.data;
  const about = frame?.about_this ?? "";
  const ask = (question: string, live: boolean) => {
    if (question.trim() && !asking.isPending) asking.mutate({ question: question.trim(), live });
  };
  const send = (event: FormEvent) => {
    event.preventDefault();
    ask(typed, agree);
  };
  return (
    <div className="ask co-ask">
      {/* what the answers come from, and that only saved answers show here, stand behind the ⓘ (December 5, 2026:
          "too much text"); they are still Python's sentences, word for word */}
      <p className="co-ask-about">
        <InfoTip label={about || words.intro} text={about || undefined}>
          <span className="co-ask-intro">{withAi(words.intro)}</span>
          {!words.ready && <span className="co-ask-saved"> {words.saved_only}</span>}
        </InfoTip>
      </p>
      {words.ready && (
        <span title={words.agree_help}>
          <Check label={words.agree} checked={agree} onChange={setAgree} />
        </span>
      )}
      <form className="ask-form" onSubmit={send}>
        <label className="unseen" htmlFor={field}>
          {words.label}
        </label>
        <input id={field} className="input" value={typed} maxLength={words.max_chars} placeholder={words.placeholder} onChange={(event) => setTyped(event.target.value)} />
        <Button kind="primary" submit label={words.button} disabled={asking.isPending || !typed.trim()} once={false} />
      </form>
      {!answer && words.offered[0] && (
        <div className="offered">
          <Button label={words.offered[0]} disabled={asking.isPending} once={false} onPress={() => ask(words.offered[0], agree)} />
        </div>
      )}
      {asking.isPending && <p className="quiet">Reading the record…</p>}
      {asking.isError && (
        <Said tone="problem" quiet>
          <p role="alert">{asking.error.message}</p>
        </Said>
      )}
      {answer && !asking.isPending && <Answer answer={answer} onSend={(question) => ask(question, true)} />}
      {answer && answer.next.length > 0 && (
        <div className="co-next">
          <Kick as="h4" icon={<Icon name="spark" className="ai" />}>
            {words.next_label}
          </Kick>
          <div className="offered">
            {answer.next.map((question) => (
              <Button key={question} label={question} disabled={asking.isPending} once={false} onPress={() => ask(question, agree)} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function Answer({ answer, onSend }: { answer: AskAnswer; onSend: (question: string) => void }) {
  const [open, setOpen] = useState<string | null>(null);
  const [seen, setSeen] = useState<string[]>([]);
  const base = useId();
  // the answer is said through the app's live region (the question, then its first sentence, as Python sent them),
  // and takes the focus when the pressed question left the page, so the next Tab is the first number beside it
  const head = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    const first = answer.status === "answered" ? answer.sentences?.[0]?.text : answer.status === "unavailable" ? answer.why : answer.cannot;
    announce([answer.head, first].filter(Boolean).join(" "));
    focusIfLost(() => head.current);
  }, [answer]);
  const asked = (
    <p className="asked" tabIndex={-1} ref={head}>
      {answer.head}
    </p>
  );
  if (answer.status === "unavailable") {
    return (
      <div className="answer">
        {asked}
        <p className="sentence">{answer.why}</p>
        {answer.hint && <p className="quiet">{answer.hint}</p>}
        {answer.send && <Button kind="primary" label={answer.send} onPress={() => onSend(answer.question)} />}
      </div>
    );
  }
  if (answer.status !== "answered") {
    return (
      <div className="answer">
        {asked}
        <p className="sentence">
          <b>{answer.cannot}</b>
        </p>
        <p className="quiet">{answer.why}</p>
      </div>
    );
  }
  const byNumber = new Map((answer.cited ?? []).map((item) => [item.n, item]));
  const toggle = (key: string) => {
    setOpen(open === key ? null : key);
    if (!seen.includes(key)) setSeen([...seen, key]);
  };
  return (
    <div className="answer">
      {asked}
      {(answer.sentences ?? []).map((sentence, index) => (
        <div key={index} className="answer-part">
          <p className="answer-sentence">
            {sentence.text}{" "}
            {sentence.cites.map((n) => {
              const key = `${index}-${n}`;
              return <Cite key={n} n={n} open={open === key} seen={seen.includes(key)} title={answer.open_hint} controls={`${base}-${key}`} onToggle={() => toggle(key)} />;
            })}
          </p>
          {sentence.cites.map((n) => {
            const key = `${index}-${n}`;
            const record = byNumber.get(n);
            return open === key && record ? <Cited key={n} id={`${base}-${key}`} record={record} /> : null;
          })}
        </div>
      ))}
      <p className="co-draft">
        <Tag inferred icon={<Ai size={12} />}>
          {answer.tag}
        </Tag>
      </p>
      <Fold quiet summary={answer.sources_title} className="sources">
        <p className="quiet">{answer.made}</p>
        <ol className="co-sources">
          {(answer.cited ?? []).map((item) => (
            <li key={item.n}>
              {item.date && <b>{item.date}</b>} {item.line}
            </li>
          ))}
        </ol>
        <p className="quiet">{answer.traced}</p>
      </Fold>
    </div>
  );
}
