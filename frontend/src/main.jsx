import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { ArrowRight, BookOpen, Database, Eye, EyeOff, Globe2, LogIn, ShieldCheck } from "lucide-react";
import { adoptSession, api } from "./api";
import { Brand, FireEffects, CrimsonAurora } from "./Fire";
import Chat from "./Chat";
import Admin from "./Admin";
import "./styles.css";

function Landing({ navigate, session }) {
  const { profile, version } = session;
  return <div className="landing">
    <header className="page-header"><Brand navigate={navigate} /><div>
      {profile ? <button className="button ghost" onClick={() => navigate("/chat")}>My chats</button> : <>
        <button className="button ghost" onClick={() => navigate("/login")}>Sign in</button>
        <button className="button outline-fire" onClick={() => navigate("/signup")}>Sign up</button>
      </>}
    </div></header>
    <main className="hero">
      <FireEffects />
      <div className="hero-copy">
        <p className="section-label"><ShieldCheck size={16} /> Punjab driving licence guide</p>
        <h1>GRIPHENS<br/><span>AI 2.0</span></h1>
        <h2>License Sahulat</h2>
        <p>Ask about learner permits, renewals, fees, and eligibility. Every factual answer includes a link to its source.</p>
        <div className="hero-actions"><button className="button primary" onClick={() => navigate("/chat")}>Start Chat <ArrowRight size={19} /></button>
          {!profile && <button className="button ghost" onClick={() => navigate("/chat")}>Continue as Guest</button>}</div>
      </div>
      <div className="hero-visual"><CrimsonAurora /></div>
    </main>
    <div className="hero-features">
      <div><Globe2 /><strong>Three languages</strong><span>English, اردو and Roman Urdu</span></div>
      <div><BookOpen /><strong>Source-grounded answers</strong><span><ShieldCheck size={13} /> Privacy-masked chat</span></div>
      <div><Database /><strong>Official dataset</strong><span>Version <code>{version}</code></span></div>
    </div>
  </div>;
}

function PasswordField({ name, label, signup, hint }) {
  const [visible, setVisible] = useState(false);
  return <div className="password-label">
    <label htmlFor={name}>{label}</label>
    <div className="password-field">
      <input id={name} name={name} type={visible ? "text" : "password"}
        autoComplete={signup ? "new-password" : "current-password"}
        required minLength={signup ? 12 : 1} maxLength={72}
        aria-describedby={hint ? "password-requirements" : undefined} />
      <button type="button" className="icon-button" aria-controls={name}
        aria-label={visible ? "Hide " + label.toLowerCase() : "Show " + label.toLowerCase()}
        onClick={() => setVisible((value) => !value)}>
        {visible ? <EyeOff size={17} /> : <Eye size={17} />}
      </button>
    </div>
    {hint && <small id="password-requirements">Use at least 12 characters, with upper and lower case letters and a number.</small>}
  </div>;
}

function Auth({ signup, navigate, onAuth }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    if (signup && fields.password !== fields.confirm) { setError("The passwords must match."); return; }
    if (signup && (!/\p{Lu}/u.test(fields.password) || !/\p{Ll}/u.test(fields.password) || !/\p{Nd}/u.test(fields.password))) {
      setError("Choose a password with upper and lower case letters and a number.");
      return;
    }
    setBusy(true); setError("");
    try {
      const data = await api(signup ? "/auth/signup" : "/auth/login", { method: "POST", body: fields });
      onAuth(data);
      navigate(data.profile?.role === "ADMIN" ? "/admin" : "/chat");
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }
  return <div className="auth-page">
    <FireEffects subtle />
    <header className="page-header"><Brand navigate={navigate} /><button className="button ghost" onClick={() => navigate("/chat")}>Continue as guest</button></header>
    <main className="auth-main"><div className="auth-feature"><CrimsonAurora /></div>
      <section className="panel auth-panel">
        <span className="auth-icon"><LogIn size={22} /></span>
        <h1>{signup ? "Create your account" : "Welcome back"}</h1>
        <p>{signup ? "Save your questions and pick up where you left off." : "Sign in to reopen your conversations."}</p>
        {error && <p className="form-error" role="alert">{error}</p>}
        <form className="stack" onSubmit={submit}>
          {signup && <label>Full name<input name="name" autoComplete="name" required minLength={2} maxLength={100} /></label>}
          <label>Email<input name="email" type="email" autoComplete="email" required maxLength={254} /></label>
          <PasswordField name="password" label="Password" signup={signup} hint={signup} />
          {signup && <PasswordField name="confirm" label="Confirm password" signup />}
          <button className="button primary" disabled={busy}>{busy ? "Please wait…" : signup ? "Create account" : "Sign in"}<ArrowRight size={16} /></button>
        </form>
        <p>{signup ? "Already registered?" : "New to License Sahulat?"} <button className="text-button" onClick={() => navigate(signup ? "/login" : "/signup")}>{signup ? "Sign in" : "Create an account"}</button></p>
      </section>
    </main>
  </div>;
}

function App() {
  const [path, setPath] = useState(location.pathname);
  const [session, setSession] = useState(null);
  const [error, setError] = useState("");

  function navigate(to) {
    if (to !== location.pathname) history.pushState({}, "", to);
    setPath(to);
    window.scrollTo(0, 0);
  }

  function accept(data) { setSession(adoptSession(data)); }

  async function begin() {
    setError("");
    try { accept(await api("/session")); }
    catch { setError("License Sahulat could not connect. Try again."); }
  }

  useEffect(() => {
    begin();
    const update = () => setPath(location.pathname);
    window.addEventListener("popstate", update);
    return () => window.removeEventListener("popstate", update);
  }, []);

  async function logout() {
    try { accept(await api("/auth/logout", { method: "POST" })); navigate("/login"); }
    catch (failure) { setError(failure.message); }
  }

  if (error) return <main className="center-screen"><p role="alert">{error}</p><button className="button primary" onClick={begin}>Retry</button></main>;
  if (!session) return <main className="center-screen"><CrimsonAurora small /><p role="status">Opening License Sahulat…</p></main>;
  if (path === "/chat") return <Chat key={session.profile?.email || "guest"} {...{ session, navigate, logout }} />;
  if (path === "/admin") return session.profile?.role === "ADMIN"
    ? <Admin {...{ navigate, logout }} />
    : <main className="center-screen"><h1>Administrator access required</h1><button className="button primary" onClick={() => navigate("/login")}>Go to sign in</button></main>;
  if (path === "/login" || path === "/signup") return <Auth key={path} signup={path === "/signup"} navigate={navigate} onAuth={accept} />;
  return <Landing session={session} navigate={navigate} />;
}

createRoot(document.getElementById("root")).render(<App />);
