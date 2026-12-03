import React, { useEffect, useRef, useState } from "react";

import { IncidentMap } from "../components/IncidentMap.jsx";
import { EmptyState, Icon, PanelHeading, WorkspaceHeader } from "../components/WorkspaceUI.jsx";
import { api } from "../services/api.js";
import { dateLabel } from "../utils/dates.js";
import { useResource } from "../utils/useResource.js";

const PAGE_SIZE = 20;
const LEAD_SIZE = 10;
const INITIAL = { q: "", borough: "", threat_level: "", linking_status: "", review: "", from: "", through: "", order: "newest" };
const BOROUGHS = ["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"];
const LEVELS = ["Low", "Medium", "High", "Critical"];
const LINKING = { linked: "Linked", unlinked: "Unlinked", unknown: "Villain unknown", pending: "Linking pending" };

function queryString(filters, villain) {
  const search = new URLSearchParams();
  for (const field of ["q", "borough", "threat_level", "linking_status", "review"]) {
    if (filters[field]?.trim()) search.set(field, filters[field].trim());
  }
  if (filters.from) search.set("observed_from", new Date(filters.from + "T00:00:00").toISOString());
  if (filters.through) {
    const following = new Date(filters.through + "T00:00:00");
    following.setDate(following.getDate() + 1);
    search.set("observed_until", following.toISOString());
  }
  if (villain) search.set("villain_id", villain.id);
  return search;
}

function Threat({ incident }) {
  return incident.threat_level ? (
    <span className={"badge severity-" + incident.threat_level.toLowerCase()}>
      {incident.threat_level}{!incident.classification_current && " · prior"}
    </span>
  ) : <span className="badge">Unclassified</span>;
}

function Progress({ incident }) {
  if (incident.needs_reassessment) return <span className="badge severity-medium">Reassessment</span>;
  if (incident.analyst_reviewed) return <span className="badge severity-low">Analyst reviewed</span>;
  return <span className="badge">{incident.classification_current ? "Linking pending" : "Awaiting classification"}</span>;
}

function ResourceState({ resource, label }) {
  if (resource.error) return <p className="error" role="alert">{resource.error}</p>;
  return !resource.data ? <p role="status">Loading {label}…</p> : null;
}

function Metric({ icon, label, value, tone }) {
  return <div className={`metric${tone ? ` metric-${tone}` : ""}`}>
    <span className="metric-icon"><Icon name={icon} size={20} /></span>
    <div><span className="metric-label">{label}</span><strong className="metric-value">{value == null ? "—" : value.toLocaleString()}</strong></div>
  </div>;
}

function IncidentReview({ incident, token, changed }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function request(event) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError("");
    try {
      await api(`/leader/incidents/${incident.id}/reassessment`, {
        token, method: "POST", body: { reason: new FormData(form).get("reason") },
      });
      changed();
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }

  return (
    <>
      <div className="split"><h2>Incident #{incident.id}</h2><Progress incident={incident.review} /></div>
      <p>{incident.review.borough || "Borough unknown"} · {incident.location || "Unknown location"} · {dateLabel(incident.observed_at)}</p>
      <div className="button-row"><Threat incident={incident.review} /><span className="badge">{LINKING[incident.review.linking_status]}</span></div>
      <h3>Investigator summary</h3><p>{incident.summary}</p>
      {incident.description && <p>{incident.description}</p>}
      {incident.linking_reason && <p className="muted">Last linking decision · {incident.linking_reason}</p>}
      {incident.reassessment_reason && <p className="notice">Leader request · {incident.reassessment_reason}</p>}
      <h3>Witness accounts</h3>
      {incident.reports.length === 0 && <p>No witness accounts are attached.</p>}
      {incident.reports.map((report) => <details className="match" key={report.id}>
        <summary>Report #{report.id} · {dateLabel(report.observed_at)}</summary>
        <blockquote>{report.account}</blockquote>
      </details>)}
      <h3>Approved threat assessments</h3>
      {incident.assessments.length === 0 && <p>No authored assessment entries are available.</p>}
      {incident.assessments.map((item) => <article className="match" key={item.id}>
        <strong>{item.final_level} · Evidence revision {item.evidence_revision}</strong>
        <p>{item.reason}</p><small>{dateLabel(item.reviewed_at)}</small>
      </article>)}
      <h3>Confirmed link history</h3>
      {incident.confirmed_links.length === 0 && <p>No confirmed links on record.</p>}
      {incident.confirmed_links.map((link) => <article className="match" key={link.id}>
        <strong>{link.villain.name}</strong>
        <p>{link.review_reason || link.reason}</p>
        <small>Evidence revision {link.evidence_revision} · {dateLabel(link.reviewed_at)}</small>
      </article>)}
      <form onSubmit={request} className="action-section">
        <label>Reason for reassessment<textarea name="reason" maxLength="2000" rows="2" required /></label>
        {error && <p className="error" role="alert">{error}</p>}
        <button disabled={busy}>{busy ? "Requesting…" : "Request reassessment"}</button>
      </form>
    </>
  );
}

export function Dashboard({ token }) {
  const [draft, setDraft] = useState(INITIAL);
  const [filters, setFilters] = useState(INITIAL);
  const [villainFilter, setVillain] = useState(null);
  const [offset, setOffset] = useState(0);
  const [leadOffset, setLeadOffset] = useState(0);
  const [leadSearch, setLeadSearch] = useState("");
  const [selected, setSelected] = useState(null);
  const [revision, setRevision] = useState(0);
  const [notice, setNotice] = useState("");
  const [filterError, setFilterError] = useState("");
  const detailSection = useRef(null);
  const query = queryString(filters, villainFilter);
  const cases = useResource(`/leader/incidents?${query}&order=${filters.order}&offset=${offset}&limit=${PAGE_SIZE}`, token, revision);
  const map = useResource("/leader/heatmap?" + query, token, revision);
  const leads = useResource(`/leader/villains?q=${encodeURIComponent(leadSearch)}&offset=${leadOffset}&limit=${LEAD_SIZE}`, token, revision);
  const villainProfile = useResource(villainFilter ? "/leader/villains/" + villainFilter.id : null, token, revision);
  const detail = useResource(selected ? "/leader/incidents/" + selected : null, token, revision);

  useEffect(() => {
    if (selected !== null) detailSection.current?.scrollIntoView({ block: "start" });
  }, [selected]);

  function apply(event) {
    event.preventDefault();
    if (draft.from && draft.through && draft.from > draft.through) {
      setFilterError("The start date must be on or before the end date.");
      return;
    }
    setFilterError("");
    setFilters(draft);
    setOffset(0);
  }

  function selectVillain(villain) {
    setVillain(villain);
    setOffset(0);
  }

  function choose(id) {
    setSelected(id);
    setNotice("");
  }

  return (
    <main className="workspace leader">
      <WorkspaceHeader title="Leader dashboard" description="Track incidents across New York City, investigate leads, and request reassessment.">
        <button className="secondary" onClick={() => setRevision((value) => value + 1)}><Icon name="refresh" size={17} />Refresh dashboard</button>
      </WorkspaceHeader>
      <section className="metrics" aria-label="Incident overview">
        <Metric icon="stack" label="Matching incidents" value={cases.data?.total} />
        <Metric icon="pin" label="Mapped incidents" value={map.data?.points.length} tone="green" />
        <Metric icon="activity" label="High or critical on map" value={map.data?.points.filter((point) => point.band === "high").length} tone="hot" />
      </section>
      <div className="leader-grid">
        <section className="panel map-panel" id="heat-map" aria-label="Incident heat map">
          <PanelHeading icon="map" title="New York City heat map" />
          <ResourceState resource={map} label="map data" />
          <IncidentMap data={map.data} onSelect={choose} />
        </section>
        <section className="panel" id="villain-leads" aria-label="Villain leads">
          <PanelHeading icon="users" title="Villain leads" />
          <label>Search villain name<input value={leadSearch} maxLength="100" placeholder="Search profiles"
            onChange={(event) => { setLeadSearch(event.target.value); setLeadOffset(0); }} /></label>
          <ResourceState resource={leads} label="villain leads" />
          {leads.data?.leads.length === 0 && <EmptyState icon="search" title="No matching profiles" />}
          <div className="record-list lead-list">
            {leads.data?.leads.map(({ villain, incident_count, current_incident_count, latest_observed_at }) => (
              <button key={villain.id} className="queue-item" onClick={() => selectVillain(villain)}
                aria-pressed={villainFilter?.id === villain.id}>
                <span className="queue-top"><strong>{villain.name}</strong><Icon name="chevron" size={15} /></span>
                <span className="queue-description">{incident_count} linked {incident_count === 1 ? "incident" : "incidents"} · {current_incident_count} current</span>
                {latest_observed_at && <small>Latest observed {dateLabel(latest_observed_at)}</small>}
              </button>
            ))}
          </div>
          <div className="button-row pagination">
            {leadOffset > 0 && <button className="secondary" onClick={() => setLeadOffset(leadOffset - LEAD_SIZE)}>Previous villains</button>}
            {leads.data && leadOffset + LEAD_SIZE < leads.data.total &&
              <button className="secondary" onClick={() => setLeadOffset(leadOffset + LEAD_SIZE)}>More villains</button>}
          </div>
        </section>
      </div>
      <section className="panel incident-list" id="incident-list" aria-label="Incident list">
        <PanelHeading icon="report" title="Incident list">{cases.data && <span className="count-badge">
          {cases.data.total} {cases.data.total === 1 ? "incident" : "incidents"}
        </span>}</PanelHeading>
        {villainFilter && <div className="notice split">
          <span>Showing incidents linked to {villainFilter.name}</span>
          <button className="secondary" type="button" onClick={() => selectVillain(null)}>Clear villain</button>
        </div>}
        {villainFilter && <ResourceState resource={villainProfile} label="villain profile" />}
        {villainProfile.data && <article className="match">
          <h3>{villainProfile.data.villain.name}</h3>
          <p>{villainProfile.data.villain.characteristics}</p>
          <dl className="facts">
            <div><dt>Abilities</dt><dd>{villainProfile.data.villain.abilities.join(", ") || "Unknown"}</dd></div>
            <div><dt>Status</dt><dd>{villainProfile.data.villain.status}</dd></div>
            <div><dt>Last known location</dt><dd>{villainProfile.data.villain.last_location || "Unknown"}</dd></div>
            <div><dt>Most recent linked incident</dt><dd>{dateLabel(villainProfile.data.latest_observed_at)}</dd></div>
          </dl>
        </article>}
        <form className="leader-filters" onSubmit={apply}>
          <label>Location contains<input maxLength="250" value={draft.q} onChange={(e) => setDraft({ ...draft, q: e.target.value })} /></label>
          <label>Borough<select value={draft.borough} onChange={(e) => setDraft({ ...draft, borough: e.target.value })}>
            <option value="">All boroughs</option>{BOROUGHS.map((name) => <option key={name}>{name}</option>)}
          </select></label>
          <label>Threat level<select value={draft.threat_level} onChange={(e) => setDraft({ ...draft, threat_level: e.target.value })}>
            <option value="">All levels</option>{LEVELS.map((name) => <option key={name}>{name}</option>)}
          </select></label>
          <label>Villain status<select value={draft.linking_status} onChange={(e) => setDraft({ ...draft, linking_status: e.target.value })}>
            <option value="">All link states</option>{Object.entries(LINKING).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
          </select></label>
          <label>Review status<select value={draft.review} onChange={(e) => setDraft({ ...draft, review: e.target.value })}>
            <option value="">All review states</option><option value="reviewed">Analyst reviewed</option>
            <option value="pending">Awaiting review</option><option value="reassessment">Reassessment</option>
          </select></label>
          <label>Sort by incident time<select value={draft.order} onChange={(e) => setDraft({ ...draft, order: e.target.value })}>
            <option value="newest">Newest first</option><option value="oldest">Oldest first</option>
          </select></label>
          <label>Observed from<input type="date" value={draft.from} onChange={(e) => setDraft({ ...draft, from: e.target.value })} /></label>
          <label>Observed through<input type="date" value={draft.through} onChange={(e) => setDraft({ ...draft, through: e.target.value })} /></label>
          {filterError && <p className="error" role="alert">{filterError}</p>}
          <div className="button-row"><button>Apply filters</button><button type="button" className="secondary" onClick={() => {
            setDraft(INITIAL); setFilters(INITIAL); setFilterError(""); selectVillain(null);
          }}>Reset filters</button></div>
        </form>
        <ResourceState resource={cases} label="incidents" />
        {cases.data?.incidents.length === 0 && <EmptyState icon="search" title="No incidents match these filters" description="Adjust the filters to broaden your search." />}
        {cases.data?.incidents.length > 0 && <div className="table-wrap"><table>
          <thead><tr><th>Incident</th><th>Observed</th><th>Place</th><th>Threat</th><th>Review</th><th>Villain status</th></tr></thead>
          <tbody>{cases.data.incidents.map((row) => (
            <tr key={row.id}>
              <td><button className="text-button" onClick={() => choose(row.id)}>Incident #{row.id}</button><span className="table-summary">{row.summary}</span></td>
              <td>{dateLabel(row.observed_at)}</td><td>{row.location || row.borough || "Unknown"}</td>
              <td><Threat incident={row} /></td><td><Progress incident={row} /></td>
              <td>{LINKING[row.linking_status]}{row.villains.map((villain) => (
                <div key={villain.id}><button className="text-button" onClick={() => selectVillain(villain)}>{villain.name}</button>
                  {!villain.current && <small> · prior link</small>}</div>
              ))}</td>
            </tr>
          ))}</tbody>
        </table></div>}
        <div className="button-row pagination">
          {offset > 0 && <button className="secondary" onClick={() => setOffset(offset - PAGE_SIZE)}>Previous incidents</button>}
          {cases.data && offset + PAGE_SIZE < cases.data.total && <button className="secondary" onClick={() => setOffset(offset + PAGE_SIZE)}>More incidents</button>}
        </div>
      </section>
      {selected && <section className="panel" aria-label="Selected incident" ref={detailSection}>
        {notice && <p className="notice" role="status">{notice}</p>}
        <ResourceState resource={detail} label="incident detail" />
        {detail.data && <IncidentReview key={selected} incident={detail.data} token={token} changed={() => {
          setNotice("Reassessment requested.");
          setRevision((value) => value + 1);
        }} />}
      </section>}
    </main>
  );
}
