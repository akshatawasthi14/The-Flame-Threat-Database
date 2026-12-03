import React, { useEffect, useState } from "react";

import { api } from "../services/api.js";
import { dateLabel } from "../utils/dates.js";
import { ReportWorkspace } from "./ReportWorkspace.jsx";
import { EmptyState, Icon, PanelHeading, revealOnMobile, WorkspaceHeader } from "../components/WorkspaceUI.jsx";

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
    revealOnMobile("report-detail");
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
      <WorkspaceHeader title="Investigator" description="Review incoming eyewitness reports and assign them to the right incident." />
      <div className="workspace-grid">
        <aside className="queue panel" id="report-queue" aria-label="Report queue">
          <PanelHeading icon="report" title="Incoming reports">
            <button className="icon-button" aria-label="Refresh reports" title="Refresh reports" onClick={() => changePage(null)}><Icon name="refresh" size={18} /></button>
          </PanelHeading>
          {loading && <p role="status">Loading reports…</p>}
          {queueError && <p className="error" role="alert">{queueError}</p>}
          {!loading && !queueError && queue.length === 0 && <EmptyState icon="report" title="Queue is clear" description="Unassigned reports will appear here." />}
          {!loading && !queueError && queue.length > 0 && <div className="record-list">{queue.map((item) => (
            <button key={item.id} className="queue-item" aria-pressed={openedId === item.id}
              onClick={() => openReport(item.id)}>
              <span className="queue-top"><strong>Report #{item.id}</strong><span className="queue-arrow"><Icon name="chevron" size={15} /></span></span>
              <span className="queue-description">{item.account}</span>
              <small><Icon name="pin" size={14} />{item.location || "Unknown location"}</small>
              <small><Icon name="clock" size={14} />Received {dateLabel(item.submitted_at)}</small>
            </button>
          ))}</div>}
          {!loading && !queueError && queue.length === PAGE_SIZE && (
            <button className="secondary" onClick={() => changePage(queue.at(-1).id)}>Older reports</button>
          )}
        </aside>
        <section className="panel detail" id="report-detail" aria-label="Report workspace">
          {notice && <p role="status" className="notice">{notice}</p>}
          {reportError && <p className="error" role="alert">{reportError}</p>}
          {report
            ? <ReportWorkspace key={report.id} report={report} token={token} onSaved={saved} />
            : <EmptyState icon="search" title={openedId !== null && !reportError ? "Opening report…" : "Select an incoming report"}
                description={openedId === null ? "Open an account to review its evidence and find related incidents." : null} />}
        </section>
      </div>
    </main>
  );
}
