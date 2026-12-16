// The sign-in screen in look B (the demo starts here): the frame's line with the wordmark and the theme switch only
// (ui/Frame.tsx BareFrame), the stopped notice, the form on a panel and, when one person is offered, the four
// questions the tool answers for each company, large, on the deck beside it. Drawn at any address while nobody is
// signed in. Every word is the session's (dashboard/views/sign_in.py): the title, who, the passcode's hints (Caps
// Lock, a space at the end), the busy words, the problem the service says, the line under the form.
import "./signin.css";

import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from "react";

import { useSignIn } from "../../session";
import type { SignedOut } from "../../types/session";
import { Button } from "../../ui/Button";
import { Field, PersonChoice } from "../../ui/Field";
import { Said } from "../../ui/Fold";
import { BareFrame } from "../../ui/Frame";
import { Icon } from "../../ui/Icons";

export function SignInPage({ session }: { session: SignedOut }) {
  const screen = session.sign_in;
  const [person, setPerson] = useState(screen.people[0]?.id ?? "");
  const [passcode, setPasscode] = useState("");
  const [caps, setCaps] = useState(false);
  const field = useRef<HTMLInputElement>(null);
  const signIn = useSignIn();

  useEffect(() => {
    document.title = `${screen.title} · ${session.firm.name}`;
  }, [screen.title, session.firm.name]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!person || !passcode || signIn.isPending) return;
    signIn.mutate(
      { person, passcode },
      {
        onError: () => {
          setPasscode("");
          field.current?.focus();
        },
      },
    );
  };
  // the key's own state, read as it is pressed: the words are Python's
  const lock = (event: KeyboardEvent<HTMLInputElement>) => setCaps(event.getModifierState("CapsLock"));
  const hints = [caps && screen.caps, passcode.endsWith(" ") && screen.space].filter(Boolean) as string[];

  return (
    <BareFrame firm={session.firm} copy={session.copy?.line} words={session.words} theme={session.theme}>
      <main id="page" tabIndex={-1} className={screen.four ? "signin signin-two" : "signin"}>
        <form className="pane signin-form" onSubmit={submit} aria-labelledby="sign-in-title">
          <h1 id="sign-in-title">{screen.title}</h1>
          {session.why && (
            <Said tone="note" quiet={false}>
              <p>{session.why}</p>
            </Said>
          )}
          <PersonChoice people={screen.people} label={screen.who} chosen={person} onChoose={setPerson} />
          <Field
            label={screen.passcode}
            extra={
              hints.length ? (
                <span className="signin-hint">
                  <Icon name="alert" />
                  {hints.join(" ")}
                </span>
              ) : undefined
            }
          >
            {(control) => (
              <input
                ref={field}
                className="input signin-passcode"
                type="password"
                autoComplete="current-password"
                autoFocus
                value={passcode}
                onChange={(event) => setPasscode(event.target.value)}
                onKeyDown={lock}
                onKeyUp={lock}
                onBlur={() => setCaps(false)}
                {...control}
              />
            )}
          </Field>
          <Button kind="primary" size="l" submit className="signin-go" label={screen.button} busy={signIn.isPending && (screen.busy || screen.button)} disabled={!passcode} once={false} icon={<Icon name="fwd" />} />
          {signIn.isError && (
            <div role="alert">
              <Said tone="problem" quiet>
                <p>{signIn.error.message}</p>
              </Said>
            </div>
          )}
          <p className="signin-note">{screen.note}</p>
        </form>
        {screen.four && (
          <section className="signin-four" aria-labelledby="sign-in-four">
            <p className="signin-lead" id="sign-in-four">
              {screen.four.lead}
            </p>
            <ul className="signin-questions">
              {screen.four.questions.map((question) => (
                <li key={question}>
                  <span className="signin-cube" aria-hidden="true" />
                  <span>{question}</span>
                </li>
              ))}
            </ul>
            <p className="signin-foot">
              <Icon name="sheet" />
              {screen.four.foot}
            </p>
          </section>
        )}
      </main>
    </BareFrame>
  );
}
