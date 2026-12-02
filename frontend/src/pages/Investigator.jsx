import React, { useEffect, useState } from "react";

import { api } from "../services/api.js";
import { dateLabel } from "../utils/dates.js";
import { ReportWorkspace } from "./ReportWorkspace.jsx";

const PAGE_SIZE = 25;

export function Investigator({ token }) {
  const [queue, setQueue] = useState([]);
  const [cursor, setCursor] = useState(null);
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [queueError, setQueueError] = useState("");
  const [report, setReport] = useState(null);
  const [openedId, setOpenedId] = useState(null);
  const [openRevision, setOpenRevision] = useState(0);
  const [reportError, setReportError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const before = cursor ? "&before_id=" + cursor : "";
    api("/investigator/reports?limit=" + PAGE_SIZE + before, { token, signal: controller.signal })
      .then(setQueue)
      .catch((error) => { if (error.name !== "AbortError") setQueueError(error.message); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [token, cursor, revision]);

  useEffect(() => {
    if (openedId === null) return;
    const controller = new AbortController();
    api("/investigator/reports/" + openedId, { token, signal: controller.signal })
      .then(setReport)
      .catch((error) => { if (error.name !== "AbortError") setReportError(error.message); });
    return () => controller.abort();
  }, [openedId, openRevision, token]);

  function changePage(next) {
    setLoading(true);
    setQueueError("");
    setCursor(next);
    setRevision((value) => value + 1);
  }

  function openReport(id) {
    if (openedId === id && !reportError) return;
    setReport(null);
    setReportError("");
    setOpenedId(id);
    setOpenRevision((value) => value + 1);
    setNotice("");
  }

  function saved(incident, reportId) {
    setNotice("Report #" + reportId + " assigned to incident #" + incident.id + ".");
    setOpenedId((current) => current === reportId ? null : current);
    setReport((current) => current?.id === reportId ? null : current);
    changePage(null);
  }

  return (
    <main className="workspace">
      <h1>Investigator</h1>
      <div className="workspace-grid">
        <aside className="queue panel" aria-label="Report queue">
          <div className="split">
            <h2>Incoming reports</h2>
            <button className="secondary" onClick={() => changePage(null)}>Refresh</button>
          </div>
          {loading && <p role="status">Loading reports…</p>}
          {queueError && <p className="error" role="alert">{queueError}</p>}
          {!loading && !queueError && queue.length === 0 && <p>No unassigned reports on this page.</p>}
          {!loading && !queueError && queue.map((item) => (
            <button key={item.id} className="queue-item" aria-pressed={openedId === item.id}
              onClick={() => openReport(item.id)}>
              <strong>Report #{item.id} · {item.location || "Unknown location"}</strong>
              <span>{item.account.slice(0, 115)}</span>
              <small>Received {dateLabel(item.submitted_at)}</small>
            </button>
          ))}
          {!loading && !queueError && queue.length === PAGE_SIZE && (
            <button className="secondary" onClick={() => changePage(queue.at(-1).id)}>Older reports</button>
          )}
        </aside>
        <section className="panel detail" aria-label="Report workspace">
          {notice && <p role="status" className="notice">{notice}</p>}
          {reportError && <p className="error" role="alert">{reportError}</p>}
          {report
            ? <ReportWorkspace key={report.id} report={report} token={token} onSaved={saved} />
            : <h2>{openedId !== null && !reportError ? "Opening report…" : "Select an incoming report"}</h2>}
        </section>
      </div>
    </main>
  );
}
