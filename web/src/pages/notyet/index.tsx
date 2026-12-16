// A page of the person's role that is not drawn here yet (the data admin's Open data), in look B: the page's name
// large, and on one panel Python's sentence (pages[].not_yet, dashboard/views/frame.py), what still works in the
// earlier dashboard, the line that opens it and where it opens. Every word is the session's.
import "./notyet.css";

import type { PageLink } from "../../types/session";
import { Pane } from "../../ui/Deck";
import { CodeLine } from "../../ui/Fold";
import { Icon } from "../../ui/Icons";

export function NotYetPage({ page }: { page: PageLink }) {
  const words = page.not_yet;
  return (
    <article className="notyet" aria-labelledby="notyet-name">
      <h1 className="title-xl" id="notyet-name">
        {page.name}
      </h1>
      {words && (
        <Pane kind="rest" className="notyet-pane">
          <p className="notyet-say">
            <Icon name="clock" />
            <span>{words.say}</span>
          </p>
          <p className="notyet-more">{words.more}</p>
          <CodeLine>
            <Icon name="data" />
            {words.how}
          </CodeLine>
          <p className="notyet-where">{words.where}</p>
        </Pane>
      )}
    </article>
  );
}
