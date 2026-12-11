"""Server-side authentication and authorization for Streamlit admin actions."""
import os
import re
import threading
import time
from collections import OrderedDict
from secrets import token_urlsafe

import bcrypt

from .dataset import DatasetError, ID, Record, csv_bytes
from .rate import RateLimiter

SESSION_TTL = 30 * 60
HASH = re.compile(rb"\$2[by]\$1[012345]\$[./A-Za-z0-9]{53}")


class Admin:
    def __init__(self, versions, clock=time.monotonic):
        self.versions = versions
        self.clock = clock
        value = os.environ.get("GRIPHENS_ADMIN_HASH", "").encode()
        self.password_hash = value if HASH.fullmatch(value) else b""
        self.sessions = OrderedDict()
        self.lock = threading.Lock()
        self.hash_slots = threading.BoundedSemaphore(2)
        self.logins = RateLimiter(per_session=5, total=20, window=300, clock=clock)

    @property
    def configured(self):
        return bool(self.password_hash)

    def login(self, client, password):
        wait = self.logins.allow(client)
        if wait:
            self.versions.event("login_limited")
            return "", wait
        value = password.encode()
        if not self.hash_slots.acquire(blocking=False):
            self.versions.event("login_limited")
            return "", 2
        try:
            valid = bool(self.password_hash and 0 < len(value) <= 72
                         and bcrypt.checkpw(value, self.password_hash))
        finally:
            self.hash_slots.release()
        if not valid:
            self.versions.event("login_denied")
            return "", 0
        token = token_urlsafe(32)
        with self.lock:
            now = self.clock()
            for key, (_, expires) in list(self.sessions.items()):
                if expires <= now:
                    del self.sessions[key]
            self.sessions[token] = (client, now + SESSION_TTL)
            if len(self.sessions) > 100:
                self.sessions.popitem(last=False)
        self.versions.event("login_success")
        return token, 0

    def authorized(self, client, token):
        if not isinstance(token, str) or len(token) != 43:
            return False
        with self.lock:
            stored = self.sessions.get(token)
            return bool(stored and stored[0] == client and stored[1] > self.clock())

    def require(self, client, token):
        if not self.authorized(client, token):
            raise PermissionError("Admin authentication required.")

    def logout(self, client, token):
        self.require(client, token)
        with self.lock:
            self.sessions.pop(token, None)
        self.versions.event("logout")

    def edit(self, client, token, index, values, *, add):
        self.require(client, token)
        key = values["id"]
        if not ID.fullmatch(key):
            raise DatasetError("Record ID is invalid.")
        found = index.by_id.get(key)
        if (add and found) or (not add and not found):
            raise DatasetError("The selected record ID is unavailable for this action.")
        updated = Record(**values)
        records = [updated if record.id == key else record for record in index.records]
        if add:
            records.append(updated)
        return self.versions.replace(csv_bytes(records), index.dataset.checksum, origin="Admin organizer edit",
                                     action="add_record" if add else "edit_record")

    def preview(self, client, token, raw):
        self.require(client, token)
        return self.versions.preview(raw)

    def upload(self, client, token, raw, expected):
        self.require(client, token)
        return self.versions.replace(raw, expected)

    def rollback(self, client, token, checksum, expected):
        self.require(client, token)
        return self.versions.rollback(checksum, expected)

    def reindex(self, client, token, expected):
        self.require(client, token)
        self.versions.reindex(expected)

    def monitoring(self, client, token, checksum):
        self.require(client, token)
        return (self.versions.history(), self.versions.audit(),
                self.versions.events(), self.versions.metrics(checksum))
