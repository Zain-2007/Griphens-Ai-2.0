import { useEffect, useState } from "react";
import { Activity, ArchiveRestore, ChevronLeft, Database, FileUp, ListFilter, LockKeyhole, RefreshCw, Search, Users } from "lucide-react";
import { api } from "./api";
import { Brand } from "./Fire";

const blank = { id: "", title: "", text: "", source_url: "", last_updated: "", language: "en" };
const fields = { id: "Record ID", title: "Title", text: "Original passage", source_url: "Source URL", last_updated: "Updated date", language: "Language" };
const languages = { en: "English", ur: "Urdu", roman_ur: "Roman Urdu" };
const blockedActions = ["input_declined", "login_denied", "login_limited", "chat_limited"];

function Bars({ values, maximum, format = String }) {
  return <dl className="metric-bars">
    {values.map(([label, value]) => <div key={label}>
      <dt>{label}</dt><dd>{format(value)}</dd>
      <progress max={maximum} value={value} aria-label={label} />
    </div>)}
  </dl>;
}

function Table({ rows, columns }) {
  return <div className="table-wrap"><table><thead><tr>{columns.map(([key, label]) => <th key={key}>{label}</th>)}</tr></thead>
    <tbody>{rows.map((row, index) => <tr key={index}>{columns.map(([key]) => <td key={key}>{row[key]}</td>)}</tr>)}</tbody></table>
    {!rows.length && <p>No records to show.</p>}
  </div>;
}

export default function Admin({ navigate, logout }) {
  const [tab, setTab] = useState("Overview");
  const [data, setData] = useState(null);
  const [records, setRecords] = useState([]);
  const [users, setUsers] = useState([]);
  const [record, setRecord] = useState(blank);
  const [add, setAdd] = useState(false);
  const [search, setSearch] = useState("");
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  async function refresh() {
    const [snapshot, allRecords, accounts] = await Promise.all([api("/admin"), api("/admin/records"), api("/admin/users")]);
    setData(snapshot); setRecords(allRecords); setUsers(accounts);
  }

  useEffect(() => { refresh().catch((failure) => setError(failure.message)); }, []);

  async function execute(action, done, reload = true) {
    if (busy) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await action();
      if (reload) await refresh();
      if (done) setNotice(done);
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }

  const menu = [["Overview", Activity], ["Records", ListFilter], ["Versions", Database], ["Users", Users]];
  const practice = data?.metrics.find((row) => row.Suite === "practice" && row.Method === "hybrid" && row.Scope === "raw");
  const benchmark = ["Recall@3", "Recall@5", "MRR"].flatMap((key) =>
    typeof practice?.[key] === "number" ? [[key, practice[key]]] : []);
  return <div className="admin-layout">
    <header className="page-header"><Brand navigate={navigate} /><div><button className="button ghost" onClick={() => navigate("/chat")}><ChevronLeft size={16} /> Chat</button><button className="button ghost" onClick={logout}>Sign out</button></div></header>
    <main className="admin-main">
      <div className="admin-heading"><div><span className="section-label"><LockKeyhole size={14} /> Administrator</span><h1>Admin dashboard</h1></div>
        {data && <p>Dataset <code>{data.dataset.slice(0, 12)}</code></p>}
      </div>
      <nav className="tabs" aria-label="Administration">{menu.map(([label, Icon]) => <button key={label} aria-pressed={tab === label} onClick={() => setTab(label)}><Icon size={16} />{label}</button>)}</nav>
      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="success" role="status">{notice}</p>}
      {busy && <p className="loading" role="status"><i /><i /><i /><span>Working on your request</span></p>}
      {data && tab === "Overview" && <>
        <div className="metrics">{[
          ["Registered users", data.registered_users], ["Active sessions", data.active_sessions],
          ["Total queries", data.total_queries], ["Dataset records", data.records],
          ["Blocked events", blockedActions.reduce((sum, key) => sum + (data.events[key] ?? 0), 0)],
          ["Quarantined", data.quarantined], ["Conflict groups", data.conflicts.length],
        ].map(([label, count]) => <div className="panel metric" key={label}><span>{label}</span><strong>{count}</strong></div>)}</div>
        <div className="admin-columns">
          <section className="panel"><h2>System health</h2><p><span className="status-dot" /> {data.model} · {data.model_ready ? "Semantic index ready" : "Keyword index ready"}</p><h3>Languages</h3>
            <Bars maximum={data.records} values={Object.entries(data.languages).map(([key, count]) => [languages[key] || key, count])} />
            {data.warnings.map((item) => <p key={item} className="muted">{item}</p>)}</section>
          <section className="panel"><h2>Security events</h2><dl>{Object.entries(data.events).map(([key,count]) => <div key={key}><dt>{key.replaceAll("_", " ")}</dt><dd>{count}</dd></div>)}</dl>
            {!Object.keys(data.events).length && <p>No security events logged.</p>}</section>
        </div>
        <section className="panel"><h2>Retrieval metrics</h2>
          {benchmark.length > 0 && <div className="benchmark-chart"><h3>Official practice · hybrid raw ranking</h3>
            <Bars maximum={1} values={benchmark} format={(value) => (value * 100).toFixed(1) + "%"} />
          </div>}
          <Table rows={data.metrics.map((row) => Object.fromEntries(Object.entries(row).map(([key, value]) => [key, typeof value === "number" ? value.toFixed(3) : value])))}
          columns={["Suite", "Model", "Method", "Scope", "Recall@3", "Recall@5", "MRR"].map((key) => [key,key])} /></section>
        <section className="panel"><h2>Conflict groups</h2><Table rows={data.conflicts.map((row) => ({ scope: row.scope.split("|").join(" · "), ids: row.ids.join(", ") }))}
          columns={[["scope","Claim scope"],["ids","Record IDs"]]} /></section>
        <section className="panel"><h2>Audit history</h2><Table rows={[...data.audit, ...data.account_audit]} columns={[[0,"Time (UTC)"],[1,"Action"],[2,"Version"],[3,"Added"],[4,"Modified"],[5,"Removed"]]} /></section>
      </>}
      {data && tab === "Records" && <div className="admin-columns">
        <section className="panel"><h2>Organizer records</h2>
          <label className="search"><Search size={17}/><input aria-label="Filter records" value={search} placeholder="Search by ID or title" onChange={(event) => setSearch(event.target.value)} /></label>
          <div className="record-list">{records.filter((item) => `${item.id} ${item.title} ${item.quarantine}`.toLowerCase().includes(search.toLowerCase())).map((item) =>
            <button key={item.id} onClick={() => execute(async () => { const entry = await api(`/admin/records/${item.id}`); setRecord(Object.fromEntries(Object.keys(blank).map((key) => [key, entry[key]]))); setAdd(false); }, "", false)}>
              <code>{item.id}</code><span dir="auto">{item.title}<small>{item.quarantine || `${item.authority} · ${item.region}`}</small></span></button>)}</div>
        </section>
        <section className="panel"><header className="panel-header"><h2>{add ? "Add record" : "Edit record"}</h2><button className="button ghost" onClick={() => { setRecord(blank); setAdd(true); }}>New record</button></header>
          <form className="stack" onSubmit={(event) => { event.preventDefault(); execute(() => api("/admin/records", { method: "POST", body: { ...record, expected: data.dataset, add } }), "Record saved and index rebuilt."); }}>
            {Object.entries(fields).map(([key, label]) => <label key={key}>{label}
              {key === "text" ? <textarea dir="auto" required rows={8} maxLength={12000} value={record[key]} onChange={(event) => setRecord({ ...record, [key]: event.target.value })} />
                : key === "language" ? <select value={record[key]} onChange={(event) => setRecord({ ...record, [key]: event.target.value })}><option value="en">English</option><option value="ur">Urdu</option><option value="roman_ur">Roman Urdu</option></select>
                : <input dir="auto" required type={key === "last_updated" ? "date" : "text"} readOnly={key === "id" && !add} value={record[key]} onChange={(event) => setRecord({ ...record, [key]: event.target.value })} />}
            </label>)}
            <button className="button primary" disabled={busy || !record.id}>Save and reindex</button>
          </form>
        </section>
      </div>}
      {data && tab === "Versions" && <>
        <section className="panel"><h2>Upload official CSV</h2><p>Review row changes and verify the organizer source before activating a snapshot.</p>
          <input aria-label="Organizer CSV" type="file" accept=".csv,text/csv" onChange={(event) => { setFile(event.target.files[0]); setPreview(null); }} />
          <div className="actions">
            <button className="button ghost" disabled={!file || busy} onClick={() => execute(async () => setPreview(await api("/admin/dataset/preview", { method: "POST", body: file })), "", false)}><FileUp size={16} /> Preview upload</button>
            {preview && <button className="button primary" disabled={busy} onClick={() => execute(async () => {
              await api("/admin/dataset", { method: "POST", body: file, headers: { "X-Dataset-Version": data.dataset } }); setPreview(null);
            }, "Dataset activated.")}>Activate dataset</button>}
          </div>
          {preview && <div className="preview"><p>{preview.records} records · <code>{preview.checksum.slice(0, 12)}</code></p>
            {Object.entries(preview.changes).map(([key, ids]) => <p key={key}>{key}: {ids.length}{ids.length ? ` · ${ids.join(", ")}` : ""}</p>)}
            {preview.warnings.map((value) => <p key={value}>{value}</p>)}</div>}
        </section>
        <section className="panel"><header className="panel-header"><h2>Version history</h2><button className="button ghost" disabled={busy} onClick={() => execute(() => api("/admin/dataset/reindex", { method: "POST", body: { expected: data.dataset } }), "Active index rebuilt.")}><RefreshCw size={16} /> Reindex</button></header>
          {data.versions.map((version) => <div className="version-row" key={version.checksum}>
            <div><code>{version.checksum.slice(0, 12)}</code><p>{version.records} records · {version.origin} · {version.recorded_at}</p></div>
            {version.checksum === data.dataset ? <span className="success-label">Active</span>
              : <button className="button ghost" disabled={busy} onClick={() => window.confirm("Restore this dataset version?") && execute(() => api("/admin/dataset/rollback", { method: "POST", body: { checksum: version.checksum, expected: data.dataset } }), "Previous version restored.")}><ArchiveRestore size={16} /> Restore</button>}
          </div>)}
        </section>
      </>}
      {data && tab === "Users" && <section className="panel"><h2>Registered users</h2>
        <Table rows={users.map((user) => ({ ...user, state: user.enabled ? "Active" : "Disabled", action: <button className="button ghost" disabled={busy}
          onClick={() => execute(() => api(`/admin/users/${user.id}`, { method: "PATCH", body: { enabled: !user.enabled } }), "Account updated.")}>{user.enabled ? "Disable" : "Enable"}</button> }))}
          columns={[["name","Name"],["email","Email"],["state","Status"],["created_at","Created"],["action","Manage"]]} />
      </section>}
    </main>
  </div>;
}
