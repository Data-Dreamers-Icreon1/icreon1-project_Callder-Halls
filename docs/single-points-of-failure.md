# Single points of failure: what could stop the demo, and the way around each

## November 28, 2026: five new features, tested from six sides, and what was fixed

Prithvi asked for five features on November 28, 2026: an email from a company's page, a voice note in Write back, CRM
exports linked by ID, My notes with "Tidy with AI", and a search across a leader's companies; and for icons in place
of descriptions. They were joined into one copy and then tested from six sides: what a person must never see, the
data, the keyboard and a screen reader, Daniel's week played by hand, starting the copy, and every machine check. The
test found 102 things, 15 of them to fix first. All 15 are fixed, and most of the others, in two rounds; the second
round fixed what a last check found in the first (one regression among them). Each row below was seen before its fix
and has a test that fails without it, unless the row says otherwise. What was left, and the decisions that wait for
Prithvi, are in the work log (`docs/HANDOFF.md`, November 28, 2026).

### Fixed on November 28, 2026

| Broken on purpose | Before | Now |
|---|---|---|
| A note that states nothing ("We are far from a verbal yes.", "Still waiting for a verbal yes.", "They said yes to a second meeting."), typed or spoken | 43 of 69 such sentences were read as facts; six of them typed through Write back moved three companies to Verbal win. | 0 of 69, typed and as a voice note writes them; each is held back with its reason and is an open question (`tests/test_notes_reader_cases.py`, 277 cases; `tests/test_notes_write_back.py`). Still a word check: see the row under "The five that matter most". |
| The Ask AI box on a computer with no key, or with `CALDER_AI_LIVE=off` | It named three of Daniel's companies to the other account leaders. | It names a saved answer only for a company the person may open on that answer's date (`tests/test_roles.py`). |
| A delete sent with the id of another leader's note | "Only the person who wrote a note can delete it.": the answer told that the note exists. | The same sentence as for an id nobody has (`tests/test_write_back.py`). |
| A company's name in a file with a tag, a table sign or `=HYPERLINK(...)` | It went as written into the partners' sheet to download. | Plain text: `partners.plain` (`tests/test_partners.py`). |
| A contact's address with a hidden line break (`%0d%0a`) and a second address | It was written after `mailto:` in the calendar file. | "The email address on file cannot be used.", no email and no invitation (`tests/test_contact_actions.py`). |
| Tidy with AI on a note that names the firm's own people | The leader's own name and the other leaders' names were sent as typed. | Every name in `config/roles.yaml` and every owner on the list is replaced by a mark before sending (`tests/test_my_notes.py`, with a stand-in for the model). |
| A CRM export says a deal is won, with no day for it but the day the row was last changed | One row took Oak Glen Clinics from Aware to Signed. | It stays the CRM's claim and moves no stage, said in the screening and logged (`tests/test_linked_fixes.py`). With a day for the stage it signs as before. |
| A meeting whose outcome says it was cancelled, a no show or only scheduled | Read as held, Known, and it moved the stage. | No signal; counted and named in the screening and the result, and logged (same test file). |
| Several ids in one cell ("C-3;C-1") | The first was used, in silence. | None is used; the row is said and logged (same). |
| A CRM's company file names a company that is not on the list (renamed in the CRM) | A new target company with no owner took the leader's deal, meeting and email. | Not added; its rows are left out, said by name and id (same). The other choice is a setting (`company_not_on_list: added`). |
| The tool's own target list with a new company, beside its own contacts or client messages file | After the fix above it was taken for a CRM's company file: the company and 155 rows were left out, and the head said "0 rows used" while each file's line said its rows were used. | A company is kept out only when the files are a CRM's export; the head and the lines agree (same; found by the last check and fixed in the second round). |
| A company off the list, after a file is added | Its id changed at every build: `/accounts/OFF-002` became another company. | The id is worked out from the name and is the same in every build (same). |
| A row of Daniel's file that carries the id of another leader's company | The screening named that company to him. | Counted, never named (same). |
| A leaving day written 12/31/2026 in a contacts file | The screening said "Read"; the add answered with the error's own name. | One check for every day column, in the screening and in the add; the row is refused and said, the rest is added (same). |
| An add that changes the review dates | "Review date moved from November 11" was said by every add and stayed after an add that moved nothing; new and dropped dates were not said. | Worked out for the newest add in the build, and said only for it, on Today; a dropped date is named (same). |
| A misspelt key (`days_kep: 3`) or a value of the wrong kind (`follow_added_files: maybe`) in a settings file | "Settings: all read." | One sentence at the start names the file, the place and the nearest key the tool does read, and the start stops; a key not read deeper in a file is a note (`tests/test_settings_files.py`). |
| `CALDER_AI_LIVE=off` written as `export CALDER_AI_LIVE=off`, or `.env` saved with a byte-order mark | Not read: live calls stayed allowed, and nothing said so. `CALDER_VOICE=off` the same. | Read however it is written; a line for the switch that is not understood counts as off, and the window says so (`tests/test_env_file.py`). |
| The disk fills up while the starter builds the list | Six lines of a traceback. | "The disk is full. Free some space, then start this again." (`tests/test_start.py`). |
| The folder is updated while its copy runs, and Today or Pipeline is opened | "…run: python -m calder_abm.pipeline", or the list was built again by the old program. | Such a copy builds nothing; its pages read the list in place and the bar says what to do (`tests/test_server_which_copy.py`). |
| A settings sentence in the unzipped folder, which is not a clone | It ended "(git checkout config/….yaml)"; on a Mac without the developer tools, typing git opens an install box. | "unzip the file you were sent again and copy config/today.yaml from it into this folder, or take it from the shared copy" (`tests/test_settings_files.py`, `tests/test_dist_whole.py`). |
| The service is stopped while a week is added | A hidden work folder of 1 to 16 MB stayed under `supplied/_book/` until Start again. | Removed at the next start; a build another program is doing is never touched (`tests/test_launch_window.py`). |
| The six demo steps with the keyboard only | 213 presses; after "Take every added file off the list" the focus fell to the page's body and "Yes, take them all off" was 94 Tabs away; `j` and `k` did nothing; results were not said. | 94 presses; the question takes the focus and is said; each main press keeps the focus and says its result (`tests/browser/keys.py`, 11 cases). |
| "Single keys" is switched off | It could not be switched on again. | `?` always opens the keys card, and "Keys" stands in the foot of every page (`keys.py` a3). |
| "Add to the list" pressed twice in one instant | Two requests; the file was stored twice. | Once (`tests/browser/hard.py`, case 3). A double-click on Prepare the call, Ask AI or Write back no longer closes it again (case 1). |
| A covering colleague opens the handover page, or the tab "Way of working" | The page was a placeholder that nothing linked to; the tab opened an empty panel. | Both are drawn; Today and the cover bar lead to the page (`tests/test_handover.py`, `tests/test_daniel_week.py`, `tests/browser/pages.py`). |
| The owner's own question to the search: "What was the last deal's contract?" | Two proposals came first; the last signed agreement was third. | The last signed agreement is first, with its kind and day; a person's own notes and the notes written back are found (`tests/test_search_questions.py`, `tests/browser/search.py`). |
| "Speak the note" at 1280 by 720 | The first press changed nothing in view. | The sentence stands above the button, and the whole form stays in view, "Save the note" included (`tests/browser/voice.py`). |
| A table that scrolls sideways (Overview once the weeks are added, Marketing, the spend tab) | No key reached it. | A named Tab stop that the arrows scroll, only while it scrolls (`pages.py --management`, `tests/test_daniel_week.py`). |
| The handover page opened first after an add | 3.6 s for the service; every other page about 0.5 s. | 1.4 to 1.8 s: the forecast reads the list once for many dates. The page is the same letter for letter, and nothing the forecast says changed (`tests/test_forecast.py`). |
| An invitation on a day after the review date | It proposed a day already past. | The next working day after the later of the review date and the date on the computer (`tests/test_contact_actions.py`). |
| A step by phone ("One revival call") with only an email button | No word why. | "No phone number is on file, so there is no call button." No export the tool reads holds a phone number. |

### What rests on one thing since November 28, 2026

| The one thing | What happens when it breaks | How it is held |
|---|---|---|
| `access.may_open`, asked by the Ask AI box (`ask_ai.saved_hint`) and by Write back's delete | Names of another leader's companies show in the box; a delete tells that a note exists. | `tests/test_roles.py`, `tests/test_write_back.py` |
| `partners.plain` | A tag, a table sign or a formula from a file goes into the sheet to download. | `tests/test_partners.py` |
| `ADDRESS` in `dashboard/views/contact.py` | A line break hidden in an address reaches a mail or calendar program. | `tests/test_contact_actions.py` |
| `tidy._names` | A person's name is sent to the model as typed. | `tests/test_my_notes.py` |
| Whose notes the search reads (`own_notes` in `dashboard/views/search.py`) | Another leader's own note is found. | `tests/test_search_questions.py` asks as each other leader, as management and as a colleague who covers |
| The search's live region in Find a company (`web/src/ui/FindCompany.tsx`: inside the box, always drawn) | "Nothing found" is not read out. | `tests/browser/search.py` |
| The focus on a record opened from the search (`History` in `web/src/Proof.tsx`) | The focus falls back to the page. | `tests/browser/search.py` |
| `tests/browser/keys.py` finds things by their names ("Add the data package", "Open <company>", "Skip to the list", "Keys") | A renamed button fails the case, not the page. | Change the name in the script with the page. |
| The width under which Today's side panel is a sheet, written twice: `SHEET` in `web/src/Monday.tsx` and `@media (max-width: 1040px)` in `web/src/styles.css` | Changed in one place only, the closed sheet keeps Tab stops under the window. | `keys.py` a10. Change both. |
| `web/src/ui/focus.ts` looks for a lost focus three times (at once, after 0 ms, after 250 ms) | A result drawn later than that does not take the focus. | `keys.py` a4 |
| The call sheet's height comes by a message from its frame (`call_sheet.framed`) | The frame keeps 1180 px and the sheet scrolls inside it, as before. | `pages.py --only sheet`, `tests/test_call_sheet.py` |
| Pipeline's column tracks are written for 10, 11 and 12 columns (`web/src/styles/pipeline.css`) | A thirteenth column falls back to the old tracks, and the Next step wraps. | `tests/test_daniel_week.py` |
| My notes is moved in the page at 900 px, the same number in `MyNotes.tsx` and `my-notes.css` | The box is drawn in one place and read in another. | `tests/test_daniel_week.py`; `pages.py --only notes` at 390 by 844 |
| The greeting is the first line of an email's draft | A template with no greeting line keeps the old first line when the person in "To" changes. | `tests/test_contact_actions.py` |
| `forecast._records` keeps the list's records by the connection, the file's time and size, and the connection's count of changes | A list changed in a way none of these shows is read as it was while that connection is open (a request opens its own). | `tests/test_forecast.py`: a row written by the same connection, and by another, is read at once |
| A name on the handover page is scrolled to by the router (`ScrollRestoration` in `App.tsx`) | A press on a name changes the address and scrolls nowhere. | `pages.py --only handover` presses the last name at three sizes |
| The form the voice note stands in is found with `closest("form")` | In a place with no form, only the sentence and its button are brought into view. | `tests/browser/voice.py` |
| `calder_abm/settings_shape.json` must fit the settings files | A key added at the top of a settings file on purpose stops the start until `python -m calder_abm.check_settings --write-shape` is run and the json committed. | `tests/test_settings_files.py` |
| **Fixed on November 28 (9d7f8ad).** The build took the last data set in the list's order for the newest add (`dashboard/book.py`, `rebuild`), and the set of the notes written here (`written-notes`) is always last | Once a note was written back, an add said nothing of the review date it moved, and Today's line under the dates was empty (Week 2 of the demo, after the note on Hart & Voss Logistics). The newest add is now the last set that is not the notes'. | `tests/test_demo_script_react.py` and the seven dates of `tests/test_demo_on_the_day.py` (they failed on `c630914` and pass now). |
| A key removed from the new parts of `config/today.yaml` (`labels`, `start_again`, `partners_words`) or `result_words` in `config/write_back.yaml` | The check before a start does not notice it (seen with `start_again` taken out of a copy: "Settings: all read."). Only the page that reads the key says so, in one sentence that names the file and the key. | Not held before the start. |
| `my_notes._today` opens the list for its last review date each time a note of one's own is added or edited | When the list cannot be read, the note is dated by the computer and nothing is said. | `tests/test_my_notes.py` holds the day, not this case |
| `words.asked` tells a question by its question mark | An unknown written without one is listed under "Also not known", with no tick box. | `tests/test_one_word.py` |
| The sentence under Start again names the box "My notes" in its own words | It goes out of step when the title in `config/my_notes.yaml` changes. | `tests/test_my_notes.py` fails then |
| A broken request that uvicorn refuses itself (a `Content-Length` of `abc`) | Its 400 carries none of the six safety headers. It is a fixed sentence of uvicorn's and holds nothing from the list. | Left on purpose: the only setting that reaches it would put each header twice on every other answer. |

### Not tested on November 28

A Mac (the starters ran on Linux, in a closed copy of the network), a real screen reader ("said" means written into the
page's live region, in Chromium), a real microphone, Caps Lock itself, a real CRM export, and a live AI call: none was made.

## Round three, November 27, 2026 (evening): the open single points of failure, fixed

Prithvi: "I want the good UI and the single points of failure to be fixed." Seven builders took one area each (the disk,
the settings, what a note or a file may change, the AI, which copy runs, the waits, starting on any Mac); a browser walk
and two studies (how a leader works, each leader's own log) were built beside them, and everything was joined into one
copy. Each row was broken on purpose before and after its fix, and has a test that fails without it.

### Fixed on November 27, 2026

| Broken on purpose | Before | Now |
|---|---|---|
| A key removed from a settings file (`insufficient_label`; Today's heading "Verify"; Ask's `prompt_version`) | A traceback ending `KeyError: 'insufficient_label'`, the file not named; a page said "Something went wrong". | One sentence names the file, the key and how to put it back (`git checkout config/<file>.yaml`); only the page that needs the key says it. |
| A value written wrongly (`windows: [30 330]`, `"11/11/2026"`, `45 days`) | A traceback of 26 to 30 lines. | One sentence names the file, the place and what belongs there. A day without quotes is the same day. |
| A heading or a value removed from `config/source_mappings.yaml` | Silent: Week 1 read the same, and Nimblepath Software's move was gone. | `start.sh` stops before the list is built and names the key and the data package that needs it (`python -m calder_abm.check_settings`). |
| Week 2 missing; a second download "Week 1 (1)"; a stray CSV; the folder's name mistyped | Week 3 offered with no word; "Week 1 (1)" offered first; the CSV offered; the package gone. | Only the five weeks named in `config/today.yaml` are offered; what does not agree is one calm sentence in the box and in the window, and the week goes on. |
| A wrong id in `sign_in.offer`, a wrong role or page, a name typed wrongly in `config/roles.yaml` | All seven people offered; "This role has no pages."; an empty Today. | The start stops and names the setting; a leader who owns no company is a line in the window. |
| The disk fills up while a data package is added | "[Errno 28] … Nothing from it was stored." (untrue), then every page, Today included, said "Something went wrong", so Start again could not be reached. | "The disk is full, so the file could not be added. Free some space (empty the Trash), then add it again." Nothing of the add stays; every page opens on the list from before. |
| The disk fills up while a note is saved | The notes file was cut, or the note stayed in the file but not on the list; "Something went wrong". | "The disk is full, so the note could not be saved. …"; the notes are byte for byte as before. |
| The notes file opened and saved in Excel | Every company page: "Something went wrong". A cut or emptied file lost notes at the next Save, in silence. | A byte-order mark is harmless. Any other damage: one sentence on the company's page names the file; Save is refused; nothing is written over. |
| The project folder cannot be written (memory stick, disk image) | "[Errno 13] Permission denied …" or "Something went wrong" at the first add, Save or Start again. | "The folder … cannot be written, so … Copy the whole folder into your Documents folder, then start the copy." Pages still read. The starter says the same when the list is still to build, and stops (November 28). |
| The list cannot be built at all (a full disk after a stop in an add) | Every page said the sentence alone; Start again, on Today, could not be reached. | Today says the sentence and offers Start again; it takes everything off in a fraction of a second, even on the full disk. |
| A note typed live with a condition after the phrase: "They said yes, if the fee comes down." | Nimblepath Software went from Qualified to Verbal win, 62 to 86 points, and the page said it was read as a verbal yes. | Not counted: "ties a step to a condition, so it was not counted." Questions, doubts, the future, a denial after the phrase and a condition in the next sentence are held back too; 120 typed notes are tested. |
| A file with "ABC Corporation", another firm | Merged into ABC Corp in silence: Verbal win with another firm's CEO. | Still merged (the owner's decision), but said before and after ("'ABC Corporation' in this file will be read as ABC Corp.") and logged for Data health. |
| A file of Daniel's with rows about Tom's company | Added, and nothing said. | Added (rule 26), and said, never named: "2 rows were about companies that are not yours. They were added." While Daniel covers for Tom, Tom's companies count as his, named with their owner. |
| A tired person's export: "410.000", an unquoted comma, a very long note, sizes with "$", non-Latin names, a meetings file short one heading, headings only | Read wrongly or refused for the wrong reason, mostly with no word. | Each is read, or refused with its reason, and the screening offers no add that would fail. |
| The AI provider never answers during Read with AI | Every page waited with it, because the list stayed locked through the call (125 s; a second tab's Today 116.6 s). | The model is asked before the list is locked; the card waits 30 s at most for a note, then says so, and every other page answers meanwhile (0.08 s). |
| Any AI call fails (no internet, a refusal or busy, past 30 s, an answer cut off or failing the check) | The error's name, the provider's text with a web address, or the checker's rule codes on the page. | One plain sentence for the kind: what happened, that nothing more was sent and nothing was saved, that the list is as it was, and what still works. |
| A key on the presenting computer, and no live call wanted | Every button with a cost was there, and a request made by hand sent the record. | `CALDER_AI_LIVE=off` in `.env` (or `CALDER_AI_LIVE=off bash start.sh`): saved answers only, as if no key were there. |
| A test or a private list presses Read with AI | The reading went into the project's `ai_answers/reader.jsonl`. | Beside the data (`CALDER_DATA_DIR`), as Ask's answers. |
| Two copies are open in one browser | Signing in on one signed the other out (one cookie for every port). | Each keeps its own sign-in: the cookie is named for its port (`calder_session_8761`); a sign-out is recorded on any port. |
| Nothing says which copy is on the screen | The sign-in screen and Today were the same, word for word, on two copies. | `copy.line` of `/api/session` says "This copy: <folder> · <version> · started <time>" (the pages must draw it); the window says it at the start. |
| The folder is updated while its copy runs | Old Python served new pages; Prepare the call showed raw JSON; Week 1 was still added. | Every answer says "This copy was updated while it was running. Close its window and start it again."; every change is refused (409); Prepare the call shows that sentence. |
| An older or second copy still runs | The new copy took the next port beside it, and nothing named either. | The starter stops an older copy once this one is ready (a newer one is left running and opened instead); `python -m server.check` names every copy and the one address to use. |
| The copy restarts while a page is open | Prepare the call: "127.0.0.1 refused to connect"; every button "Sign in first." | Every answer, and the call sheet's frame, say "Sign in again: this copy was restarted." |
| Something no route expected goes wrong | "Something went wrong", with nothing to find it by in the window. | One sentence with a mark ("Look there for KDRT, 7:31:05 PM."), the same mark in the window, on Today too beside Start again. |
| A busy disk during an add | About 290 waits for the disk per add (each new database committed statement by statement), 1.2 to 4.4 s at load 4. | One transaction: 18 waits per add; the same tables. |
| A slow laptop (the work of an add) | 2.0 / 1.7 / 2.0 / 2.0 CPU s for Week 1, the note, Week 2, Week 3. | 1.6 / 1.2 / 1.5 / 1.7: the offline page is written when asked for, each name matched once, each sentence built once; every table the same, row for row. |
| A wait of 15 s or more with nothing said | Only the button's words, and no page could ask what was happening. | `GET /api/busy` says what was pressed, the step the build has reached, the seconds, and a sentence after 15 and 40 s (the page shows it when it is rebuilt). |
| Pipeline or For the partners opened during a wait | "Reading the list…" until the build ended. | Answered at once from the whole list as it was, with a line that says so. |
| Two copies on one computer, and the person looks at the older one (the owner's Mac, November 27) | The new copy took 8761 beside the old one on 8760; no window said which copy it was. | The window first says which copy it is; an older copy is stopped, only once this one is ready, and named; the new copy takes 8760. A copy that cannot be stopped is named with its address. |
| Three starters with their own steps | The zip's starter, `start.sh` and `Start dashboard.command` each had their own. | `start.sh` holds every step; `Open Calder Hollis.command` is the zip's `Open the prototype.command`; `Open the earlier dashboard.command` runs `start.sh --old`. None runs git. |
| A new zip over or beside an older copy | Every zip unpacked to "Calder Hollis prototype". | The folder carries the date ("Calder Hollis prototype (November 27)") and `VERSION`; the read-me says the old copy is stopped and the old folder not touched; no starter copies `.env`. |
| The first start with no internet, cut half way, or from a folder that cannot be written | pip's retry warnings, or "Permission denied". | One plain sentence each, then only the installer's ERROR lines, then the older copy that still runs ("It was not touched."). A half-made `.venv` is made again. |
| The Windows starter | Always port 8760, no browser, nothing said which copy. | The same steps and sentences as the Mac's, the first free port, the browser opened. Never run on Windows. |
| A rebuilt page hides a line the presenter points at, or a press of the script is gone | Nothing checked what a person sees. | `python3 tests/browser/walk.py` plays the script in Chromium and names what hides each line; it must be green before a page is done. |
| The browser failures of November 26 come back in a rebuild | Written in seven reports; nothing ran them again. | `python3 tests/browser/hard.py` plays each: no part that passes may fail. |
| The account leader leaves, is ill or is let go, and how he worked was in his head | Nothing on the list said how his sales were worked. | `dashboard/way.py` ("How Daniel works") reads it from the records and the firm's own log, in counts, checked against chance. Since November 28 it is on the handover page (`/handover/<leader>`) and in the tab "Way of working" on a company's page. |
| A comparison with a person's own past reads records from after the date | (new) | Every figure reads only what had happened, arrived and been logged by its date; a cut copy gives the same page, with and without the log. |
| A rule starts reading the firm's own tasks (a reply counted as contact) | (new) | Tasks are their own record type and make no signal; `firm_activity` is filled after every rule; the list built without them is the same in every rule's table. |
| A page lists or counts a task, or a meetings export with an owner column is read as tasks | (new) | Left out of the day-by-day card, the newer-record counts and an added file's review date; a task export needs a heading for the kind of task. |
| Found when everything was joined: the counts of problems, a sign-out, a settings mistake on Today, an empty log | The summary said 299 problems where For the partners said 305; a sign-out on 8761 was not recorded; with something added, a settings mistake on Today became "Something went wrong" with Start again; an empty log read as "0 of 47". | Every count says 305; every port records a sign-out; Today keeps the settings' sentence (and the service's mark, and "updated while running") and offers Start again only where it helps; an empty log is "Not on the record". |

## Checked again on November 26, 2026, for the final presentation

The final is in the second week of December (December 7 to 11, 2026; the day is not fixed yet). The December copy was
checked area by area: a new laptop, other Pythons, other browsers, old copies still running, updating the Mac, the
state of the list, the dates, the AI, the plan of the talk, the projector, mistakes, people, the backups, the
questions, the settings files, all the waiting pull requests together, a slow laptop, every word on the screen, the
difference from the speed-run copy, and the browser's own store. Each area was broken on purpose where that was
possible. The demo plays with the same words on every day from November 28 to December 15, the days of the final included.

### The five that matter most

| The one thing | What happens | What to do |
|---|---|---|
| **The Mac still runs the speed-run copy** (`7585806`) | None of the fixes below are there: a double press of Save stores the note twice, and Start again names other leaders' companies. | Put the December copy on the Mac in a second folder (below), by Monday, November 30, and rehearse on it. Check `git log -1 --oneline` there. |
| **The screen in the room** | At 1280 by 720, or with the browser in a window, the first thing Daniel must do is below the screen. | Mirror the displays at 1920 by 1080, put Chrome in full screen, zoom 110%, display sleep off. |
| **A slow or busy laptop** | Each of the four waits is 3 to 5 s on a quiet Mac, but 17 to 55 s on a busy one: as long as the whole demo. | Plugged in, Low Power Mode off, no video call on the Mac. Time Week 1 before class: over 10 s, use the 2-minute cut. Never press again while it waits. |
| **The browser keeps the old pages** | A tab from before the update, or one the browser reopens by itself, runs the old pages against the new program. Safari was never tested. | Present in Chrome. After the update quit the browser with Cmd+Q and use only the tab the launcher opens. Reload once: Cmd+R in Chrome, Option+Cmd+R in Safari (Shift+Cmd+R in Safari opens Reader). |
| **One wrong answer to a question** | Four facts in the documents were wrong (the $380,000, "14 problems", "12 new clients", what the notes reader sends). | Corrected on November 26. Never type a note or add a file that someone in the audience suggests: a question spoken without its question mark ("legal is reviewing the terms") can read as a statement, and a file with "ABC Corporation" merges into ABC Corp. ("They said yes, if the fee comes down." is now held back as conditional: November 28.) |
| **The notes reader is a word check** | 43 of 69 sentences that state nothing were read as facts ("We are far from a verbal yes.", "Still waiting for a verbal yes.", "They said yes to a second meeting."). | Held back with their reason (November 28; 277 cases typed and spoken in `tests/test_notes_reader_cases.py`). Still a word check: a doubt in words that are not in `config/notes_phrases.yaml` counts as a fact, and a spoken question with no question words reads as a statement. Add the word to the settings and a row to the test. |

### Fixed on November 26, 2026

| Broken on purpose | Before | Now |
|---|---|---|
| The build of the list stopped part-way (window closed, laptop asleep) | An empty list that the starter trusted: "The list has no review date yet." | The stamp is written last, so the starter builds again. |
| A week left half-added in `supplied/` (the program stopped early in an add) | That week was never offered again: a half-added Week 3 made the page offer Week 4, and the verbal yes never came. | The week is offered again, and Start again removes the leftover. |
| An AI provider that never answers | Every page waited as long as the provider kept the line open (120 s tested). | A 30-second limit; then the page says the AI could not be reached. |
| A saved AI answer cut off half way | Every later data package failed. | It counts as an invalid answer and the list is built. |
| A key written twice, or a tab, in a settings file | A silent wrong answer (231 values changed), or a traceback that never named the file. | The window names the file and the line, and the program does not start. |
| A date that cannot be read in `accept_until` or `CALDER_TODAY` | Every page said "Something went wrong" from the first package on. | One sentence at the start, naming the setting. |
| An old copy still on 8760, or a copy stopped a moment ago | The new copy went to 8761, and a quick restart lost the port for a minute; the backup stopped if 8741 was taken. | Ports where something answers are skipped, a just-freed port is used again, and the backup takes the next free port and opens the browser. |
| Apple's Python 3.9, or Python 3.14 or newer | A long pip error and a broken `.venv` reused for ever; 3.14 tried to build pandas for 25 minutes. | The starters use 3.13 or 3.12, say what to install, and make a wrong or half-made `.venv` again. A working one is kept. |
| A key in a new folder without the AI packages | "Read it with AI" was offered and failed. | It is not offered; the page says the one command to run. |
| The backup dashboard's Start again | It named other leaders' companies. | Only Daniel's own, as on the new pages. |
| Windows reads files in its own encoding | The build stopped on a settings file. | The settings are read as UTF-8, and the Windows starter sets `PYTHONUTF8=1`. |
| A slow laptop | A quarter of every wait was spent on AI drafts that could not match, and the only sign of a wait was a faded button. | Those rows are written without that work (Week 1, 2 and 3: 3.3, 2.9, 3.2 s before; 1.9, 2.2, 2.3 s after; the list is the same table by table), and a light passes along the busy button (not for a person who asked for less movement). |
| Two records saying the same thing | "ABC Corp · A verbal yes was recorded on November 27, 2026." was shown twice, at the line the presenter points at in step 5. | Each keeps that sentence and says which kind of record it is: "From a meeting or call.", "From a note." |
| The teammate zip | It had no partner page and no plan of the talk; its read-me sent the reader to an answer that is not saved. | It holds both, the partner page also under a name the first start does not overwrite, and the read-me points to ABC Corp's saved answers. |

### Before class, in this order

1. Restart the Mac. Plug it in; Low Power Mode, notifications and display sleep off.
2. Double-click the launcher of the December folder once. Its window names the address.
3. In the project folder, `.venv/bin/python -m calder_abm.check_settings` must print only "Settings: all read." Anything else: do what its sentence says, then start again. (The starter runs it too, before the list is built.)
4. To keep the key but rule out every live call: add the line `CALDER_AI_LIVE=off` to `.env` and start again. The Ask box then says "Only saved answers show on this computer."
5. In Terminal: `.venv/bin/python -m server.check` must end with "Use http://127.0.0.1:8760." (Or `lsof -nP -iTCP:8741-8779 -sTCP:LISTEN`: one line under its heading line, that address's port.)
6. Quit the browser with Cmd+Q, open the launcher's address, reload once, sign in as Daniel Reyes.
7. "Before class, once" in `docs/demo-daniel.md`: Start again, then Week 1, November 16, 2026 must be offered, and the folder `supplied` in the project folder must be empty in Finder.
8. Add Week 1 and time it, then Start again. Over 10 s: the 2-minute cut.
9. The backup, ready in a second tab: in a second Terminal window, `bash start.sh --old` in the same folder; sign in as Daniel; leave that tab.
10. The screen: mirrored at 1920 by 1080, Chrome in full screen, zoom 110%. The top of Today shows the four counts and the first card.
11. In the menu, one tab only, never Back. Click into the browser before each step, so a slide clicker or an arrow key does not move the date.

### If the live demo fails: the backups, in order

Give each one 30 seconds at most, then take the next.

1. **The backup tab** opened before class: about 5 s, the same list and the same step. Not opened before: 40 to 60 s.
2. **The screenshots**, as hidden slides after the demo slide: about 5 s.
3. **The video**: 15 to 20 s. It was made from the speed-run copy; the pages say the same on the demo's path.
4. **The partner page**, no program needed: 10 to 15 s. The one in the project folder stops on November 11, 2026. After the last rehearsal, with Weeks 1 to 3 on the list, write a copy that holds the three Mondays: `.venv/bin/python -c "from pathlib import Path; from dashboard import book; from calder_abm.partner_view import write_partner_view; write_partner_view(book.current_db(), Path.home() / 'Desktop' / 'Calder Hollis three Mondays.html')"` (about 3 s; it opens on November 30, 2026 with ABC Corp's verbal yes).
5. **The second laptop**: 60 to 120 s. A Mac with Python 3.13, the teammate zip made again from the December copy, opened once at home and once with the Wi-Fi off.

### Updating the presenting Mac

Never update the folder that works today: it is the backup. A pull there is refused (each build rewrites the
committed partner page), and forcing it deletes the Mac's own saved AI answers.

1. Close every Terminal window that runs the prototype, and every tab of it.
2. `cd ~/Documents && git clone --branch december-2 https://github.com/Prithvi-1/calder-hollis-abm.git calder-hollis-abm-dec2`
3. Only to present with the AI: `cp calder-hollis-abm/.env calder-hollis-abm-dec2/.env`. Nothing to install by hand: at step 4 the starter sees the key file and gets the AI packages itself (its window says "A key file (.env) is here. Getting the AI packages, once.").
4. `cd ~/Documents/calder-hollis-abm-dec2 && bash start.sh`. The first start needs the internet and takes a few minutes; then the browser opens.
5. `git log -1 --oneline` names the December copy. Rehearse on this folder from now on.
6. The last change on the Mac is Thursday, December 3, 2026. Nothing is updated the night before.

### Not tested on November 26

The presenting Mac itself, Safari, a Windows computer, the projector in the room, the video and the slides. A live
AI call was not made.

## Checked on November 21, 2026, for the speed run

Checked on November 21, 2026, for the speed run on Tuesday, November 24, 2026. A single point of failure is one thing
that stops everything when it breaks. Each one below was broken on purpose where that was possible, and the line
says what happened. "Tested" means it was really done, with the real program, on the date of the speed run.

### What was broken on purpose, and what happened

| The one thing | What happens when it breaks | The way around | Tested |
|---|---|---|---|
| **The date.** The other tests fix the computer's date at November 14. On November 24 the days of Week 1 and Week 2 have passed and Week 3 to Week 5 have not. | Nothing: the script plays the same. | None needed. | Yes. The whole script on November 21, 22, 23, 24 and 25 on the new pages, and on November 24 on the earlier dashboard. |
| **The internet.** | Nothing on the pages: the typefaces and every file come with the tool, and no page asks another computer for anything. Only a new AI question and **Speak the note** need it (the browser turns speech into text with its maker's speech service; November 28). | The offered questions have saved answers; type the note instead of speaking it (`CALDER_VOICE=off` in `.env` takes the button away). Say: "The AI and the voice note are the only parts that need the internet." | Yes. No outside address is in the built pages, the call sheet or the partner page. |
| **The AI key.** | A new question cannot be sent. The offered question on South Line Bank after Week 2 still answers, from the saved answer. | Use the offered questions. | Yes, with the list built both ways: with the saved answers and plainly. |
| **The program behind the pages stops between two steps.** | The page says "The prototype is not answering" and how to start it again. After the restart the sign-in is asked again; the list is where it was. | Double-click the launcher, sign in, go on. | Yes. Stopped after Week 2: Week 3 was still offered, the saved answer still came, Week 3 then moved ABC Corp to Verbal win. |
| **The program stops while a package is being added.** | The package is on the list after the restart, and every page is the same as in a run that was never stopped. | Start it again, sign in, go on from the step after the package. | Yes. Stopped 0.2, 0.8, 1.6, 2.4 and 3.0 seconds into adding Week 3. |
| **The button is pressed twice.** | The package is added once. The second press is refused. | None needed. | Yes. |
| **Two copies are open on the same list.** | Both work. A package added in one is on the list in the other. | Close one. | Yes. |
| **The list file is damaged or deleted.** | The starter notices, builds the list again in a few seconds, and the added weeks are still there. | Start it again. | Yes: cut in half, deleted, replaced by nonsense; the same for the list that holds the added weeks. |
| **Another program uses port 8760.** | The starter takes the next free port up to 8779 and opens the browser there. | Read the address in the starter's window. | Yes: with 8760 taken, the starter chose 8761. |
| **The pages do not open at all.** | The earlier dashboard is the backup: `bash start.sh --old`, at http://127.0.0.1:8741. | Then `Calder-Hollis-Partner-View.html`, which needs no program. | Yes: the earlier dashboard plays the whole script on November 24. |

### Two faults this check found, both fixed

1. **The sentence for a stopped program named the wrong command.** It said to run `python -m server`, which is not how
   the prototype is started and does not work on a computer where Python is only inside the project folder. It now
   says: double-click the starter you opened it with, or run `bash start.sh`; then reload and sign in; nothing that
   was added is lost.
2. **After a restart, a button on a page that was already open only answered "Sign in first."** The page stayed, and
   every button on it failed until someone thought of reloading. Now the first button pressed brings the sign-in
   screen back.

### What no program can fix: have these ready before class

| The one thing | The way around |
|---|---|
| **The one laptop.** | A second laptop with the teammate's zip, opened once at home (the first start needs the internet and Python 3.12 or newer). The starter for Windows has not been tried on a Windows computer: try it before the day. |
| **The one presenter.** | A teammate who has played `docs/demo-daniel.md` once, with the start-to-finish video as a guide. |
| **Files left on the list from a rehearsal.** | "Before class, once" in `docs/demo-daniel.md`: Start again, then check that Week 1, November 16, 2026 is offered. |
| **Everything fails.** | The demo video. It needs only a player. |
| **The one copy of the tool.** | Keep two: the presenting laptop, and the zip on a second laptop or a memory stick. |

### Not tested here

- The presenting laptop itself: this check ran on another computer, with the same files and the date set to November 24.
- A live AI call. None was made.
- The projector, the room's network, and the laptop's battery.
