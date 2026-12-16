# Calder Hollis prototype: read me first

This folder is the prototype. It runs on your own computer. All the data in it is made up for the demonstration.

## What it is

Calder Hollis is a fictional consulting firm with a new service. The prototype reads the firm's exports (meetings, proposals, notes, deals, client messages) and tells an account leader, for each of his companies: who to call, what to do next, why, and what is still not known.

We show it from one seat: **Daniel Reyes**, an account leader with 30 companies.

## How to open it, on a Mac

You need **Python 3.13** (or 3.12; not 3.14 or newer), free from https://www.python.org/downloads/macos/ (take the newest Python 3.13 installer, not the big button), and the internet the first time only.

1. **Unzip** the file you were sent: double-click it. You get a folder named with the date of this copy, for example **Calder Hollis prototype (November 27)**.
2. **Double-click Open the prototype.command** in that folder. The first line of the window says which copy this is.
3. **The first time, it sets itself up**: a minute or two, with the internet. The window says every ten seconds that it is still working.
4. **The old copy is stopped for you.** If an older copy of the prototype is running, the window names it and stops it, so only this one runs. Your old folder is not touched.
5. **The prototype opens in your browser.** The window names its address, usually http://127.0.0.1:8760. Leave the window open while you use it; close it to stop.

- If the Mac says the file cannot be opened because it was downloaded: open **System Settings > Privacy & Security**, scroll down, and press **Open Anyway**. Or open the Terminal app, type `bash ` (with a space after it), drag the file into the Terminal window, and press Enter.
- If a newer copy is already running, this one does not start: the window says so, and the browser opens the newer one.
- A starter of your own from an earlier copy opens that earlier copy (and may stop this one). Use this folder's **Open the prototype.command** from now on.
- **If it will not start**, the window says why in one sentence. With no internet the first time, it says: "The packages could not be downloaded. The first start needs the internet: connect to the internet, then start this again." Connect, then double-click again; it goes on where it stopped.

**On Windows:** first right-click the zip and choose **Extract All** (a starter run from inside the zip cannot find its files). Then double-click **Open the prototype (Windows).bat** in the new folder. The browser opens by itself; the window names the address. This starter has not been tried on a Windows computer.

**If nothing starts:** use the demo video in `materials/`, or run it with Docker (below).

## With Docker instead

If you have **Docker Desktop**, you need no Python. Open Docker Desktop, then double-click **Open with Docker.command** in this folder (on Windows: **Open with Docker (Windows).bat**; it has not been tried on a Windows computer). The first time takes a few minutes and needs the internet. The pages open in your browser by themselves, at http://127.0.0.1:8760. To stop it, close that window. Next time, double-click the same file, or press Start on `calder-hollis` in Docker Desktop.

The same with one command, in a terminal in this folder:

    docker compose up --build

To stop that, press Ctrl+C in the window, or type `docker compose down`. What you add and write is kept for the next start. `docs/docker.md` says more. Use one way at a time: the starter above, or Docker.

## What to do, in five minutes

1. Sign in as **Daniel Reyes**, passcode `daniel-2026`. The page asks which data to work on: press **Open** under **The existing data**. You land on **Today**, his first page of the week. The row of marks under the greeting is his 30 companies, one mark each: the coloured ones need him this week, and pointing at a mark names the company.
2. At the top of the Today page, **This week's data package** shows **Week 1, November 16, 2026**. Press **Add the data package**. The page is built again as of that Monday, and the card "What changed, day by day" lists the records that arrived. (The five packages are the files in the folder `Data packages`, one for each week.)
3. Under **Verify**, open **Hart & Voss Logistics**. It went quiet. Press **Write back what happened**, type a note and press **Save the note**. The page says what the note changed.
4. Go back to **Today** (the menu at the top) and add the package of **Week 2**, then **Week 3**, the same way. South Line Bank moves to Proposal. ABC Corp gives a verbal yes. Week 4 and Week 5 are there for more.
5. Open **ABC Corp**, press **Ask AI** and press the question under the box. An answer appears. (After Week 3 the saved answers are ABC Corp's; South Line Bank's fits the list after Week 2.) Press a number beside a sentence to see the record behind it, and press one of the questions under **Ask next**.
6. In the menu at the top, choose **For the partners**. This is the page Daniel opens when a partner asks "is the money working?". Choose a period, and press a count: the companies behind it open in a box.

The full script for the live demo, with what to say at each step, is in `docs/demo-daniel.md`. A plain-words guide with likely questions and one-sentence answers is in `docs/explaining-the-prototype.md`.

## A file in another format

On the Today page, in **Add new data**, press **Choose files** and pick the two files in the folder `Data packages/Other formats`. Before anything is added, the page says what it can read. One file is an export with other names for its columns: it is read. The other is a sheet made by hand: it is not read, and the page says so. With a key (see below), the page offers **Ask AI how to read it**: the AI sees the headings only, never the data, and you say yes or no to what it proposes. Without a key, **Add to the list** adds only the file the tool can read.

## Your own data, in its own folder

After the sign-in, **A new folder** starts an empty copy of the same pages: name it and press **Start the folder**. On its Today page, press **Choose files** and add your own exports (a company list and a deals file are enough). That folder then shows only your data. The name in the top bar takes you back to the choice, so the existing data and your folder stay side by side. Before anything is added, the page says what it can read and what it cannot.

## To start again

At the foot of the Today page, open **Start again**, press **Take every added file off the list**, then **Yes, take them all off**.

What you add and write on the pages is recorded: one row for each thing you do, with the date and time. Starting again does not remove those rows. Under **Start again**, **Record of what was done** gives you your own rows as a file (**Download (CSV)** or **Download (Excel)**). The record is the file `record/what-was-done.csv` in this folder; no passcode and no key is in it.

## The AI, and what it needs

- **Saved answers come with this folder** for the four offered questions on three companies: Hart & Voss Logistics after Week 1 (before you write a note on it), South Line Bank after Week 2, and ABC Corp after Week 3. They need no key and no internet, and under **Sources** the page says "A saved answer". The AI wrote them and code checked them.
- **Any other question** is new: one you type yourself, a question on another company, or a question about a record you changed. The AI has to answer it, and that needs a key and the internet. This folder has no key, and no starter ever copies one. To add one, put a file named `.env` in this folder with one line in it, `GEMINI_API_KEY=` followed by the key, then close the small window and open the prototype again. The page then offers a button with the cost on it (about $0.004 a question); nothing is sent before you press it.
- **Your old folder's key**, if it has one, you may copy yourself: in Finder, open the old folder and press **Cmd+Shift+.** (the full stop) to show hidden files. Copy the file `.env`, paste it into this folder, and press **Cmd+Shift+.** again. Then open the prototype again.
- **When the records change, the AI answers again.** A saved answer is used only for exactly the same record. After new data, the page says the records changed and, with a key, offers **Answer again from the new records**.
- **Speak the note** needs the internet too. It is the button beside the note box in **Write back what happened**: your browser turns your speech into text with its maker's speech service, over the internet. With no internet, type the note. To take the button away, put the line `CALDER_VOICE=off` in the file `.env` in this folder and open the prototype again.
- Everything else works with no AI and no internet.

## Good to know

- **One forecast, on a company's page.** The tool counts what happened. Only the button **Forecast**, beside **Write back** at the top of a company's page, gives the chance that a company signs, learned from past sales: it says it can be wrong, and it decides nothing. The button **Trained model** beside it is not a forecast: it shows which parts of the attention points went with a signing in the list's own history, and decides nothing either.
- **The data is synthetic.** The companies, the people and the records were made up to fit a planted story.
- **The sign-in is for the demonstration.** It is not real security.
