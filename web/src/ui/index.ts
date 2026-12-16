// The shared components (BUILD-SPEC 2.7), for every page: import { Band, Row, … } from "../../ui".
// Every word a component shows comes from its props, and every prop comes from the service. A component never
// counts, sorts, groups or words anything. Page packages do not edit web/src/ui/ (write what you need in your report).
export { type ActionItem, Actions, Part, partId, Reveal } from "./Actions";
export { announce, useAnnounce } from "./announce";
export { Band, type StateItem, StateLine } from "./Band";
export { BusyLine, CopyLine, StoppedAsOf, StoppedBar, UpdatedBar, useLink } from "./Bars";
export { Box, canShowModal } from "./Box";
export { Boundary, Broken } from "./Broken";
export { btnClass, Button, LinkButton, useStopped } from "./Button";
export { Avatar, ChannelIcon, channelIcon, InfoTip, MoveChip, Who } from "./Chips";
export { Cite, Cited, type CitedRecord, Figures, Sheet } from "./Cite";
export { Cover, CoverBar, type FrameBars, useFrameBars } from "./CoverBar";
export { type CubeGroup, CubeStrip, type CubeStripProps } from "./CubeStrip";
export { type DateArrow, DateStep, Deck, Kick, Pane, Pill, StepCard, Tile } from "./Deck";
export { Drawer, type DrawerProps } from "./Drawer";
export { type ContactFields, type ContactPart, type ContactPerson, ContactButtons, EMAIL_PART, EMAIL_PART_ID, EmailDraft, type EmailAction, type InviteAction, mailtoHref } from "./EmailDraft";
export { FALLBACK } from "./fallback";
export { Check, Field, type FieldControl, PersonChoice } from "./Field";
export { Figure, NeedBand, OddsLine, StageStrip, type StageStep } from "./Figure";
export { type FindAnswer, FindCompany, KeysCard } from "./FindCompany";
export { CodeLine, Empty, Fold, Said, Waiting } from "./Fold";
export { BareFrame, Frame, LiveRegions, ThemeSwitch } from "./Frame";
export { Icon, type IconName, IconOf, isIcon, type MarkKind, NavMark, Symbols } from "./Icons";
export { moveRow, setSingleKeys, singleKeysOn, useKeys } from "./keys";
export { LINE_PARTS, type LineCompany, LineRow, type LineRowProps, Lines } from "./LineRow";
export { Mark, MarkWord, Tag } from "./Mark";
export { MyNotes, type MyNotesBox, MyNotesPart, type MyNote, type TidyDraft } from "./MyNotes";
export { useOnce } from "./once";
export { Pulse, type PulsePoint, type PulseProps } from "./Pulse";
export { type RecordGroup, RecordGroupList, type RecordHit, RecordOption, type SearchAnswer, searchApi } from "./RecordHits";
export { Receipt, type ReceiptState } from "./Receipt";
export { Lead, Row, type RowCompany, Rows } from "./Row";
export { ScrollRegion } from "./ScrollRegion";
export { type StatementHead, Statement } from "./Statement";
export { Seg, type SegOption, type TabItem, Tabs } from "./Tabs";
export { busyStore, useBusy, useInSight } from "./useBusy";
export { VoiceNote, type VoiceNoteProps, type VoiceWords } from "./VoiceNote";
export { useWords } from "./words";
