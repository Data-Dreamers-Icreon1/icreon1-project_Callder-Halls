import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { post, upload } from "./api";
import type { Said, Screen, ScreenTable, Today } from "./types/today";
import { Button, Icon } from "./ui";
import { announce } from "./ui/announce";
import { focusIfLost } from "./ui/focus";
import { NotRead, PartRead, ReadAll, withAi } from "./ui/Icons";
import { useListChanged } from "./WeekData";

function formOf(files: File[]): FormData {
  const form = new FormData();
  for (const file of files) form.append("files", file);
  return form;
}

/** The card that says what was added (Today draws it over the deck): it takes the focus when the pressed button is gone. */
const result = () => document.querySelector<HTMLElement>(".today-said");

/** Add new data and the week's data package, as one thing with one wait: any file can be chosen, and before
    anything is added the service says what the tool can read in it (the screening); for a table the rules do not
    know the AI can be asked how to read it, with the cost on the button. The week's data package stays one press.
    While one of them is answered the others wait (held, never disabled: the focus stays). Every word and count is
    the service's. Today draws the parts where they belong: the package on the deck, Choose files and the screening
    at the foot. */
export function useAddData(today: Today | null, onSaid: (said: Said) => void) {
  const changed = useListChanged();
  const input = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [screen, setScreen] = useState<Screen | null>(null);
  const [left, setLeft] = useState<string[]>([]); // proposals the person said no to
  const reset = () => {
    setFiles([]);
    setScreen(null);
    setLeft([]);
    if (input.current) input.current.value = "";
  };
  const look = useMutation({
    mutationFn: (chosen: File[]) => upload<{ screen: Screen }>("/api/monday/screen", formOf(chosen)),
    onSuccess: (reply) => setScreen(reply.screen),
  });
  const askAi = useMutation({
    mutationFn: () => upload<{ screen: Screen }>("/api/monday/screen?ai=true", formOf(files)),
    onSuccess: (reply) => setScreen(reply.screen),
  });
  const add = useMutation({
    mutationFn: () => {
      const form = formOf(files);
      const confirmed: Record<string, NonNullable<ScreenTable["ai"]>["given"]> = {};
      for (const table of screen?.tables ?? []) if (table.ai?.given && !left.includes(table.name)) confirmed[table.name] = table.ai.given;
      if (Object.keys(confirmed).length) form.append("headings", JSON.stringify(confirmed));
      return upload<{ said: Said }>("/api/monday/files", form);
    },
    onSuccess: async (reply) => {
      onSaid(reply.said);
      reset();
      await changed();
      focusIfLost(result);
    },
  });
  const addPackage = useMutation({
    mutationFn: (name: string) => post<{ said: Said }>("/api/monday/package", { name }),
    onSuccess: async (reply) => {
      onSaid(reply.said);
      reset();
      await changed();
      focusIfLost(result);
    },
  });
  const busy = look.isPending || askAi.isPending || add.isPending || addPackage.isPending;
  const problem = (look.error ?? askAi.error ?? add.error ?? addPackage.error)?.message ?? "";
  return {
    today,
    words: today?.add ?? null,
    input,
    screen,
    left,
    setLeft,
    busy,
    problem,
    look,
    askAi,
    add,
    addPackage,
    reset,
    /** the files the person chose: the screening is asked for at once */
    choose(chosen: File[]) {
      setFiles(chosen);
      setScreen(null);
      setLeft([]);
      if (chosen.length) look.mutate(chosen);
    },
  };
}

export type AddData = ReturnType<typeof useAddData>;

/** The week's data package on the deck: its words ("Week 4, December 7, 2026") and the one press that adds it; or,
    when every package is on the list, Python's sentence. */
export function PackageControl({ add }: { add: AddData }) {
  const pkg = add.today?.package;
  if (!pkg) return add.today?.all_added ? <p className="today-package-done">{add.today.all_added}</p> : null;
  return (
    <div className="today-package" role="group" aria-label={pkg.label}>
      <p className="today-package-words">
        <span className="today-package-label unseen">{pkg.label}</span>
        <b>{pkg.words}</b>
      </p>
      <Button
        icon={<Icon name="up" />}
        label={pkg.button}
        busy={add.addPackage.isPending && (pkg.busy || add.words?.busy.adding)}
        disabled={add.busy && !add.addPackage.isPending}
        onPress={() => add.addPackage.mutateAsync(pkg.name).catch(() => undefined)}
      />
    </div>
  );
}

/** Add new data at the foot of the page: Choose files (a file box behind a button), and the kinds of file it takes. */
export function AddFiles({ add }: { add: AddData }) {
  const words = add.words;
  if (!words) return null;
  return (
    <span className="today-add" role="group" aria-label={words.title}>
      <span className="today-add-title">{words.title}</span>
      <label className={add.busy ? "btn today-file is-held" : "btn today-file"} title={words.formats}>
        <Icon name="up" />
        {add.look.isPending ? words.busy.reading : words.choose}
        <input
          ref={add.input}
          type="file"
          multiple
          accept={words.types.join(",")}
          aria-disabled={add.busy || undefined}
          onClick={(event) => {
            if (add.busy) event.preventDefault(); // held, not disabled: a disabled field drops the focus
          }}
          onChange={(event) => add.choose(Array.from(event.target.files ?? []))}
        />
      </label>
      <span className="today-add-formats unseen">{words.formats}</span>
    </span>
  );
}

/** What the tool can read in the chosen files, table by table, before anything is added; the AI's proposal for a
    table the rules do not know; Add to the list and Cancel. */
export function Screening({ add }: { add: AddData }) {
  const { screen, words, busy } = add;
  // the screening takes the focus and its heading is said, so the next Tab is in it ("Add to the list"), not on the
  // week's package or on Choose files
  const head = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (!screen) return;
    head.current?.focus();
    announce(screen.title);
  }, [screen]);
  if (!screen || !words) return null;
  return (
    <section className="pane pane-pad screen today-screen" aria-busy={busy} aria-labelledby="today-screen-head">
      <h2 className="today-screen-head" id="today-screen-head" tabIndex={-1} ref={head}>
        <Icon name="find" />
        {screen.title}
      </h2>
      {screen.check && <p className="today-screen-check">{screen.check}</p>}
      <ul className="today-tables">
        {screen.tables.map((table) => (
          <Table key={table.name} table={table} used={!add.left.includes(table.name)} onUse={(use) => add.setLeft(use ? add.left.filter((name) => name !== table.name) : [...add.left, table.name])} />
        ))}
      </ul>
      {screen.problem && <p className="today-wrong">{withAi(screen.problem)}</p>}
      {screen.no_ai && <p className="today-part-quiet">{withAi(screen.no_ai)}</p>}
      {screen.add.why && <p className="today-part-quiet">{screen.add.why}</p>}
      <div className="btn-row">
        {screen.ask && (
          <button type="button" className="btn" onClick={() => busy || add.askAi.mutate()} aria-disabled={busy || undefined} aria-busy={add.askAi.isPending} title={screen.ask.note}>
            <Icon name="spark" className="ai" />
            {add.askAi.isPending ? words.busy.asking : screen.ask.button}
          </button>
        )}
        <Button
          kind="primary"
          icon={<Icon name="up" />}
          label={screen.add.button}
          busy={add.add.isPending && words.busy.adding}
          disabled={(busy && !add.add.isPending) || !screen.add.ready}
          onPress={() => add.add.mutateAsync().catch(() => undefined)}
        />
        <button
          type="button"
          className="btn"
          onClick={() => {
            if (busy) return;
            add.reset();
            add.input.current?.focus(); // the screening is gone: back to "Choose files"
          }}
          aria-disabled={busy || undefined}
        >
          {screen.add.cancel}
        </button>
      </div>
      {screen.ask && <p className="today-part-quiet">{withAi(screen.ask.note)}</p>}
    </section>
  );
}

/** One table of the chosen files: whether the rules read it, in one line, and what the AI proposes for it. */
function Table({ table, used, onUse }: { table: ScreenTable; used: boolean; onUse: (use: boolean) => void }) {
  return (
    <li className={`today-table st ${table.state}`} data-state={table.state}>
      <span className="today-table-mark">
        {table.state === "read" && <ReadAll />}
        {table.state === "part" && <PartRead />}
        {table.state === "not_read" && <NotRead />}
        {table.word}
      </span>
      <span className="today-table-what">
        <span className="today-table-first">
          <b>{table.name}</b>
          <span>{table.head}</span>
        </span>
        {table.lines.map((line, index) => (
          <span key={line} className={index < (table.first ?? 0) ? "today-table-line is-key" : "today-table-line"}>
            {line}
          </span>
        ))}
        {table.ai && (
          <span className="today-ai">
            <span className="today-ai-head">
              <span>{withAi(table.ai.head)}</span>
              {table.ai.from && <span className="tag">{table.ai.from}</span>}
            </span>
            {table.ai.pairs.length > 0 && (
              <span className="today-pairs">
                {table.ai.pairs.map((pair) => (
                  <span key={pair.heading} className="today-pair">
                    <i>{pair.heading}</i>
                    <span aria-hidden="true">→</span>
                    {pair.label}
                  </span>
                ))}
              </span>
            )}
            {table.ai.unused && <span className="today-table-line">{table.ai.unused}</span>}
            {table.ai.result && <span className="today-ai-result">{table.ai.result}</span>}
            {table.ai.lines.map((line) => (
              <span key={line} className="today-table-line">
                {line}
              </span>
            ))}
            {table.ai.given && (
              <label className="today-use">
                <input type="checkbox" checked={used} onChange={(event) => onUse(event.target.checked)} /> {table.ai.use}
              </label>
            )}
          </span>
        )}
      </span>
    </li>
  );
}
