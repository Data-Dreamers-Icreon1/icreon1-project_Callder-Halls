"""A short check of a running copy, with Python's own library only (no package to install):

    python3 docker/smoke.py [http://127.0.0.1:8760]

It does what a person does first: signs in as Daniel Reyes (the demonstration's passcode), opens the existing data
and counts his 30 companies, starts a new folder and sees that it is empty, and goes back to the existing data.
It prints one line for each step and ends with status 1 at the first one that is not as expected. The check on
GitHub (.github/workflows/docker.yml) runs it against the container that `docker compose up --build` starts, so
"download the project, start it with Docker, and it runs" is tried on a clean computer at every change."""

from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8760").rstrip("/")
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(CookieJar()))


def call(path: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, headers={"X-Calder": "1", "Content-Type": "application/json"})
    try:
        with OPENER.open(request, timeout=120) as answer:
            return answer.status, json.loads(answer.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as error:
        text = error.read().decode("utf-8", "replace")
        try:
            return error.code, json.loads(text)
        except ValueError:
            return error.code, {"problem": text[:200]}


def expect(what: str, ok: bool, seen: object) -> None:
    print(f"{'ok  ' if ok else 'FAIL'} {what}: {seen}")
    if not ok:
        raise SystemExit(1)


def main() -> None:
    status, health = call("/api/health")
    expect("the service answers", status == 200, status)
    # the page itself, and the script it names (a page whose script is missing would be blank)
    with OPENER.open(BASE + "/", timeout=60) as answer:
        page = answer.read().decode("utf-8", "replace")
    named = re.search(r'src="(/assets/[^"]+\.js)"', page)
    expect("the page is served", answer.status == 200 and bool(named), named.group(1) if named else page[:80])
    with OPENER.open(BASE + named.group(1), timeout=60) as answer:
        expect("its script is there", answer.status == 200 and len(answer.read()) > 10000, named.group(1))
    status, session = call("/api/session", {"person": "daniel", "passcode": "daniel-2026"})
    expect("Daniel Reyes signs in", status == 200 and session.get("person", {}).get("name") == "Daniel Reyes", status)
    expect("the page asks which data to work on", session.get("folder", {}).get("ask") is True, session.get("folder", {}).get("name"))
    status, pipeline = call("/api/pipeline")
    expect("the existing data shows his 30 companies", status == 200 and len(pipeline.get("rows", [])) == 30, f"{len(pipeline.get('rows', []))} companies")
    status, today = call("/api/monday")
    expect("Today has his briefing", status == 200 and "30 companies are yours" in today["weeks"][-1].get("sentence", ""), today["weeks"][-1].get("sentence", "")[:80])
    status, learned = call("/api/accounts/ACC-001/trained")
    expect("the Trained model answers for ABC Corp", status == 200 and [figure.get("n") for figure in learned.get("test", [])] == [73, 68], learned.get("test") or learned.get("problem", "")[:80])
    status, made = call("/api/folders", {"name": "Smoke check"})
    expect("a new folder starts", status == 200 and made.get("folder", {}).get("name") == "Smoke check", status)
    status, empty = call("/api/pipeline")
    expect("the new folder is empty", status == 409, empty.get("problem", "")[:80])
    status, back = call("/api/folder", {"key": ""})
    status, pipeline = call("/api/pipeline")
    expect("the existing data is as it was", status == 200 and len(pipeline.get("rows", [])) == 30, f"{len(pipeline.get('rows', []))} companies")
    print("The copy runs.")


if __name__ == "__main__":
    main()
