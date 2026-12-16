// Development only: the email a company's step calls for (ContactButtons beside the person, EmailDraft under the
// actions) in every state, drawn with the service's own answers (email.fixtures.ts). Neutral: the chosen look
// re-skins them by their classes (.mail-by, .mail …, web/src/styles/email.css).
import { useState } from "react";

import { ContactButtons, EmailDraft } from "../EmailDraft";
import { ABC, EARLIER, NIMBLE, OLDWICK, PROBLEM } from "./email.fixtures";
import { Section, State, States } from "./parts";

export function EmailParts() {
  // one email open at a time, as on the company page: its region's id is the one its button controls
  const [open, setOpen] = useState<"abc" | "nimble" | null>("abc");
  return (
    <Section id="email" name="ContactButtons and EmailDraft (the email a step calls for)">
      <States>
        <State name="beside the person: the email (ABC Corp after Week 3, Email)">
          <p className="g-row">
            <ContactButtons contact={ABC.contact} expanded={open === "abc"} onOpen={() => setOpen("abc")} />
          </p>
        </State>
        <State name="beside the person: the email and the meeting's invitation (Nimblepath Software, Meeting)">
          <p className="g-row">
            <ContactButtons contact={NIMBLE.contact} expanded={open === "nimble"} onOpen={() => setOpen("nimble")} />
          </p>
        </State>
        <State name="an earlier review date: Python's line, no button">
          <p className="g-row">
            <ContactButtons contact={EARLIER} expanded={false} onOpen={() => undefined} />
          </p>
        </State>
        <State name="a mistake in config/emails.yaml: the sentence, the page works on">
          <p className="g-row">
            <ContactButtons contact={{ button: null, invite: null, note: "", problem: PROBLEM }} expanded={false} onOpen={() => undefined} />
          </p>
        </State>
        <State full name="the email open (press a button above to open the other): To with the other decision makers, the subject and the body to change, Open in my email, Copy the email, Python's lines; a meeting step adds its invitation, and a person with no email is said with why">
          {open === "abc" && <EmailDraft people={ABC.people} first={ABC.contact.button?.person ?? ""} onClose={() => setOpen(null)} />}
          {open === "nimble" && <EmailDraft people={[...NIMBLE.people, ...OLDWICK]} first={NIMBLE.contact.button?.person ?? ""} onClose={() => setOpen(null)} />}
        </State>
      </States>
    </Section>
  );
}
