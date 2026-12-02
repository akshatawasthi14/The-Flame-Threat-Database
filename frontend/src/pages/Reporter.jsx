import React, { useEffect, useState } from "react";

import { api } from "../services/api.js";
import { dateLabel } from "../utils/dates.js";

export function Reporter({ token }) {
  const [reports, setReports] = useState(null);
  const [selected, setSelected] = useState(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    api("/reports/me", { token, signal: controller.signal }).then(setReports)
      .catch((failure) => { if (!controller.signal.aborted) setError(failure.message); });
    return () => controller.abort();
  }, [token]);

  async function submit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const inputs = new FormData(form);
    const observed = inputs.get("observed_at");
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const saved = await api("/reports", {
        token, method: "POST",
        body: { account: inputs.get("account"), location: inputs.get("location").trim() || null,
                observed_at: observed ? new Date(observed).toISOString() : null },
      });
      setReports((items) => [saved, ...(items || []).filter((report) => report.id !== saved.id)]);
      setSelected(saved);
      setNotice(`Report #${saved.id} submitted.`);
      form.reset();
    } catch (failure) { setError(failure.message); }
    finally { setSaving(false); }
  }

  async function openReport(id) {
    setError("");
    try { setSelected(await api("/reports/" + id, { token })); }
    catch (failure) { setError(failure.message); }
  }

  return (
    <main className="workspace">
      <h1>Reporter</h1>
      {error && <p className="error" role="alert">{error}</p>}
      {notice && <p className="notice" role="status">{notice}</p>}
      <div className="workspace-grid reporter-grid">
        <section className="panel">
          <h2>Submit an eyewitness report</h2>
          <form onSubmit={submit}>
            <label>What did you observe?<textarea name="account" rows="6" maxLength="20000" required /></label>
            <label>Location <input name="location" maxLength="250" /></label>
            <label>Date and time observed <input name="observed_at" type="datetime-local" /></label>
            <button disabled={saving || reports === null}>{saving ? "Submitting…" : "Submit report"}</button>
          </form>
        </section>
        <section className="panel">
          <h2>My reports</h2>
          {reports === null && !error && <p role="status">Loading your reports…</p>}
          {reports?.length === 0 && <p>You have no reports yet.</p>}
          <div className="record-list">
            {reports?.map((item) => <button className="queue-item" key={item.id} aria-pressed={selected?.id === item.id}
              onClick={() => openReport(item.id)}>
              <strong>Report #{item.id} · {item.status === "assigned" ? "Assigned to an incident" : "Submitted"}</strong>
              <span>{item.account.slice(0, 125)}</span>
              <small>{dateLabel(item.submitted_at)}</small>
            </button>)}
          </div>
          {selected && <article className="match">
            <h3>Report #{selected.id}</h3>
            <p>{selected.location || "Unknown location"} · {dateLabel(selected.observed_at)}</p>
            <blockquote>{selected.account}</blockquote>
          </article>}
        </section>
      </div>
    </main>
  );
}
