import { ChannelIcon, Who } from "../Chips";
import { Icon, ICON_NAMES, type IconName } from "../Icons";
import { Section, State, States } from "./parts";

// The icon set in the gallery (development only): every drawing at the three sizes the pages use, on paper and on
// ink, and the places where a drawing stands for a word. The example words are the ones Python writes.

const GROUPS: [string, IconName[]][] = [
  ["How a person is reached", ["mail", "phone", "meeting", "note", "letter", "message", "building", "person", "people"]],
  ["What a record is", ["proposal", "guard", "verbal-yes", "signed", "lost", "stalled", "wait", "record", "web", "outreach"]],
  ["A company's labels", ["trend-up", "trend-flat", "trend-down", "confidence-0", "confidence-1", "confidence-2", "confidence-3", "quiet", "changed", "money", "calendar", "forecast", "tone"]],
  ["What a person can do", ["prepare-call", "ask-ai", "write-back", "down", "up", "print", "find", "info", "alert", "package", "sheet", "pen", "spark"]],
  ["The frame", ["check", "done", "done-ring", "close", "back", "fwd", "chev-down", "chev-up", "chev-right", "plug", "redo", "sign-out", "sun", "moon", "keys", "nav-today", "nav-pipeline", "nav-account", "nav-partners", "today", "list", "pie", "chart", "data"]],
];
const grouped = new Set(GROUPS.flatMap(([, names]) => names));
const REST = ICON_NAMES.filter((name) => !grouped.has(name));

function Sheet({ names, ink }: { names: IconName[]; ink?: boolean }) {
  return (
    <ul className={ink ? "g-icons g-icons-ink" : "g-icons"}>
      {names.map((name) => (
        <li key={name}>
          <Icon name={name} size={32} />
          <Icon name={name} size={24} />
          <Icon name={name} size={16} />
          <code>{name}</code>
        </li>
      ))}
    </ul>
  );
}

export function IconSet() {
  return (
    <Section id="icons" name="The icon set (24 px grid, one 1.8 px line, the colour of the words)">
      <States>
        {GROUPS.map(([title, names]) => (
          <State key={title} name={`${title}: 32, 24 and 16 px`}>
            <Sheet names={names} />
          </State>
        ))}
        {REST.length > 0 && (
          <State name="Others">
            <Sheet names={REST} />
          </State>
        )}
        <State name="On the accent (the one bright button)">
          <Sheet names={["mail", "phone", "meeting", "note", "prepare-call", "ask-ai", "write-back", "trend-up", "confidence-2", "money", "verbal-yes", "signed"]} ink />
        </State>
        <State name="A person and how to reach them: the word is the icon's name and tooltip">
          <p className="g-row">
            <span className="who">
              <span className="who-name">Elena Voss</span>
              <ChannelIcon channel="Email" wordless />
            </span>
            <span className="who">
              <span className="who-name">Jordan Hale</span>
              <ChannelIcon channel="Meeting" wordless />
            </span>
            <span className="who">
              <span className="who-name">Carlos Rossi</span>
              <ChannelIcon channel="Call" wordless />
            </span>
            <span className="who">
              <span className="who-name">the risk partner</span>
              <ChannelIcon channel="Internal" wordless />
            </span>
          </p>
          <p className="g-row">
            <Who who="Elena Voss" role="CFO" initials="EV" channel="Email" />
          </p>
        </State>
        <State name="With a name of its own (role img), and beside its word (hidden)">
          <p className="g-row">
            <Icon name="verbal-yes" label="Verbal yes" size={20} />
            <span>
              <Icon name="proposal" /> Proposal sent
            </span>
            <span>
              <Icon name="confidence-3" /> High confidence
            </span>
            <span>
              <Icon name="trend-down" /> Slowing
            </span>
          </p>
        </State>
      </States>
    </Section>
  );
}
