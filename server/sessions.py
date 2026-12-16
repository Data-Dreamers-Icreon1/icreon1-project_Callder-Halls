"""Who is signed in. A prototype sign-in, as in the Streamlit dashboard: it is not real security.

A person who signs in gets a random token, kept in this process only and handed to the browser as a cookie the
page's own script cannot read. Restarting the service signs everyone out. Nothing is written to disk.
"""

from __future__ import annotations

import secrets
import threading

from dashboard import access


class Sessions:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._open: dict[str, str] = {}
        self._closed: set[str] = set()  # tokens this copy handed out and closed since (a sign-out)
        # which data each sign-in works on (dashboard/folders.py): no entry until the person has chosen, "" for the
        # existing data, else the key of one of their own folders
        self._folder: dict[str, str] = {}

    def open(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._open[token] = user_id
        return token

    def who(self, token: str | None) -> dict | None:
        """The person signed in with this token, while the sign-in screen still offers them; else None."""
        if not token:
            return None
        with self._lock:
            user_id = self._open.get(token)
        if user_id is None or user_id not in {user["id"] for user in access.offered()}:
            return None
        return access.find(user_id)

    def close(self, token: str | None) -> None:
        if token:
            with self._lock:
                self._folder.pop(token, None)
                if self._open.pop(token, None) is not None:
                    self._closed.add(token)

    def choose(self, token: str | None, key: str) -> None:
        """The person chose which data to work on: "" the existing data, else the key of one of their folders."""
        with self._lock:
            if token in self._open:
                self._folder[token] = key

    def folder(self, token: str | None) -> str | None:
        """The key chosen on this sign-in ("" for the existing data), or None while nothing was chosen yet."""
        with self._lock:
            return self._folder.get(token) if token else None

    def seen(self, token: str | None) -> bool:
        """Whether this copy handed out this token, open or closed since. A browser that sends one it did not hand
        out signed in before the copy was started again."""
        with self._lock:
            return bool(token) and (token in self._open or token in self._closed)

    def count(self) -> int:
        with self._lock:
            return len(self._open)
