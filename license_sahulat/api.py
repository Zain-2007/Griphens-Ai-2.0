"""Same-origin application API and production React entry points."""
import hashlib
import hmac
import os
import threading
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import urlsplit

import bcrypt
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .accounts import Accounts, EMAIL, digest
from .dataset import DatasetError, ROOT, UPLOAD_LIMIT
from .embeddings import EmbeddingError
from .conversation import CONTEXT_WORDS
from .rate import RateLimiter
from .security import MAX_QUERY, mask, prepare_query
from .service import SearchService

COOKIE = "griphens_session"
PUBLIC_ORIGIN = "https://prankster-encounter-docile.ngrok-free.dev"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "testserver"}
DEFAULT_ADMIN_EMAIL = "admin@griphens.local"
UI = ROOT / "frontend" / "dist"
MAX_JSON = 64 * 1024


class RequestData(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Login(RequestData):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=72)

    @field_validator("email")
    @classmethod
    def email_format(cls, value):
        email = value.strip().lower()
        if not EMAIL.fullmatch(email) or ".." in email or email.split("@")[0].strip(".") != email.split("@")[0]:
            raise ValueError("Invalid email address.")
        return email

    @field_validator("password")
    @classmethod
    def password_size(cls, value):
        if len(value.encode()) > 72:
            raise ValueError("Password exceeds bcrypt limit.")
        return value


class Signup(Login):
    name: str = Field(min_length=2, max_length=100)
    confirm: str = Field(max_length=72)

    @model_validator(mode="after")
    def validate_signup(self):
        self.name = " ".join(self.name.split())
        if len(self.name) < 2 or not self.name.isprintable():
            raise ValueError("Enter a name.")
        if self.password != self.confirm:
            raise ValueError("The passwords must match.")
        if (len(self.password) < 12 or not any(c.isupper() for c in self.password)
                or not any(c.islower() for c in self.password) or not any(c.isdigit() for c in self.password)):
            raise ValueError("Use at least 12 characters with upper and lower case letters and a number.")
        return self


class Chat(RequestData):
    prompt: str = Field(min_length=1, max_length=MAX_QUERY)
    conversation: str | None = Field(default=None, max_length=64)
    context: str = Field(default="", max_length=150)
    version: str = Field(default="", max_length=12)


class VersionChange(RequestData):
    expected: str = Field(pattern=r"^[a-f0-9]{64}$")


class Rollback(VersionChange):
    checksum: str = Field(pattern=r"^[a-f0-9]{64}$")


class Edit(VersionChange):
    id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")
    title: str = Field(min_length=1, max_length=300)
    text: str = Field(min_length=1, max_length=12_000)
    source_url: str = Field(min_length=1, max_length=2000)
    last_updated: str = Field(max_length=10)
    language: str = Field(max_length=12)
    add: bool


class UserAction(RequestData):
    enabled: bool


class RequestBoundary:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def secure(message):
            if message["type"] == "http.response.start":
                headers = message.setdefault("headers", [])
                headers.extend([
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                    (b"content-security-policy", b"default-src 'self'; object-src 'none'; base-uri 'none'; "
                     b"frame-ancestors 'none'; form-action 'self'; img-src 'self' data:"),
                ])
                if scope["path"].startswith("/api/"):
                    headers.append((b"cache-control", b"no-store"))
            await send(message)

        if scope["method"] not in {"POST", "PUT", "PATCH", "DELETE"}:
            await self.app(scope, receive, secure)
            return
        csv_paths = {"/api/admin/dataset/preview", "/api/admin/dataset"}
        limit = UPLOAD_LIMIT if scope["path"] in csv_paths else MAX_JSON
        chunks = []
        count = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            count += len(chunk)
            if count > limit:
                await JSONResponse({"detail": "Request exceeds the allowed size."}, 413)(scope, receive, secure)
                return
            chunks.append(chunk)
            if not message.get("more_body"):
                break

        async def replay():
            if chunks:
                body = b"".join(chunks)
                chunks.clear()
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, secure)


def source(evidence):
    record = evidence.record
    return {"id": record.id, "title": record.title, "text": record.text, "url": record.source_url,
            "authority": record.authority, "updated": record.last_updated, "language": record.language,
            "region": record.jurisdiction, "historical": record.historical, "score": evidence.score}


def serialize(answer):
    return {"text": answer.text, "status": answer.status, "version": answer.version,
            "sources": [source(item) for item in answer.sources[:3]],
            "conflicts": [source(item) for item in answer.conflicts], "warning": answer.warning,
            "parts": [serialize(part) for part in answer.parts], "suggestions": list(answer.suggestions)}


def create_app(*, runtime=None, initial=None, public_origin=None, build_path=UI):
    public_origin = (public_origin or os.environ.get("GRIPHENS_PUBLIC_ORIGIN", PUBLIC_ORIGIN)).rstrip("/")
    public_host = urlsplit(public_origin).hostname
    allowed_hosts = [*LOCAL_HOSTS, public_host] if public_host else list(LOCAL_HOSTS)

    @asynccontextmanager
    async def lifespan(app):
        service = SearchService(runtime)
        initial_index = service.versions.current(initial or ROOT / "license_kb.csv")
        app.state.service = service
        app.state.accounts = Accounts(service.versions._connect)
        app.state.admin_email = os.environ.get("GRIPHENS_ADMIN_EMAIL", DEFAULT_ADMIN_EMAIL).strip().lower()
        app.state.accounts.seed_admin(app.state.admin_email, service.admin.password_hash)
        app.state.dummy_hash = bcrypt.hashpw(token_urlsafe(20).encode(), bcrypt.gensalt(rounds=12))
        app.state.auth_limits = RateLimiter(10, 80, 300)
        app.state.signup_limits = RateLimiter(6, 40, 300)
        app.state.sessions_limit = RateLimiter(40, 250, 60)
        app.state.digests = token_urlsafe(24)
        app.state.hash_slots = threading.BoundedSemaphore(2)
        app.state.chat_slots = threading.BoundedSemaphore(4)
        app.state.update_slots = threading.BoundedSemaphore(1)
        try:
            yield
        finally:
            if service.worker is not None:
                service.worker.close()
            del initial_index

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts, www_redirect=False)
    app.add_middleware(RequestBoundary)

    def index():
        return app.state.service.versions.current(None)

    def rate_key(request):
        address = request.client.host if request.client else "unknown"
        return hashlib.sha256(f"{app.state.digests}:{address}".encode()).hexdigest()

    def audit(event):
        app.state.service.versions.event(event)

    def origin(request):
        browser_origin = request.headers.get("origin")
        expected = public_origin if request.url.hostname == public_host else f"{request.url.scheme}://{request.headers['host']}"
        if browser_origin != expected:
            raise HTTPException(403, "Request origin was rejected.")

    def current(request: Request):
        token = request.cookies.get(COOKIE, "")
        row = app.state.accounts.get_session(token)
        if row is None:
            raise HTTPException(401, "Refresh your session and try again.")
        return row

    def mutation(request: Request):
        origin(request)
        row = current(request)
        token = request.cookies[COOKIE]
        header = request.headers.get("x-griphens-csrf", "")
        if not header.isascii() or len(header) != 64 or not hmac.compare_digest(header, csrf(token)):
            raise HTTPException(403, "Request could not be verified.")
        return row

    def owner(row):
        if row[1] is None:
            raise HTTPException(401, "Sign in to save conversations.")
        return row[1]

    def admin(row):
        if row[5] != "ADMIN":
            raise HTTPException(403, "Administrator access required.")
        return row

    def admin_read(row=Depends(current)):
        return admin(row)

    def admin_write(row=Depends(mutation)):
        return admin(row)

    def csrf(token):
        return digest(f"csrf:{token}")

    def identity(token, row):
        profile = {"name": row[3], "email": row[4], "role": row[5]} if row and row[1] else None
        return {"profile": profile, "csrf": csrf(token), "version": index().dataset.version}

    def cookie(response, request, token, lifetime):
        secure = request.url.hostname not in LOCAL_HOSTS or request.url.scheme == "https"
        response.set_cookie(COOKIE, token, max_age=lifetime, httponly=True, secure=secure,
                            samesite="lax", path="/")

    def rotated(request, response, account, administrator=False):
        key, lifetime = app.state.accounts.new_session(account, old=request.cookies.get(COOKIE), admin=administrator)
        cookie(response, request, key, lifetime)
        return identity(key, app.state.accounts.get_session(key))

    def limit(limiter, key, event):
        wait = limiter.allow(key)
        if wait:
            if event:
                audit(event)
            raise HTTPException(429, "Too many requests. Try again shortly.", headers={"Retry-After": str(wait)})

    def verified_account(row, request):
        if app.state.accounts.get_session(request.cookies.get(COOKIE, "")) is None:
            raise HTTPException(401, "Your session expired.")
        return row

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        return JSONResponse({"detail": "Check the submitted fields and try again."}, status_code=422)

    @app.exception_handler(DatasetError)
    async def invalid_dataset(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.exception_handler(EmbeddingError)
    async def unavailable_embedding(request, exc):
        audit("update_failed")
        return JSONResponse({"detail": "The embedding worker is unavailable. The active index was preserved."}, 503)

    @app.get("/api/health")
    def health():
        active = index()
        return {"status": "ok", "version": active.dataset.version, "records": len(active.records),
                "retrieval": "hybrid" if active.worker else "keyword"}

    @app.get("/api/session")
    def session(request: Request, response: Response):
        token = request.cookies.get(COOKIE, "")
        row = app.state.accounts.get_session(token)
        if row:
            return identity(token, row)
        limit(app.state.sessions_limit, rate_key(request), None)
        token, lifetime = app.state.accounts.new_session()
        cookie(response, request, token, lifetime)
        return identity(token, None)

    @app.post("/api/auth/signup", status_code=201)
    def signup(values: Signup, request: Request, response: Response, row=Depends(mutation)):
        limit(app.state.signup_limits, rate_key(request), "login_limited")
        if values.email == app.state.admin_email:
            raise HTTPException(409, "This email cannot be registered.")
        if not app.state.hash_slots.acquire(blocking=False):
            raise HTTPException(429, "Please try again shortly.")
        try:
            password_hash = bcrypt.hashpw(values.password.encode(), bcrypt.gensalt(rounds=12))
        finally:
            app.state.hash_slots.release()
        key = app.state.accounts.create_user(values.name, values.email, password_hash)
        if not key:
            raise HTTPException(409, "This email cannot be registered.")
        return rotated(request, response, key)

    @app.post("/api/auth/login")
    def login(values: Login, request: Request, response: Response, row=Depends(mutation)):
        limit(app.state.auth_limits, rate_key(request), "login_limited")
        if not app.state.hash_slots.acquire(blocking=False):
            raise HTTPException(429, "Please try again shortly.")
        try:
            entry = app.state.accounts.credentials(values.email)
            valid = bcrypt.checkpw(values.password.encode(), entry[1] if entry else app.state.dummy_hash)
        finally:
            app.state.hash_slots.release()
        if not entry or not valid or not entry[2]:
            audit("login_denied")
            raise HTTPException(401, "Email or password is incorrect.")
        audit("login_success")
        return rotated(request, response, entry[0], administrator=entry[3] == "ADMIN")

    @app.post("/api/auth/logout")
    def logout(request: Request, response: Response, row=Depends(mutation)):
        audit("logout")
        return rotated(request, response, None)

    @app.get("/api/conversations")
    def history_list(row=Depends(current)):
        return app.state.accounts.conversations(owner(row))

    @app.post("/api/conversations", status_code=201)
    def new_chat(row=Depends(mutation)):
        key = owner(row)
        if len(app.state.accounts.conversations(key)) >= 100:
            raise HTTPException(409, "Delete a conversation before creating another.")
        return {"id": app.state.accounts.create_conversation(key)}

    @app.get("/api/conversations/{key}")
    def history(key: str, row=Depends(current)):
        result = app.state.accounts.history(owner(row), key)
        if result is None:
            raise HTTPException(404, "Conversation not found.")
        return result

    @app.delete("/api/conversations/{key}", status_code=204)
    def delete_chat(key: str, row=Depends(mutation)):
        if not app.state.accounts.delete_conversation(owner(row), key):
            raise HTTPException(404, "Conversation not found.")
        return Response(status_code=204)

    @app.post("/api/chat")
    def answer(values: Chat, request: Request, row=Depends(mutation)):
        service, accounts = app.state.service, app.state.accounts
        limit(service.chat_limit, row[1] or rate_key(request), "chat_limited")
        active = index()
        topic = " ".join(item for item in values.context.split() if item in CONTEXT_WORDS)
        if values.version != active.dataset.version:
            topic = ""
        if values.conversation:
            conversation = accounts.conversation(owner(row), values.conversation)
            if conversation is None:
                raise HTTPException(404, "Conversation not found.")
            topic = conversation[1] if conversation[2] == active.dataset.version else ""
        if not app.state.chat_slots.acquire(blocking=False):
            audit("chat_limited")
            raise HTTPException(429, "Search is busy. Try again shortly.")
        try:
            result = active.answer(values.prompt, topic)
        finally:
            app.state.chat_slots.release()
        clean, reason = prepare_query(values.prompt)
        prompt = clean or ("Request declined" if reason else mask(values.prompt.strip()))
        if result.status in {"input", "markup", "injection", "personal", "region"}:
            audit("input_declined")
        response = serialize(result)
        verified_account(row, request)
        if values.conversation and not accounts.add_turn(row[1], values.conversation, prompt, response,
                                                        result.topic or topic, result.version):
            raise HTTPException(404, "Conversation not found.")
        accounts.count_query()
        return {"prompt": prompt, "answer": response, "context": result.topic or topic}

    @app.get("/api/admin")
    def dashboard(row=Depends(admin_read)):
        active = index()
        versions = app.state.service.versions
        return {**app.state.accounts.metrics(), "dataset": active.dataset.checksum,
                "records": len(active.records), "quarantined": sum(bool(r.quarantine) for r in active.records),
                "languages": dict(Counter(record.language for record in active.records)),
                "conflicts": [{"scope": "|".join(str(field) for field in key),
                               "ids": list(records)} for key, records in active.conflicts.disagreements.items()],
                "versions": versions.history(), "audit": versions.audit(),
                "account_audit": app.state.accounts.audit(), "events": versions.events(),
                "metrics": versions.metrics(active.dataset.checksum),
                "model": active.worker.name if active.worker else "TF-IDF fallback",
                "model_ready": bool(active.semantic_matrix is not None),
                "warnings": active.dataset.warnings}

    @app.get("/api/admin/records")
    def records(row=Depends(admin_read)):
        return [{"id": record.id, "title": record.title, "quarantine": record.quarantine,
                 "region": record.jurisdiction, "authority": record.authority}
                for record in index().records]

    @app.get("/api/admin/records/{key}")
    def record(key: str, row=Depends(admin_read)):
        entry = index().by_id.get(key)
        if not entry:
            raise HTTPException(404, "Record not found.")
        return {**entry.__dict__, "quarantine": entry.quarantine}

    def perform(request, row, operation):
        verified_account(row, request)
        if not app.state.update_slots.acquire(blocking=False):
            raise HTTPException(409, "A dataset update is already in progress.")
        try:
            outcome = operation()
            return {"version": index().dataset.version, "changes": outcome}
        finally:
            app.state.update_slots.release()

    @app.post("/api/admin/dataset/preview")
    async def preview(request: Request, row=Depends(admin_write)):
        candidate, changes = app.state.service.versions.preview(await request.body())
        return {"checksum": candidate.checksum, "records": len(candidate.records),
                "warnings": candidate.warnings, "changes": changes}

    async def csv_body(request):
        if request.headers.get("content-type", "").split(";")[0] not in {"text/csv", "application/octet-stream"}:
            raise HTTPException(415, "Submit a CSV file.")
        return await request.body()

    @app.post("/api/admin/dataset")
    async def upload(request: Request, row=Depends(admin_write)):
        from starlette.concurrency import run_in_threadpool

        raw = await csv_body(request)
        checksum = request.headers.get("x-dataset-version", "")
        return await run_in_threadpool(perform, request, row,
                                       lambda: app.state.service.versions.replace(raw, checksum))

    @app.post("/api/admin/records")
    def edit(values: Edit, request: Request, row=Depends(admin_write)):
        from dataclasses import replace

        from .dataset import Record, csv_bytes

        fields = values.model_dump(exclude={"expected", "add"})
        incoming = Record(**fields)

        def update():
            base = index()
            found = incoming.id in base.by_id
            if found == values.add:
                raise HTTPException(409, "The record identifier does not match the requested operation.")
            existing = [replace(record, **fields) if record.id == incoming.id else record for record in base.records]
            if values.add:
                existing.append(incoming)
            return app.state.service.versions.replace(csv_bytes(existing), values.expected,
                                                      origin="Admin organizer edit",
                                                      action="add_record" if values.add else "edit_record")
        return perform(request, row, update)

    @app.post("/api/admin/dataset/reindex")
    def reindex(values: VersionChange, request: Request, row=Depends(admin_write)):
        return perform(request, row, lambda: app.state.service.versions.reindex(values.expected))

    @app.post("/api/admin/dataset/rollback")
    def rollback(values: Rollback, request: Request, row=Depends(admin_write)):
        return perform(request, row, lambda: app.state.service.versions.rollback(values.checksum, values.expected))

    @app.get("/api/admin/users")
    def users(row=Depends(admin_read)):
        return app.state.accounts.users()

    @app.patch("/api/admin/users/{key}")
    def user_action(key: str, values: UserAction, row=Depends(admin_write)):
        if not app.state.accounts.set_enabled(key, values.enabled):
            raise HTTPException(404, "User not found.")
        return {"enabled": values.enabled}

    build_path = Path(build_path)
    app.mount("/assets", StaticFiles(directory=build_path / "assets", check_dir=False), name="assets")

    @app.get("/")
    @app.get("/login")
    @app.get("/signup")
    @app.get("/chat")
    @app.get("/admin")
    def spa():
        page = build_path / "index.html"
        if not page.is_file():
            raise HTTPException(503, "Build the React application first.")
        return FileResponse(page, headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
