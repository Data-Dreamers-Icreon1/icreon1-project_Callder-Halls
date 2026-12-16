// "Which data do you want to work on?" (asked by Prithvi on December 6, 2026): two blocks after the sign-in, the
// existing data or a new folder of the person's own, and under them the folders the person started before. A folder
// starts empty and holds only the files added in it; nothing is shared with the demonstration. Every word, every
// folder and its count are Python's (dashboard/folders.py, GET /api/folders); the page decides nothing.
import "./folders.css";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router";

import { get, post } from "../../api";
import { SESSION } from "../../session";
import type { SignedIn } from "../../types/session";
import { Button } from "../../ui/Button";
import { Field } from "../../ui/Field";
import { Said, Waiting } from "../../ui/Fold";
import { BareFrame } from "../../ui/Frame";
import { Icon } from "../../ui/Icons";

interface FolderLine {
  key: string;
  name: string;
  made: string;
  count: string;
  open: string;
  /** the Open button's whole name, for a screen reader: "Open Maven test" */
  open_name: string;
}

interface FoldersScreen {
  title: string;
  existing: { key: string; name: string; line: string; open: string; open_name: string };
  new: { name: string; line: string; label: string; create: string };
  yours: string;
  folders: FolderLine[];
  chosen: string;
}

export function FoldersPage({ session }: { session: SignedIn }) {
  const client = useQueryClient();
  const screen = useQuery({ queryKey: ["folders"], queryFn: () => get<FoldersScreen>("/api/folders") });
  const [name, setName] = useState("");
  const navigate = useNavigate();

  useEffect(() => {
    if (screen.data) document.title = `${screen.data.title} · ${session.firm.name}`;
  }, [screen.data, session.firm.name]);

  // the service says which data the person is in now; everything read for the other data is dropped
  const arrive = (next: SignedIn) => {
    client.removeQueries({ predicate: (query) => query.queryKey[0] !== SESSION[0] });
    client.setQueryData(SESSION, next);
    void navigate("/", { replace: true }); // the person's first page of the data they chose
  };
  const open = useMutation({ mutationFn: (key: string) => post<SignedIn>("/api/folder", { key }), onSuccess: arrive });
  const start = useMutation({ mutationFn: (body: { name: string }) => post<SignedIn>("/api/folders", body), onSuccess: arrive });
  const busy = open.isPending || start.isPending;
  const problem = (open.error ?? start.error)?.message;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!name.trim() || busy) return;
    start.mutate({ name });
  };

  if (screen.isPending || screen.isError) {
    return (
      <BareFrame firm={session.firm} copy={session.copy?.line} words={session.words} theme={session.theme}>
        <main id="page" tabIndex={-1} className="folders">
          {screen.isError ? (
            <Said tone="problem">
              <p>{screen.error.message}</p>
            </Said>
          ) : (
            <Waiting shape="today" />
          )}
        </main>
      </BareFrame>
    );
  }
  const data = screen.data;
  return (
    <BareFrame firm={session.firm} copy={session.copy?.line} words={session.words} theme={session.theme}>
      <main id="page" tabIndex={-1} className="folders">
        <h1 className="folders-title">{data.title}</h1>
        {problem && (
          <Said tone="problem">
            <p>{problem}</p>
          </Said>
        )}
        <div className="folders-two">
          <section className="pane folders-block" aria-labelledby="folders-existing">
            <Icon name="data" className="folders-mark" />
            <h2 id="folders-existing">{data.existing.name}</h2>
            <p className="folders-line">{data.existing.line}</p>
            {/* the focus starts here: Enter after the sign-in goes on with the existing data, as before there were folders */}
            <Button kind="primary" autoFocus label={data.existing.open} aria-label={data.existing.open_name} onPress={() => open.mutate("")} disabled={busy} />
          </section>
          <form className="pane folders-block" aria-labelledby="folders-new" onSubmit={submit}>
            <Icon name="package" className="folders-mark" />
            <h2 id="folders-new">{data.new.name}</h2>
            <p className="folders-line">{data.new.line}</p>
            <Field label={data.new.label}>{(control) => <input {...control} className="input" type="text" maxLength={40} autoComplete="off" value={name} onChange={(event) => setName(event.target.value)} />}</Field>
            <Button kind="primary" submit once={false} label={data.new.create} disabled={busy || !name.trim()} />
          </form>
        </div>
        {data.folders.length > 0 && (
          <section className="folders-yours" aria-labelledby="folders-yours">
            <h2 id="folders-yours">{data.yours}</h2>
            <ul className="folders-list">
              {data.folders.map((folder) => (
                <li key={folder.key} className="pane folders-row">
                  <span className="folders-name">{folder.name}</span>
                  <span className="folders-count">{folder.count}</span>
                  <span className="folders-made">{folder.made}</span>
                  <Button label={folder.open} aria-label={folder.open_name} onPress={() => open.mutate(folder.key)} disabled={busy} />
                </li>
              ))}
            </ul>
          </section>
        )}
      </main>
    </BareFrame>
  );
}
