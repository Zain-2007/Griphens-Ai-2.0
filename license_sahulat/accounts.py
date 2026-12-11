"""SQLite accounts, expiring sessions and owner-scoped chat history."""
import hashlib
import json
import re
import time
from secrets import token_urlsafe

from .security import mask

EMAIL = re.compile(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+")
SESSION_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
SESSION_SECONDS = 8 * 60 * 60
ADMIN_SECONDS = 30 * 60


def digest(value):
    return hashlib.sha256(value.encode("ascii")).hexdigest()


class Accounts:
    def __init__(self, connect):
        self.connect = connect
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS accounts (
                  id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
                  password_hash BLOB NOT NULL, role TEXT NOT NULL CHECK(role IN ('USER','ADMIN')),
                  enabled INTEGER NOT NULL DEFAULT 1,
                  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS sessions (
                  digest TEXT PRIMARY KEY, owner TEXT, expires INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS sessions_owner ON sessions(owner);
                CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions(expires);
                CREATE TABLE IF NOT EXISTS conversations (
                  id TEXT PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL DEFAULT 'New conversation',
                  topic TEXT NOT NULL DEFAULT '', version TEXT NOT NULL DEFAULT '',
                  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS conversations_owner ON conversations(owner);
                CREATE TABLE IF NOT EXISTS messages (
                  id INTEGER PRIMARY KEY, conversation TEXT NOT NULL, prompt TEXT NOT NULL,
                  reply TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS messages_conversation ON messages(conversation,id);
                CREATE TABLE IF NOT EXISTS counters (
                  name TEXT PRIMARY KEY, count INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS account_audit (
                  id INTEGER PRIMARY KEY, action TEXT NOT NULL,
                  occurred_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)

    def seed_admin(self, email, password_hash):
        if not password_hash:
            return
        if not EMAIL.fullmatch(email):
            raise ValueError("Invalid administrator email configuration.")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT role,password_hash FROM accounts WHERE email=?", (email,)).fetchone()
            if existing is None:
                db.execute("INSERT INTO accounts(id,name,email,password_hash,role) VALUES(?,?,?,?,?)",
                           (token_urlsafe(18), "Administrator", email, password_hash, "ADMIN"))
            elif existing[0] != "ADMIN":
                raise RuntimeError("Administrator email is already assigned to a USER account.")
            elif existing[1] != password_hash:
                db.execute("DELETE FROM sessions WHERE owner IN (SELECT id FROM accounts WHERE email=?)", (email,))
                db.execute("UPDATE accounts SET password_hash=? WHERE email=?", (password_hash, email))

    def create_user(self, name, email, password_hash):
        with self.connect() as db:
            user_id = token_urlsafe(18)
            result = db.execute(
                "INSERT INTO accounts(id,name,email,password_hash,role) VALUES(?,?,?,?,?) "
                "ON CONFLICT(email) DO NOTHING", (user_id, mask(name), email, password_hash, "USER")
            )
            return user_id if result.rowcount else None

    def credentials(self, email):
        with self.connect() as db:
            return db.execute("SELECT id, password_hash, enabled, role FROM accounts WHERE email=?",
                              (email,)).fetchone()

    def get_session(self, token):
        if not SESSION_TOKEN.fullmatch(token):
            return None
        with self.connect() as db:
            return db.execute("""
                SELECT s.digest, s.owner, s.expires, a.name, a.email, a.role
                FROM sessions s LEFT JOIN accounts a ON s.owner=a.id
                WHERE s.digest=? AND s.expires>? AND (s.owner IS NULL OR a.enabled=1)
            """, (digest(token), int(time.time()))).fetchone()

    def new_session(self, owner=None, *, old=None, admin=False):
        token = token_urlsafe(32)
        lifetime = ADMIN_SECONDS if admin else SESSION_SECONDS
        now = int(time.time())
        with self.connect() as db:
            db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
            if old and SESSION_TOKEN.fullmatch(old):
                db.execute("DELETE FROM sessions WHERE digest=?", (digest(old),))
            db.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(token), owner, now+lifetime))
        return token, lifetime

    def revoke(self, session_digest):
        with self.connect() as db:
            db.execute("DELETE FROM sessions WHERE digest=?", (session_digest,))

    def conversations(self, owner):
        with self.connect() as db:
            rows = db.execute("SELECT id,title,updated_at FROM conversations WHERE owner=? "
                              "ORDER BY updated_at DESC,rowid DESC LIMIT 100", (owner,))
            return [{"id": row[0], "title": row[1], "updated": row[2]} for row in rows]

    def create_conversation(self, owner):
        key = token_urlsafe(18)
        with self.connect() as db:
            db.execute("INSERT INTO conversations(id,owner) VALUES(?,?)", (key, owner))
        return key

    def conversation(self, owner, key):
        with self.connect() as db:
            return db.execute("SELECT title,topic,version FROM conversations WHERE id=? AND owner=?",
                              (key, owner)).fetchone()

    def history(self, owner, key):
        with self.connect() as db:
            db.execute("BEGIN")
            if not db.execute("SELECT 1 FROM conversations WHERE id=? AND owner=?", (key, owner)).fetchone():
                return None
            rows = db.execute("SELECT prompt,reply FROM messages WHERE conversation=? "
                              "ORDER BY id DESC LIMIT 100", (key,)).fetchall()
            return [{"prompt": row[0], "answer": json.loads(row[1])} for row in reversed(rows)]

    def delete_conversation(self, owner, key):
        with self.connect() as db:
            deleted = db.execute("DELETE FROM conversations WHERE id=? AND owner=?", (key, owner)).rowcount
            if deleted:
                db.execute("DELETE FROM messages WHERE conversation=?", (key,))
            return bool(deleted)

    def add_turn(self, owner, key, prompt, reply, topic, version):
        with self.connect() as db:
            count = db.execute("""
                UPDATE conversations SET updated_at=CURRENT_TIMESTAMP, topic=?, version=?,
                    title=CASE WHEN title='New conversation' THEN ? ELSE title END
                WHERE id=? AND owner=?
                  AND EXISTS (SELECT 1 FROM accounts WHERE id=conversations.owner AND enabled=1)
            """, (topic, version, prompt[:64], key, owner)).rowcount
            if not count:
                return False
            db.execute("INSERT INTO messages(conversation,prompt,reply) VALUES(?,?,?)",
                       (key, prompt, json.dumps(reply, ensure_ascii=False)))
            return True

    def count_query(self):
        with self.connect() as db:
            db.execute("INSERT INTO counters VALUES('queries',1) ON CONFLICT(name) DO UPDATE SET count=count+1")

    def metrics(self):
        with self.connect() as db:
            registered = db.execute("SELECT count(*) FROM accounts WHERE role='USER'").fetchone()[0]
            sessions = db.execute("SELECT count(*) FROM sessions WHERE owner IS NOT NULL AND expires>?",
                                  (int(time.time()),)).fetchone()[0]
            queries = db.execute("SELECT count FROM counters WHERE name='queries'").fetchone()
            return {"registered_users": registered, "active_sessions": sessions,
                    "total_queries": queries[0] if queries else 0}

    def users(self):
        with self.connect() as db:
            rows = db.execute("SELECT id,name,email,enabled,created_at FROM accounts WHERE role='USER' "
                              "ORDER BY created_at DESC LIMIT 200")
            return [dict(zip(("id", "name", "email", "enabled", "created_at"), row)) for row in rows]

    def set_enabled(self, key, enabled):
        with self.connect() as db:
            changed = db.execute("UPDATE accounts SET enabled=? WHERE id=? AND role='USER'",
                                 (int(enabled), key)).rowcount
            if changed:
                if not enabled:
                    db.execute("DELETE FROM sessions WHERE owner=?", (key,))
                db.execute("INSERT INTO account_audit(action) VALUES(?)",
                           ("user_enabled" if enabled else "user_disabled",))
            return bool(changed)

    def audit(self):
        with self.connect() as db:
            return db.execute("SELECT occurred_at,action FROM account_audit ORDER BY id DESC LIMIT 30").fetchall()
