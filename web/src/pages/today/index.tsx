// Today in look B, "Command deck" (b-today, November 30, 2026): it stands on B's canvas, with B's tokens and the
// shared parts; its own rules are in today.css. Keep the export TodayPage (no props): web/src/App.tsx routes /today to it.
import "./today.css";

import { Monday } from "../../Monday";

export function TodayPage() {
  return <Monday />;
}
