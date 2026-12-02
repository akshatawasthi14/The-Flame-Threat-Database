import React, { useEffect, useState } from "react";

import { Investigator } from "./pages/Investigator.jsx";
import { Analyst } from "./pages/Analyst.jsx";
import { AdminPanel } from "./pages/AdminPanel.jsx";
import { Dashboard } from "./pages/Dashboard.jsx";
import { Reporter } from "./pages/Reporter.jsx";
import { api } from "./services/api.js";

const WORKSPACES = { reporter: Reporter, investigator: Investigator, analyst: Analyst, leader: Dashboard, admin: AdminPanel };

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
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  const Workspace = WORKSPACES[view];
  return (
    <>
      <header className="masthead">
        <strong>Flame Threat Database</strong>
        {token && <div className="button-row masthead-actions">
          {account.role === "admin" && <nav className="button-row" aria-label="Admin workspaces">
            {Object.entries({ admin: "Staff accounts", analyst: "Analyst", leader: "Leader" }).map(([key, label]) => (
              <button key={key} className="secondary" aria-pressed={view === key} onClick={() => setView(key)}>{label}</button>
            ))}
          </nav>}
          <span className="account-name">{account.username} · {account.role}</span>
          <button className="secondary" disabled={busy} onClick={signOut}>Sign out</button>
        </div>}
      </header>
      {token && Workspace ? <Workspace key={view} token={token} /> : (
        <main className="signin">
          <h1>{registering ? "Create a reporter account" : "Sign in"}</h1>
          <form onSubmit={signIn}>
            <label>Username<input name="username" autoComplete="username" required /></label>
            <label>Password<input name="password" type="password" autoComplete={registering ? "new-password" : "current-password"}
              minLength={registering ? 12 : undefined} maxLength="128" required /></label>
            {error && <p className="error" role="alert">{error}</p>}
            <button disabled={busy}>{busy ? "Please wait…" : registering ? "Register as reporter" : "Sign in"}</button>
          </form>
          <button className="secondary" disabled={busy} onClick={() => {
            setRegistering(!registering); setError("");
          }}>{registering ? "Back to sign in" : "Create a reporter account"}</button>
        </main>
      )}
    </>
  );
}
