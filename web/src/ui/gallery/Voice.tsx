// Development only: "Speak the note" (VoiceNote) around a note box, drawn with the service's own answer (write.voice
// of ABC Corp's page, November 28, 2026). Press it here to see each state in this browser; a browser with no speech
// recognition draws Python's sentence in place of the button.
import { useRef, useState } from "react";

import { VoiceNote, type VoiceWords } from "../VoiceNote";
import { Section, State, States } from "./parts";

const END = " Nothing is saved until you press Save the note. Press Start listening to begin.";
export const VOICE: VoiceWords = {
  lang: "en-US",
  label: "Speak the note",
  stop: "Stop",
  start: "Start listening",
  listening: "Listening…",
  stopped: "Stopped listening. Read the note and correct it before you save it.",
  privacy: `Your browser turns your speech into text, with its maker's speech service, over the internet.${END}`,
  privacy_by: {
    chrome: `Your browser turns your speech into text (in Chrome, with Google's service, over the internet).${END}`,
    edge: `Your browser turns your speech into text (in Edge, with Microsoft's service, over the internet).${END}`,
    safari: `Your browser turns your speech into text (in Safari, with Apple's service; on some Macs the speech never leaves the Mac).${END}`,
  },
  unsupported: "This browser cannot turn speech into text.",
  failed: "The browser could not turn speech into text just now (no internet, or no microphone). Type the note, or try again.",
  denied: "The browser was not allowed to use the microphone. Type the note, or allow the microphone for this page and try again.",
  heard_nothing: "No words were heard. Type the note, or try again.",
  mac_dictation: "On a Mac you can also press the Fn key twice to dictate into the box.",
};

function Note({ voice }: { voice: VoiceWords | null }) {
  const [text, setText] = useState("");
  const box = useRef<HTMLTextAreaElement>(null);
  return (
    <VoiceNote voice={voice} value={text} onChange={setText} max={1200} field={box}>
      <textarea ref={box} className="g-note" aria-label="What happened on the call?" rows={4} value={text} onChange={(event) => setText(event.target.value)} />
    </VoiceNote>
  );
}

export function VoiceParts() {
  return (
    <Section id="voice" name="VoiceNote (speak the note in Write back)">
      <States>
        <State full name="with Python's words: the first press says where the sound goes; the next listens (Stop, Escape or a silence ends it); the words still being heard are drawn in the box, lighter">
          <Note voice={VOICE} />
        </State>
        <State full name="CALDER_VOICE=off (write.voice is null): the note box alone">
          <Note voice={null} />
        </State>
      </States>
    </Section>
  );
}
