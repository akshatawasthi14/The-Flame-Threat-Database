import React, { useState } from "react";

import { api } from "../services/api.js";
import { dateLabel, localDateInput } from "../utils/dates.js";
import { Icon } from "../components/WorkspaceUI.jsx";

export function ReportWorkspace({ report, token, onSaved }) {
  const root = "/investigator/reports/" + report.id;
  const [matches, setMatches] = useState(null);
  const [incidentId, setIncidentId] = useState("");
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const originalTime = localDateInput(report.observed_at);

  async function perform(action, callback) {
    setBusy(action);
    setError("");
    try {
      await callback();
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy("");
    }
  }

  function create(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const observed = form.get("observed_at");
    const latitude = form.get("latitude");
    const longitude = form.get("longitude");
    const body = {
      summary: form.get("summary"),
      description: form.get("description").trim() || null,
      location: form.get("location").trim() || null,
      borough: form.get("borough") || null,
      latitude: latitude === "" ? null : Number(latitude),
      longitude: longitude === "" ? null : Number(longitude),
    };
    if (observed !== originalTime) body.observed_at = observed ? new Date(observed).toISOString() : null;
    perform("create", async () => {
      const incident = await api(root + "/incident", { token, method: "POST", body });
      onSaved(incident, report.id);
    });
  }

  return (
    <>
      <div className="case-heading"><span className="panel-icon"><Icon name="report" size={20} /></span><h2>Report #{report.id}</h2></div>
      <dl className="facts">
        <div><dt>Observed</dt><dd>{dateLabel(report.observed_at)}</dd></div>
        <div><dt>Location</dt><dd>{report.location || "Unknown"}</dd></div>
      </dl>
      <h3>Original eyewitness account</h3>
      <blockquote>{report.account}</blockquote>
      {report.incident_id && <p role="status">Already assigned to incident #{report.incident_id}.</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {!report.incident_id && <fieldset disabled={Boolean(busy)}>
        <legend>Review and assign</legend>
        <section className="action-section">
          <h3 className="action-title"><Icon name="spark" size={18} />Similar incidents</h3>
          <p className="muted">Search sends an excerpt of the account and candidate incident summaries to Groq.</p>
          <button type="button" onClick={() => perform("search", async () => {
            setPreview(null);
            setMatches(null);
            setMatches(await api(root + "/matches", { token, method: "POST" }));
          })}><Icon name="search" size={17} />{busy === "search" ? "Generating matches…" : "Generate Similar Incidents"}</button>
          {matches?.matches.length === 0 && <p role="status">No relevant incidents found among {matches.candidate_count} candidates.</p>}
          {matches?.matches.map((match) => (
            <article className="match" key={match.incident_id}>
              <div className="split">
                <strong>Incident #{match.incident_id}</strong>
                <span className="tag">{match.match_type === "possible_same_incident" ? "Possible same event" : "Related event"} · {match.relevance} relevance</span>
              </div>
              <p>{match.location || "Unknown location"} · {dateLabel(match.observed_at)}</p>
              <p>{match.summary}</p>
              {match.description && <p>{match.description}</p>}
              <p className="muted">Match reason: {match.reason}</p>
              <button type="button" className="secondary" onClick={() => {
                setIncidentId(String(match.incident_id));
                setPreview(null);
                perform("preview", async () => setPreview(await api("/investigator/incidents/" + match.incident_id, { token })));
              }}>Review incident #{match.incident_id}</button>
            </article>
          ))}
          {preview && <article className="match">
            <h4>Incident #{preview.id} · Source reports</h4>
            {preview.reports.map((source) => <div key={source.id}><strong>Report #{source.id}</strong><blockquote>{source.account}</blockquote></div>)}
          </article>}
          <form onSubmit={(event) => {
            event.preventDefault();
            perform("attach", async () => {
              const incident = await api(root + "/incident", { token, method: "PUT", body: { incident_id: Number(incidentId) } });
              onSaved(incident, report.id);
            });
          }}>
            <label>Existing incident ID
              <input type="number" min="1" max="2147483647" value={incidentId}
                onChange={(event) => { setIncidentId(event.target.value); setPreview(null); }} required />
            </label>
            <button className="secondary">Attach to existing incident</button>
          </form>
        </section>
        <section className="action-section">
          <h3 className="action-title"><Icon name="plus" size={19} />Create a new incident</h3>
          <form onSubmit={create}>
            <label>Incident description<textarea name="description" rows="3" maxLength="20000" /></label>
            <label>Investigator summary<textarea name="summary" rows="4" maxLength="20000" required /></label>
            <div className="form-row">
              <label>Incident location<input name="location" defaultValue={report.location || ""} maxLength="250" /></label>
              <label>Incident date and time<input name="observed_at" type="datetime-local" defaultValue={originalTime} /></label>
            </div>
            <label>NYC borough<select name="borough" defaultValue="">
              <option value="">Unknown</option>
              {["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"].map((name) => <option key={name}>{name}</option>)}
            </select></label>
            <div className="form-row">
              <label>Latitude, if known<input name="latitude" type="number" step="any" min="40.45" max="40.95" /></label>
              <label>Longitude, if known<input name="longitude" type="number" step="any" min="-74.27" max="-73.68" /></label>
            </div>
            <button>Create incident and attach report</button>
          </form>
        </section>
      </fieldset>}
    </>
  );
}
