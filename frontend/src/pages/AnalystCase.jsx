import React, { useState } from "react";

import { api } from "../services/api.js";
import { dateLabel } from "../utils/dates.js";
import { Icon } from "../components/WorkspaceUI.jsx";

const THREAT_LEVELS = ["Low", "Medium", "High", "Critical"];
const ABILITIES = ["unknown", "electromagnetic", "acoustic", "thermal", "gravitational", "optical", "cryogenic", "signal", "kinetic"];
const TYPES = ["other", "power_disruption", "structural_disturbance", "temperature_shift", "movement_anomaly", "visibility_disturbance", "signal_interference"];
const title = (value) => value.replaceAll("_", " ");
const percentage = (value) => Math.round(value * 100) + "%";

function Options({ values }) {
  return values.map((value) => <option key={value} value={value}>{title(value)}</option>);
}

function DecisionForm({ assessment, stale, onDecision }) {
  function submit(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const decision = event.nativeEvent.submitter?.value || "confirmed";
    onDecision({ decision, reason: form.get("reason"),
      ...(assessment && decision === "confirmed" ? { final_level: form.get("level") } : {}) });
  }

  return (
    <form onSubmit={submit}>
      {stale && <p className="muted">New evidence arrived. Generate a fresh suggestion to confirm this case.</p>}
      {assessment && <label>Final threat level
        <select name="level" defaultValue={assessment.suggested_level}><Options values={THREAT_LEVELS} /></select>
      </label>}
      <label>Review reason<textarea name="reason" rows="2" maxLength="2000" required /></label>
      <div className="button-row">
        <button value="confirmed" disabled={stale}>{assessment ? "Save assessment" : "Confirm villain link"}</button>
        <button className="secondary" value="rejected">Reject suggestion</button>
      </div>
    </form>
  );
}

export function AnalystCase({ incident, token, statusLabel, refresh }) {
  const root = "/analyst/incidents/" + incident.id;
  const [related, setRelated] = useState([]);
  const [relatedIds, setRelatedIds] = useState("");
  const [preview, setPreview] = useState(null);
  const [searchDone, setSearchDone] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function perform(action, callback) {
    setError("");
    setNotice("");
    setBusy(action);
    try { await callback(); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(""); }
  }

  function inspect(id) {
    setPreview(null);
    perform("preview", async () => setPreview(await api("/analyst/incidents/" + id, { token })));
  }

  function toggleRelated(id, enabled) {
    const selected = new Set(relatedIds.split(",").map((part) => part.trim()).filter(Boolean));
    if (enabled) selected.add(String(id)); else selected.delete(String(id));
    setRelatedIds([...selected].join(", "));
  }

  function classify(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const ids = relatedIds.split(",").map((part) => part.trim()).filter(Boolean);
    if (ids.some((value) => !/^\d+$/.test(value))) {
      setError("Enter related incident IDs as comma-separated numbers.");
      return;
    }
    const body = {
      evidence_revision: incident.evidence_revision,
      impact_level: Number(form.get("impact_level")),
      energy_intensity: Number(form.get("energy_intensity")),
      source_reliability: Number(form.get("source_reliability")),
      ability_category: form.get("ability_category"),
      incident_type: form.get("incident_type"),
      related_incident_ids: ids.map(Number),
      verified_report_ids: form.getAll("verified").map(Number),
    };
    perform("classification", async () => {
      await api(root + "/assessments", { token, method: "POST", body });
      setNotice("Threat suggestion saved for review.");
      refresh();
    });
  }

  async function sendDecision(path, body, message) {
    await api(root + path, { token, method: "POST", body });
    setNotice(message);
    refresh();
  }

  return (
    <>
      <div className="split case-heading">
        <div className="panel-title"><span className="panel-icon"><Icon name="activity" size={20} /></span><h2>Incident #{incident.id}</h2></div>
        <span className="tag">{statusLabel || incident.status} · Evidence revision {incident.evidence_revision}</span>
      </div>
      <dl className="facts">
        <div><dt>Observed</dt><dd>{dateLabel(incident.observed_at)}</dd></div>
        <div><dt>Location</dt><dd>{incident.location || "Unknown"}</dd></div>
        <div><dt>Last approved level</dt><dd>{incident.threat_level || "Awaiting assessment"}</dd></div>
        <div><dt>Witness accounts</dt><dd>{incident.reports.length}</dd></div>
      </dl>
      <h3>Investigator summary</h3>
      {incident.status === "needs_reassessment" && incident.reassessment_reason
        && <p className="notice">Leader requested reassessment. {incident.reassessment_reason}</p>}
      <p>{incident.summary}</p>
      {incident.description && <p>{incident.description}</p>}
      {incident.reports.map((report) => <details key={report.id} className="match">
        <summary>Report #{report.id} · {dateLabel(report.observed_at)}</summary>
        <blockquote>{report.account}</blockquote>
      </details>)}
      {notice && <p className="notice" role="status">{notice}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <fieldset disabled={Boolean(busy)}>
        <legend>Review actions</legend>
        <section className="action-section">
          <h3 className="action-title"><Icon name="activity" size={19} />Threat classification</h3>
          <form onSubmit={classify}>
            <div className="form-row">
              <label>Impact (1–10)<input name="impact_level" type="number" min="1" max="10" required /></label>
              <label>Energy intensity (0–10)<input name="energy_intensity" type="number" min="0" max="10" step="0.1" required /></label>
              <label>Source reliability (0–1)<input name="source_reliability" type="number" min="0" max="1" step="0.01" required /></label>
              <label>Ability category<select name="ability_category"><Options values={ABILITIES} /></select></label>
              <label>Incident type<select name="incident_type"><Options values={TYPES} /></select></label>
              <label>Related incident IDs (distinct events)
                <input value={relatedIds} onChange={(event) => setRelatedIds(event.target.value)} placeholder="12, 34" />
              </label>
            </div>
            {incident.reports.length > 0 && <div>
              <h4>Verified source reports</h4>
              {incident.reports.map((report) => <label className="checkbox" key={report.id}>
                <input name="verified" value={report.id} type="checkbox" /> Report #{report.id}
              </label>)}
            </div>}
            <button>{busy === "classification" ? "Classifying…" : "Generate threat suggestion"}</button>
          </form>
          <h4>Assessment history</h4>
          {incident.assessments.length === 0 && <p>No assessments yet.</p>}
          {incident.assessments.map((assessment) => <article className="match" key={assessment.id}>
            <strong>{assessment.final_level || assessment.suggested_level} · {assessment.status}</strong>
            <p>Model suggested {assessment.suggested_level} at {percentage(assessment.confidence)} confidence.
              Evidence revision {assessment.evidence_revision}.</p>
            <p className="muted">{assessment.features.previous_related_incidents} related events · {assessment.features.incident_frequency_7d} in the previous seven days · {assessment.features.verified_evidence_count} verified reports</p>
            {assessment.reason && <p>{assessment.reason}</p>}
            {assessment.status === "suggested" && <DecisionForm assessment={assessment}
              stale={assessment.evidence_revision !== incident.evidence_revision}
              onDecision={(body) => perform("review", () => sendDecision(
                "/assessments/" + assessment.id + "/review", body, "Assessment review saved."
              ))} />}
          </article>)}
        </section>
        <section className="action-section">
          <h3 className="action-title"><Icon name="search" size={19} />Villain linking</h3>
          <p className="muted">Current disposition · {title(incident.current_linking_status)}{incident.link_review_reason ? " · " + incident.link_review_reason : ""}</p>
          <p className="muted">Search sends excerpts, candidate incidents, and villain dossiers to Groq.</p>
          <button type="button" onClick={() => perform("linking", async () => {
            const result = await api(root + "/link-suggestions", {
              token, method: "POST", body: { evidence_revision: incident.evidence_revision },
            });
            setRelated(result.related_incidents);
            setSearchDone(true);
            setNotice(result.links.length ? "Villain suggestions saved for review." : "No new supported villain suggestions.");
            refresh();
          })}><Icon name="spark" size={17} />{busy === "linking" ? "Searching evidence…" : "Find related incidents and villains"}</button>
          {searchDone && !related.length && <p>No related incidents were returned.</p>}
          {related.map((match) => <article className="match" key={match.incident_id}>
            <div className="split"><strong>Incident #{match.incident_id}</strong><span className="tag">{title(match.match_type)}</span></div>
            <p>{match.summary}</p><p className="muted">{match.reason}</p>
            <div className="button-row">
              <button type="button" className="secondary" onClick={() => inspect(match.incident_id)}>Read incident #{match.incident_id}</button>
              {match.match_type !== "possible_same_incident" && <label className="checkbox">
                <input type="checkbox" checked={relatedIds.split(",").map((value) => value.trim()).includes(String(match.incident_id))}
                  onChange={(event) => toggleRelated(match.incident_id, event.target.checked)} /> Use in assessment
              </label>}
            </div>
          </article>)}
          {preview && <article className="match">
            <h4>Evidence from incident #{preview.id}</h4><p>{preview.summary}</p>
            {preview.reports.map((source) => <div key={source.id}><strong>Report #{source.id}</strong><blockquote>{source.account}</blockquote></div>)}
          </article>}
          {incident.links.map((link) => <article className="match" key={link.id}>
            <div className="split"><strong>{link.villain.name}</strong><span className="tag">{link.status} · Evidence revision {link.evidence_revision}</span></div>
            <p>{link.villain.characteristics}</p>
            <p className="muted">Abilities: {link.villain.abilities.join(", ")} · Status: {link.villain.status}</p>
            <p>{link.reason}</p>
            {link.evidence_incident_ids.length > 0 && <div className="button-row">
              {link.evidence_incident_ids.map((id) => <button type="button" key={id} className="secondary" onClick={() => inspect(id)}>Evidence incident #{id}</button>)}
            </div>}
            {link.evidence_report_ids.length > 0 && <p className="muted">Source reports: {link.evidence_report_ids.map((id) => "#" + id).join(", ")}</p>}
            {link.review_reason && <p>{link.review_reason}</p>}
            {link.status === "suggested" && <DecisionForm stale={link.evidence_revision !== incident.evidence_revision}
              onDecision={(body) => perform("review", () => sendDecision(
                "/links/" + link.id + "/review", body, "Villain link review saved."
              ))} />}
          </article>)}
          <form onSubmit={(event) => {
            event.preventDefault();
            const fields = Object.fromEntries(new FormData(event.currentTarget));
            perform("disposition", async () => {
              await api(root + "/linking-status", { token, method: "PUT",
                body: { ...fields, evidence_revision: incident.evidence_revision } });
              setNotice("Linking status saved.");
              refresh();
            });
          }}>
            <label>Linking disposition<select name="status" defaultValue="unknown">
              <option value="unknown">Villain unknown · await more evidence</option>
              <option value="unlinked">Unlinked · reviewed without an association</option>
              {incident.links.some((link) => link.status === "confirmed")
                && <option value="linked">Linked · reaffirm confirmed association</option>}
            </select></label>
            <label>Linking reason<textarea name="reason" maxLength="2000" rows="2" required /></label>
            <button className="secondary">Save linking status</button>
          </form>
        </section>
      </fieldset>
    </>
  );
}
