// The data pictures (BUILD-SPEC 2.11). Each draws once, has a text equivalent on its page, and takes only fields
// Python sends. Each one exported here has its own error boundary (2.8): a picture that breaks is replaced by the
// boundary's sentence and its page stays.
import { type ComponentType, createElement } from "react";

import { Boundary } from "../Broken";
import { BusyPieces as BusyPiecesRaw, BusyTrack as BusyTrackRaw } from "./BusyTrack";
import { Roll as RollRaw, StageHistory as StageHistoryRaw } from "./Roll";
import { HistoryBar as HistoryBarRaw, PaceLine as PaceLineRaw, StageBar as StageBarRaw, Tenths as TenthsRaw, ThirtySquares as ThirtySquaresRaw } from "./Small";
import { RecordTimeline as RecordTimelineRaw, WayTicks as WayTicksRaw } from "./Timeline";
import { WeekMap as WeekMapRaw } from "./WeekMap";

/** The picture inside its own boundary. */
function guarded<P extends object>(at: string, Picture: ComponentType<P>): ComponentType<P> {
  const Guarded = (props: P) => createElement(Boundary, { at: `picture ${at}`, children: createElement(Picture, props) });
  Guarded.displayName = `Guarded(${at})`;
  return Guarded;
}

export const BusyTrack = guarded("busy track", BusyTrackRaw);
export const BusyPieces = guarded("busy pieces", BusyPiecesRaw);
export const Roll = guarded("roll", RollRaw);
export const StageHistory = guarded("stage history", StageHistoryRaw);
export const Tenths = guarded("tenths", TenthsRaw);
export const ThirtySquares = guarded("thirty squares", ThirtySquaresRaw);
export const StageBar = guarded("stage bar", StageBarRaw);
export const HistoryBar = guarded("history bar", HistoryBarRaw);
export const PaceLine = guarded("pace line", PaceLineRaw);
export const RecordTimeline = guarded("time line", RecordTimelineRaw);
export const WayTicks = guarded("way ticks", WayTicksRaw);
export const WeekMap = guarded("week map", WeekMapRaw);

export { lessMovement, useFillOnce } from "./common";
export type { RollGroup } from "./Roll";
export type { TimelinePicture } from "./Timeline";
export type { WeekMapData } from "./WeekMap";
