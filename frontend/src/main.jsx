import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { ArrowRight, BadgeCheck, BookOpen, ChevronRight, Globe2, LogIn, ShieldCheck } from "lucide-react";
import { adoptSession, api } from "./api";
import { Brand, EmberField, FireOrb } from "./Fire";
import Chat from "./Chat";
import Admin from "./Admin";
import "./styles.css";

function Landing({ navigate, profile }) {
  return <div className="landing">
    <EmberField />
    <header className="page-header"><Brand navigate={navigate} /><div>
      <button className="button ghost" onClick={() => navigate(profile ? "/chat" : "/login")}>{profile ? "My chats" : "Sign in"}</button>
      <button className="button primary top-cta" onClick={() => navigate("/chat")}>Open chat <ChevronRight size={17} /></button>
    </div></header>
    <main className="hero">
      <div className="hero-copy">
        <p className="section-label"><ShieldCheck size={16} /> Punjab driving licence guide</p>
        <h1>GRIPHENS<br/><span>AI 2.0</span></h1>
        <h2>License Sahulat</h2>
        <p>Get clear answers about Punjab driving licences, with citations to the passages that support them.</p>
        <div className="hero-actions"><button className="button primary" onClick={() => navigate("/chat")}>Start a conversation <ArrowRight size={19} /></button>
          {!profile && <button className="button ghost" onClick={() => navigate("/signup")}>Create account</button>}</div>
      </div>
      <div className="hero-visual"><FireOrb /></div>
    </main>
    <div className="hero-features">
      <div><Globe2 /><strong>Three languages</strong><span>English, Urdu and Roman Urdu</span></div>
      <div><BookOpen /><strong>Original passages</strong><span>Read the evidence behind each answer</span></div>
      <div><BadgeCheck /><strong>Guest access</strong><span>Open the guide without creating an account</span></div>
    </div>
  </div>;
}

function Auth({ signup, navigate, onAuth }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    if (signup && fields.password !== fields.confirm) { setError("The passwords must match."); return; }
    setBusy(true); setError("");
    try {
      const data = await api(signup ? "/auth/signup" : "/auth/login", { method: "POST", body: fields });
      onAuth(data);
      navigate(data.profile?.role === "ADMIN" ? "/admin" : "/chat");
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }
  return <div className="auth-page">
    <EmberField />
    <header className="page-header"><Brand navigate={navigate} /><button className="button ghost" onClick={() => navigate("/chat")}>Continue as guest</button></header>
    <main className="auth-main"><div className="auth-feature"><FireOrb /></div>
      <section className="panel auth-panel">
        <span className="auth-icon"><LogIn size={22} /></span>
        <h1>{signup ? "Create your account" : "Welcome back"}</h1>
        <p>{signup ? "Save your questions and pick up where you left off." : "Sign in to reopen your conversations."}</p>
        {error && <p className="form-error" role="alert">{error}</p>}
        <form className="stack" onSubmit={submit}>
          {signup && <label>Full name<input name="name" autoComplete="name" required minLength={2} maxLength={100} /></label>}
          <label>Email<input name="email" type="email" autoComplete="email" required maxLength={254} /></label>
          <label>Password<input name="password" type="password" autoComplete={signup ? "new-password" : "current-password"} required minLength={signup ? 12 : 1} maxLength={72} />
            {signup && <small>Use 12 or more characters with upper and lower case letters and a number.</small>}</label>
          {signup && <label>Confirm password<input name="confirm" type="password" autoComplete="new-password" required minLength={12} maxLength={72} /></label>}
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
  if (!session) return <main className="center-screen"><FireOrb small /><p role="status">Opening License Sahulat…</p></main>;
  if (path === "/chat") return <Chat key={session.profile?.email || "guest"} {...{ session, navigate, logout }} />;
  if (path === "/admin") return session.profile?.role === "ADMIN"
    ? <Admin {...{ navigate, logout }} />
    : <main className="center-screen"><h1>Administrator access required</h1><button className="button primary" onClick={() => navigate("/login")}>Go to sign in</button></main>;
  if (path === "/login" || path === "/signup") return <Auth key={path} signup={path === "/signup"} navigate={navigate} onAuth={accept} />;
  return <Landing profile={session.profile} navigate={navigate} />;
}

createRoot(document.getElementById("root")).render(<App />);
