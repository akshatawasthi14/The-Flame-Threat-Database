import React, { useEffect, useState } from "react";

import { api } from "../services/api.js";
import { dateLabel } from "../utils/dates.js";
import { AnalystCase } from "./AnalystCase.jsx";
import { EmptyState, Icon, PanelHeading, revealOnMobile, WorkspaceHeader } from "../components/WorkspaceUI.jsx";

const PAGE_SIZE = 25;
const STATUS = {
  awaiting_analysis: "New incident",
  needs_reassessment: "New evidence",
  reviewed: "Reviewed",
};

export function Analyst({ token }) {
  const [filter, setFilter] = useState("pending");
  const [offset, setOffset] = useState(0);
  const [queue, setQueue] = useState(null);
  const [selected, setSelected] = useState(null);
  const [incident, setIncident] = useState(null);
  const [revision, setRevision] = useState(0);
  const [queueError, setQueueError] = useState("");
  const [caseError, setCaseError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    api(`/analyst/incidents?state=${filter}&offset=${offset}&limit=${PAGE_SIZE}`,
      { token, signal: controller.signal })
      .then(setQueue)
      .catch((error) => { if (!controller.signal.aborted) setQueueError(error.message); });
    return () => controller.abort();
  }, [filter, offset, revision, token]);

  useEffect(() => {
    if (selected === null) return;
    const controller = new AbortController();
    api("/analyst/incidents/" + selected, { token, signal: controller.signal })
      .then(setIncident)
      .catch((error) => { if (!controller.signal.aborted) setCaseError(error.message); });
    return () => controller.abort();
  }, [selected, revision, token]);

  function refresh() {
    setQueueError("");
    setCaseError("");
    setRevision((value) => value + 1);
  }

  return (
    <main className="workspace">
      <WorkspaceHeader title="Analyst review" description="Assess incident severity, compare historical evidence, and review villain links." />
      <div className="workspace-grid">
        <aside className="queue panel" id="incident-queue" aria-label="Incident queue">
          <PanelHeading icon="stack" title="Incidents">
            <button className="icon-button" type="button" aria-label="Refresh incidents" title="Refresh incidents" onClick={refresh}><Icon name="refresh" size={18} /></button>
          </PanelHeading>
          <label>Queue view
            <select value={filter} onChange={(event) => {
              setQueue(null);
              setQueueError("");
              setOffset(0);
              setFilter(event.target.value);
            }}>
              <option value="pending">Awaiting review</option>
              <option value="reviewed">Reviewed</option>
              <option value="all">All incidents</option>
            </select>
          </label>
          {queueError && <p className="error" role="alert">{queueError}</p>}
          {!queue && !queueError && <p role="status">Loading incidents…</p>}
          {queue?.length === 0 && <EmptyState title="No incidents in this view" description="Choose another queue view to see other incidents." />}
          {queue?.length > 0 && <div className="record-list">{queue.map((item) => (
            <button key={item.id} className="queue-item" aria-pressed={selected === item.id}
              onClick={() => {
                revealOnMobile("incident-review");
                if (selected === item.id) { refresh(); return; }
                setIncident(null);
                setCaseError("");
                setSelected(item.id);
              }}>
              <span className="queue-top"><strong>Incident #{item.id}</strong><span className={`badge ${item.status === "needs_reassessment" ? "badge-warning" : ""}`}>{STATUS[item.status] || item.status}</span></span>
              <span className="queue-description">{item.summary}</span>
              <small><Icon name="pin" size={14} />{item.location || "Unknown location"}</small>
              <small><Icon name="clock" size={14} />{dateLabel(item.evidence_updated_at)}</small>
            </button>
          ))}</div>}
          <div className="split">
            {offset > 0 && <button className="secondary" onClick={() => { setQueue(null); setOffset(offset - PAGE_SIZE); }}>Previous</button>}
            {queue?.length === PAGE_SIZE && <button className="secondary" onClick={() => { setQueue(null); setOffset(offset + PAGE_SIZE); }}>Next</button>}
          </div>
        </aside>
        <section className="panel detail" id="incident-review" aria-label="Incident review">
          {caseError && <p className="error" role="alert">{caseError}</p>}
          {incident ? (
            <AnalystCase key={incident.id + ":" + incident.evidence_revision} incident={incident} token={token}
              statusLabel={STATUS[incident.status]} refresh={refresh} />
          ) : <EmptyState icon="activity" title={selected === null ? "Select an incident" : "Opening incident…"}
                description={selected === null ? "Open a case to inspect its sources and begin review." : null} />}
        </section>
      </div>
    </main>
  );
}
