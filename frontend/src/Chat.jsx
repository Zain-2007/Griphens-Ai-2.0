import { useEffect, useRef, useState } from "react";
import { ArrowDownRight, ArrowUp, BadgeCheck, BookOpen, ExternalLink, Flame, History, Menu, Plus, ShieldAlert, SquarePen, Trash2, X } from "lucide-react";
import { api, safeSource } from "./api";
import { Brand, FireEffects, CrimsonAurora } from "./Fire";

const examples = [
  ["Learner documents", "What documents do I need for a learner permit?"],
  ["Car licence fee", "How much does a new car licence cost?"],
  ["اردو میں سوال", "لرنر پرمٹ کے کاغذات کیا ہیں؟"],
];

export function redactPreview(value) {
  return value.replace(/(?<!\d)\d{5}[- ]?\d{7}[- ]?\d(?!\d)/gu, "[CNIC removed]")
    .replace(/(?:\+\d(?:[ ().-]*\d){7,14}|\b0\d{9,10}\b)/gu, "[phone removed]");
}

function SourceList({ records, conflict = false }) {
  if (!records.length) return null;
  return <section className="sources">
    <h4>{conflict ? <ShieldAlert size={15} /> : <BookOpen size={15} />}{conflict ? "Conflicting passages" : "Source passages"}</h4>
    <div className="source-grid">{records.map((record) => {
      const url = safeSource(record.url);
      return <div key={record.id} className={conflict ? "source conflict-source" : "source"}>
        <span className="source-meta">{record.id}<span>{record.authority}{record.historical ? " · Historical" : ""}</span></span>
        <strong dir="auto">{record.title}</strong>
        <small>{record.updated} · {record.language.toUpperCase()}{record.score === null ? "" : " · Relevance " + record.score.toFixed(2)}</small>
        {url && <a href={url} target="_blank" rel="noopener noreferrer">Open source <ExternalLink size={13} /></a>}
        <details>
          <summary>Read passage</summary>
          <p dir="auto" lang={record.language === "ur" ? "ur" : undefined}>{record.text}</p>
          <small>{record.region}</small>
        </details>
      </div>;
    })}</div>
  </section>;
}

const responseLabels = {
  clarify: "Clarification", confidence: "No applicable passage", region: "Outside the available jurisdiction",
  input: "Request declined", markup: "Unsafe input", injection: "Request declined", personal: "Privacy protection",
};
const protectedStatuses = new Set(["input", "markup", "injection", "personal"]);

function Reply({ answer, choose, busy }) {
  if (answer.parts.length) return <>{answer.parts.map((part, index) => <Reply key={index} answer={part} choose={choose} busy={busy} />)}</>;
  return <>
    {responseLabels[answer.status] && <span className={protectedStatuses.has(answer.status) ? "response-label security-label" : "response-label"}>{responseLabels[answer.status]}</span>}
    {answer.warning && <div className="warning"><ShieldAlert size={18} /><p>{answer.warning}</p></div>}
    <p className="answer-text" dir="auto" lang={answer.sources[0]?.language === "ur" ? "ur" : undefined}>{answer.text}</p>
    <SourceList records={answer.sources} />
    <SourceList records={answer.conflicts} conflict />
    {answer.suggestions?.length > 0 && <div className="examples reply-suggestions">
      {answer.suggestions.map((topic) => <button type="button" key={topic} disabled={busy} dir="auto"
        onClick={() => choose(topic)}>{topic}<ArrowDownRight size={15} /></button>)}
    </div>}
  </>;
}

export default function Chat({ session, navigate, logout }) {
  const [turns, setTurns] = useState([]);
  const [list, setList] = useState([]);
  const [active, setActive] = useState(null);
  const [context, setContext] = useState("");
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [sidebar, setSidebar] = useState(() => !matchMedia("(max-width: 760px)").matches);
  const [version, setVersion] = useState(session.version);
  const thread = useRef(null);

  async function refresh() {
    if (session.profile) setList(await api("/conversations"));
  }

  useEffect(() => {
    if (session.profile) api("/conversations").then(setList).catch((err) => setError(err.message));
  }, [session.profile]);

  useEffect(() => {
    const nearBottom = thread.current;
    if (nearBottom && (loading || turns.length)) nearBottom.scrollTop = nearBottom.scrollHeight;
  }, [turns, loading]);

  async function open(id) {
    if (loading) return;
    setError("");
    setLoading(true);
    try {
      const history = await api(`/conversations/${id}`);
      setTurns(history);
      setActive(id);
      setContext("");
      if (matchMedia("(max-width: 760px)").matches) setSidebar(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function reset() {
    if (loading) return;
    setTurns([]); setActive(null); setContext(""); setDraft(""); setError("");
    if (matchMedia("(max-width: 760px)").matches) setSidebar(false);
  }

  async function remove(id) {
    if (loading || !window.confirm("Delete this conversation?")) return;
    try {
      await api(`/conversations/${id}`, { method: "DELETE" });
      if (active === id) reset();
      await refresh();
    } catch (err) { setError(err.message); }
  }

  async function send(value = draft) {
    const query = value.trim();
    if (!query || query.length > 500 || loading) return;
    setDraft(""); setError(""); setLoading(true);
    try {
      let conversation = active;
      if (session.profile && !conversation) {
        const created = await api("/conversations", { method: "POST" });
        conversation = created.id;
        setActive(conversation);
      }
      const data = await api("/chat", { method: "POST", body: { prompt: query, conversation, context, version } });
      setTurns((items) => [...items, data]);
      setContext(data.context);
      setVersion(data.answer.version);
      await refresh();
    } catch (err) {
      setError(err.message);
      setDraft(redactPreview(query));
    } finally {
      setLoading(false);
    }
  }

  return <div className={sidebar ? "workspace sidebar-open" : "workspace"}>
    {sidebar && <button type="button" className="sidebar-scrim" aria-label="Close navigation" onClick={() => setSidebar(false)} />}
    {sidebar && <aside className="sidebar">
      <div className="side-brand"><Brand navigate={navigate} /><button className="icon-button close-side" aria-label="Close navigation" onClick={() => setSidebar(false)}><X size={19} /></button></div>
      <button className="new-chat" onClick={reset} disabled={loading}><SquarePen size={17} />New chat<Plus size={16} /></button>
      <h2><History size={15} /> Chat history</h2>
      <div className="history">
        {!session.profile && <p>Sign in to save and revisit conversations.</p>}
        {session.profile && !list.length && <p>Your saved conversations will appear here.</p>}
        {list.map((item) => <div className={active === item.id ? "history-row active" : "history-row"} key={item.id}>
          <button dir="auto" onClick={() => open(item.id)} disabled={loading}>{item.title}</button>
          <button className="icon-button" onClick={() => remove(item.id)} aria-label={`Delete ${item.title}`}><Trash2 size={15} /></button>
        </div>)}
      </div>
      <div className="sidebar-foot"><BadgeCheck size={16} /> Organizer dataset <code>{version}</code></div>
    </aside>}
    <section className="chat-area">
      <FireEffects subtle />
      <header className="chat-bar">
        {!sidebar && <button className="icon-button" aria-label="Open navigation" onClick={() => setSidebar(true)}><Menu size={21} /></button>}
        <span className="chat-bar-label">License Sahulat</span>
        <code className="dataset-version" title="Active organizer dataset">{version}</code>
        <div className="chat-bar-actions">
          {session.profile ? <details className="profile-menu"><summary aria-label="User profile">{session.profile.name.slice(0, 1).toUpperCase()}</summary>
            <div><strong>{session.profile.name}</strong><small>{session.profile.email}</small>
              {session.profile.role === "ADMIN" && <button onClick={() => navigate("/admin")}>Admin dashboard</button>}
              <button onClick={logout}>Sign out</button></div></details>
            : <button className="button ghost" onClick={() => navigate("/login")}>Sign in</button>}
        </div>
      </header>
      <main className="thread" ref={thread}>
        {!turns.length && !loading && <div className="welcome">
          <CrimsonAurora small />
          <h1>{session.profile ? `Welcome, ${session.profile.name.split(" ")[0]}` : "Your Punjab licence guide"}</h1>
          <p>Ask in English, اردو or Roman Urdu. See the source behind every factual answer.</p>
          <div className="examples">{examples.map(([label, query]) => <button key={label} onClick={() => send(query)} dir="auto">{label}<ArrowDownRight size={16} /></button>)}</div>
        </div>}
        <div className="turns" aria-live="polite">
          {turns.map(({ prompt, answer }, count) => <article className="turn" key={count}>
            <p className="user-message" dir="auto">{prompt}</p>
            <div className="assistant-message"><span className="assistant-mark"><Flame size={17} /></span><div><Reply answer={answer} choose={send} busy={loading} /></div></div>
          </article>)}
          {loading && <div className="loading" role="status"><i /><i /><i /><span>Searching source passages</span></div>}
        </div>
      </main>
      <footer className="composer-area">
        {error && <p className="form-error" role="alert">{error}</p>}
        <form className="composer" onSubmit={(event) => { event.preventDefault(); send(); }}>
          <textarea aria-label="Ask about a driving licence" name="prompt" dir="auto" maxLength={500} rows={2}
            placeholder="Ask about a driving licence…" value={draft} onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); send(); } }} />
          <button aria-label="Send question" type="submit" disabled={!draft.trim() || loading}><ArrowUp size={21} /></button>
        </form>
        <p><ShieldAlert size={12} /> Keep your CNIC and phone number private. <span>{draft.length}/500</span></p>
      </footer>
    </section>
  </div>;
}
