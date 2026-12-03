import React, { useEffect, useState } from "react";

import { api } from "../services/api.js";
import { EmptyState, Icon, PanelHeading, WorkspaceHeader } from "../components/WorkspaceUI.jsx";

export function AdminPanel({ token }) {
  const [users, setUsers] = useState(null);
  const [offset, setOffset] = useState(0);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    api("/admin/users?offset=" + offset, { token, signal: controller.signal }).then(setUsers)
      .catch((failure) => { if (!controller.signal.aborted) setError(failure.message); });
    return () => controller.abort();
  }, [token, offset, revision]);

  async function onboard(event) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setNotice("");
    setError("");
    try {
      const account = await api("/admin/users", {
        token, method: "POST", body: Object.fromEntries(new FormData(form)),
      });
      setNotice(`Created ${account.role} account for ${account.username}.`);
      setOffset(0);
      setRevision((value) => value + 1);
      form.reset();
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }

  return (
    <main className="workspace">
      <WorkspaceHeader title="Staff accounts" description="Create investigator, analyst, and leader accounts and review their assigned roles." />
      {notice && <p className="notice" role="status">{notice}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <div className="workspace-grid admin-grid">
        <section className="panel" id="create-account">
          <PanelHeading icon="plus" title="Create a staff account" />
          <form onSubmit={onboard}>
            <label>Username<input name="username" pattern="[A-Za-z0-9_]{3,64}" autoComplete="off" required /></label>
            <label>Initial password<input name="password" type="password" minLength="12" maxLength="128" autoComplete="new-password" required /></label>
            <label>Role<select name="role">
              <option value="investigator">Investigator</option>
              <option value="analyst">Analyst</option>
              <option value="leader">Leader</option>
            </select></label>
            <button disabled={busy}>{busy ? "Creating…" : "Create account"}<Icon name="arrow" size={17} /></button>
          </form>
        </section>
        <section className="panel" id="staff-directory">
          <PanelHeading icon="users" title="Staff directory" />
          {!users && !error && <p role="status">Loading accounts…</p>}
          {users?.length === 0 && <EmptyState icon="users" title="No accounts to display" />}
          {users?.length > 0 &&
            <div className="table-wrap"><table><thead><tr><th>Username</th><th>Role</th></tr></thead><tbody>
              {users.map((account) => <tr key={account.id}><td><span className="directory-user">
                <span className="avatar" aria-hidden="true">{account.username.slice(0, 2).toUpperCase()}</span>
                {account.username}</span></td><td><span className="badge role-badge">{account.role}</span></td></tr>)}
            </tbody></table></div>}
          <div className="button-row pagination">
            {offset > 0 && <button className="secondary" onClick={() => setOffset(offset - 25)}>Previous</button>}
            {users?.length === 25 && <button className="secondary" onClick={() => setOffset(offset + 25)}>Next</button>}
          </div>
        </section>
      </div>
    </main>
  );
}
