import React, { useEffect, useState } from "react";

import { Investigator } from "./pages/Investigator.jsx";
import { Analyst } from "./pages/Analyst.jsx";
import { AdminPanel } from "./pages/AdminPanel.jsx";
import { Dashboard } from "./pages/Dashboard.jsx";
import { Reporter } from "./pages/Reporter.jsx";
import { api } from "./services/api.js";
import { Brand, Icon } from "./components/WorkspaceUI.jsx";

const WORKSPACES = { reporter: Reporter, investigator: Investigator, analyst: Analyst, leader: Dashboard, admin: AdminPanel };
const NAVIGATION = {
  reporter: { name: "Reporter", role: "Reporter", icon: "report", sections: [["submit-report", "Submit a report", "plus"], ["my-reports", "My reports", "stack"]] },
  investigator: { name: "Investigator", role: "Investigator", icon: "search", sections: [["report-queue", "Incoming reports", "report"], ["report-detail", "Report workspace", "stack"]] },
  analyst: { name: "Analyst review", role: "Analyst", icon: "activity", sections: [["incident-queue", "Incident queue", "stack"], ["incident-review", "Incident review", "report"]] },
  leader: { name: "Leader dashboard", role: "Leader", icon: "map", sections: [["heat-map", "Threat map", "map"], ["villain-leads", "Villain leads", "users"], ["incident-list", "Incident list", "stack"]] },
  admin: { name: "Staff accounts", role: "Administrator", icon: "users", sections: [["create-account", "Create account", "plus"], ["staff-directory", "Staff directory", "users"]] },
};

function WorkspaceShell({ account, view, busy, onView, onSignOut, children }) {
  const active = NAVIGATION[view];
  return <div className="app-shell">
    <a className="skip-link" href="#workspace-top">Skip to workspace</a>
    <aside className="sidebar">
      <Brand />
      <nav className="sidebar-nav" aria-label="Workspace navigation">
        <span className="nav-label">Workspace</span>
        {account.role === "admin" ? ["admin", "analyst", "leader"].map((key) => <button key={key} type="button"
          className="nav-item" aria-pressed={view === key} onClick={() => onView(key)}>
          <Icon name={NAVIGATION[key].icon} size={19} /><span>{NAVIGATION[key].name}</span>
        </button>) : <a className="nav-item current" href="#workspace-top">
          <Icon name={active.icon} size={19} /><span>{active.name}</span>
        </a>}
        <div className="nav-sections">
          {active.sections.map(([id, label, icon]) => <a className="nav-item nav-section" key={id} href={`#${id}`}>
            <Icon name={icon} size={17} /><span>{label}</span>
          </a>)}
        </div>
      </nav>
      <div className="sidebar-account">
        <div className="account-profile">
          <span className="avatar" aria-hidden="true">{account.username.slice(0, 2).toUpperCase()}</span>
          <div><strong>{account.username}</strong><small>{NAVIGATION[account.role].role}</small></div>
        </div>
        <button className="nav-signout" type="button" aria-label="Sign out" title="Sign out" disabled={busy} onClick={onSignOut}>
          <Icon name="signout" size={18} />
        </button>
      </div>
    </aside>
    <div className="app-main">
      <div className="workspace-bar">
        <span className="breadcrumb"><span>Workspace</span><Icon name="chevron" size={13} /><strong>{active.name}</strong></span>
        <span className="workspace-city"><Icon name="pin" size={15} /> New York City</span>
      </div>
      {children}
    </div>
  </div>;
}

function SignInScreen({ registering, busy, error, onSubmit, onToggle }) {
  const [visible, setVisible] = useState(false);
  return <main className="auth-layout">
    <div className="auth-hero">
      <img className="auth-image" src="/assets/manhattan-blue-hour.jpg" alt="" fetchPriority="high" />
      <div className="auth-scene"><Brand />
        <div className="auth-story">
          <span className="city-label"><Icon name="pin" size={16} /> NEW YORK CITY</span>
          <h2>Flame Threat<br className="auth-title-break" /> Database</h2>
          <p>Report incidents, review evidence, and track threats across the city.</p>
        </div>
      </div>
    </div>
    <section className="auth-pane" aria-labelledby="auth-title">
      <div className="auth-card">
        <div className="auth-symbol"><Icon name={registering ? "report" : "lock"} size={23} /></div>
        <h1 id="auth-title">{registering ? "Create a reporter account" : "Sign in"}</h1>
        <p className="auth-intro">{registering ? "Register to submit eyewitness reports and track their status." : "Enter your credentials to open your workspace."}</p>
        <form onSubmit={onSubmit}>
          <label>Username<input name="username" autoComplete="username" placeholder="Enter your username" required /></label>
          <label htmlFor="auth-password">Password</label>
          <div className="password-field">
            <input id="auth-password" name="password" type={visible ? "text" : "password"}
              autoComplete={registering ? "new-password" : "current-password"}
              placeholder={registering ? "Create a password" : "Enter your password"}
              minLength={registering ? 12 : undefined} maxLength="128" required />
            <button className="password-toggle" type="button" aria-label={visible ? "Hide password" : "Show password"}
              onClick={() => setVisible(!visible)}><Icon name={visible ? "eyeOff" : "eye"} size={19} /></button>
          </div>
          {registering && <small className="field-hint">Use at least 12 characters.</small>}
          {error && <p className="error" role="alert">{error}</p>}
          <button className="auth-submit" disabled={busy}>
            {busy ? "Please wait…" : registering ? "Register as reporter" : "Sign in"}<Icon name="arrow" size={19} />
          </button>
        </form>
        <div className="auth-switch">
          <span>{registering ? "Already registered?" : "New to Flame?"}</span>
          <button className="text-button" type="button" disabled={busy} onClick={() => { setVisible(false); onToggle(); }}>
            {registering ? "Back to sign in" : "Create a reporter account"}
          </button>
        </div>
      </div>
    </section>
  </main>;
}

export function App() {
  const [token, setToken] = useState("");
  const [account, setAccount] = useState(null);
  const [view, setView] = useState("");
  const [registering, setRegistering] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    function expire(event) {
      if (event.detail === token) clearSession("Your session expired. Sign in again.");
    }
    window.addEventListener("flame:expired", expire);
    return () => window.removeEventListener("flame:expired", expire);
  }, [token]);

  function clearSession(message = "") {
    setToken("");
    setAccount(null);
    setView("");
    setRegistering(false);
    setError(message);
    window.scrollTo(0, 0);
  }

  async function signOut() {
    setBusy(true);
    try {
      await api("/auth/logout", { token, method: "POST" });
      clearSession();
    } catch (failure) {
      clearSession(failure.status === 401 ? "" : "Signed out here. The server could not confirm session revocation.");
    } finally {
      setBusy(false);
    }
  }

  async function signIn(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const credentials = Object.fromEntries(new FormData(event.currentTarget));
    try {
      if (registering) await api("/auth/register", { method: "POST", body: credentials });
      const { access_token } = await api("/auth/login", { method: "POST", body: credentials });
      const account = await api("/auth/me", { token: access_token });
      if (!WORKSPACES[account.role]) throw new Error("This account has no workspace.");
      setAccount(account);
      setView(account.role);
      setToken(access_token);
      window.scrollTo(0, 0);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  const Workspace = WORKSPACES[view];
  if (token && Workspace) return <WorkspaceShell account={account} view={view} busy={busy} onSignOut={signOut}
    onView={(next) => { setView(next); window.scrollTo(0, 0); }}><Workspace key={view} token={token} /></WorkspaceShell>;
  return <SignInScreen registering={registering} busy={busy} error={error} onSubmit={signIn}
    onToggle={() => { setRegistering(!registering); setError(""); }} />;
}
