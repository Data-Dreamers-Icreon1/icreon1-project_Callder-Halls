"""Start the service: python -m server [--port 8760]. Close the window (or press Ctrl-C) to stop it.

In a container (Dockerfile, December 3, 2026) the service listens on every address inside the container, with
--host 0.0.0.0, and the container's port is published on the computer's own address only (127.0.0.1:8760). The pages
still answer only to an address of this computer (server/app.py, HOSTS), so nothing else on the network can open them."""

from __future__ import annotations

import argparse
from contextlib import contextmanager

NEEDS = "This needs the packages in requirements.txt. From the project folder run: .venv/bin/pip install -r requirements.txt"


# Where the service listens. 0.0.0.0 is for a container only (see the Dockerfile): its port is then published on
# 127.0.0.1, and the pages still refuse an address that is not this computer's.
HOSTS = ("127.0.0.1", "0.0.0.0")
STOPPED = 143  # the status of a program ended by the stop signal (128 + 15), which the starters read as "stopped"


@contextmanager
def quiet_window():
    """Two things that spoilt the window (found by the launch tester on November 28, 2026). The build's own lines
    ("Building book database from ...", two or three for every week added) scrolled the address out of sight: the
    service's builds do not print them, and the page says what is being built. And when another starter stops this
    copy, the shell wrote "Terminated" alone on a line: the copy now ends by itself with the same status, in silence;
    the starter's own line follows ("The prototype has stopped..."). Both hold only while the service runs."""
    import os
    import signal

    def stopped(*_signal) -> None:
        raise SystemExit(STOPPED)

    quiet_before = os.environ.get("CALDER_QUIET_BUILD")
    os.environ["CALDER_QUIET_BUILD"] = "1"
    try:
        handler_before = signal.signal(signal.SIGTERM, stopped)  # uvicorn finishes its answers first, then hands the signal back to this
    except (ValueError, OSError, AttributeError):  # not the main thread, or a system without the signal
        handler_before = None
    try:
        yield
    finally:
        if quiet_before is None:
            os.environ.pop("CALDER_QUIET_BUILD", None)
        else:
            os.environ["CALDER_QUIET_BUILD"] = quiet_before
        if handler_before is not None:
            signal.signal(signal.SIGTERM, handler_before)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m server", description="The Calder Hollis prototype, with React pages.")
    parser.add_argument("--port", type=int, default=8760, help="the port on this computer (default 8760)")
    parser.add_argument("--host", choices=HOSTS, default=HOSTS[0], help="the address to listen on: 127.0.0.1 (default), or 0.0.0.0 inside a container whose port is published on 127.0.0.1 only")
    args = parser.parse_args(argv)
    try:
        import uvicorn

        from server import site
        from server.app import create_app
    except ModuleNotFoundError as exc:
        print(f"{NEEDS} ({exc.name} is missing.)")
        return 1
    from calder_abm.config_loader import SettingsError, load_all

    from dashboard import access
    from dashboard.book import BookError, latest_day

    try:
        load_all()  # a mistake in a settings file is named here, in the window, before any page is offered
        latest_day()  # and a date that cannot be read (accept_until, CALDER_TODAY), before the first package is added
        access.covers()  # a cover in config/roles.yaml that cannot be used: said here, and the service does not start
    except (SettingsError, BookError, access.CoverError) as exc:
        print(exc)
        return 1
    from calder_abm.check_settings import problems

    stops, notes = problems()  # every settings file checked before any page: a setting that matches nothing, in words
    for line in stops or notes:  # the stops alone when there are any: the one thing to do first
        print(line)
    if stops:
        return 1
    said = site.problem()
    if said in (site.NOT_BUILT, site.NOT_WHOLE):  # no page could be drawn: say why here, not with a blank page
        print(said)
        return 1
    if said:
        print(said)
    # Another copy of the pages on another port: the browser may show that one (found November 27, 2026: an old copy
    # ran on 8760 for three days, and the new one on 8761 was never looked at). This only says so; it stops nothing.
    from server import check

    try:
        for line in check.others(args.port):
            print(line)
    except Exception:  # the look is a help, never a reason not to start
        pass
    from dashboard import book

    book.clear_left_work()  # what a build left behind when its program was killed part-way
    app = create_app(watch=True)  # it says when its folder changes under it
    print(f"{app.state.copy.line()}  (http://127.0.0.1:{args.port})")
    print(f"Calder Hollis: http://127.0.0.1:{args.port}  (on this computer only; close this window to stop)")
    with quiet_window():
        uvicorn.run(app, host=args.host, port=args.port, log_level="warning", access_log=False, proxy_headers=False, server_header=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
