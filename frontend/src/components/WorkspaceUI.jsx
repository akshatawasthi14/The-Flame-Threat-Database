import React from "react";

const shapes = {
  flame: <path d="M12 2c1 4-2 5-2 8 0 1.4.7 2.4 1.8 3.1.2-2 1.6-3 3.4-4.2 2 2.2 3.8 4.3 3.8 7.2a7 7 0 0 1-14 0c0-3.6 2.2-5.6 4.3-7.9C11 6.2 12 4.5 12 2Z" />,
  report: <><path d="M8 3h7l4 4v14H5V3h3Zm6 0v5h5M8 12h8m-8 4h8" /></>,
  search: <><circle cx="10.7" cy="10.7" r="6.7" /><path d="m16 16 4.5 4.5" /></>,
  activity: <path d="M3 12h4l3-7 4 14 3-7h4" />,
  map: <><path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3V6Zm6-3v15m6-12v15" /></>,
  users: <><circle cx="9" cy="8" r="3" /><path d="M3 20v-2a5 5 0 0 1 5-5h2a5 5 0 0 1 5 5v2m1-15a3 3 0 0 1 0 6m4 9v-2a5 5 0 0 0-3-4.6" /></>,
  arrow: <path d="M4 12h15m-6-6 6 6-6 6" />,
  chevron: <path d="m9 6 6 6-6 6" />,
  signout: <path d="M10 17l5-5-5-5m5 5H3m11-8h6v16h-6" />,
  eye: <><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6Z" /><circle cx="12" cy="12" r="2.3" /></>,
  eyeOff: <><path d="m3 3 18 18M10.5 6.1 12 6c6.5 0 10 6 10 6a16 16 0 0 1-3 3.3M6 7.8A16 16 0 0 0 2 12s3.5 6 10 6c1.5 0 2.8-.3 4-.8" /></>,
  refresh: <><path d="M20 8a8 8 0 1 0 0 8m0-13v5h-5" /></>,
  pin: <><path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z" /><circle cx="12" cy="10" r="2.5" /></>,
  clock: <><circle cx="12" cy="12" r="8.5" /><path d="M12 7v5l3 2" /></>,
  stack: <path d="m12 3 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 16l9 5 9-5" />,
  plus: <path d="M12 5v14m-7-7h14" />,
  spark: <path d="m12 2 2.4 7.6L22 12l-7.6 2.4L12 22l-2.4-7.6L2 12l7.6-2.4L12 2Z" />,
  lock: <><rect x="5" y="10" width="14" height="11" rx="2" /><path d="M8 10V7a4 4 0 1 1 8 0v3m-4 4v3" /></>,
};

export function Icon({ name, size = 20 }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
    {shapes[name]}
  </svg>;
}

export function Brand() {
  return <div className="brand" aria-label="Flame Threat Database">
    <span className="brand-mark"><Icon name="flame" size={24} /></span>
    <span><strong>FLAME</strong><small>THREAT DATABASE</small></span>
  </div>;
}

export function WorkspaceHeader({ title, description, children }) {
  return <header className="workspace-heading" id="workspace-top" tabIndex={-1}>
    <div><h1>{title}</h1><p>{description}</p></div>
    {children && <div className="workspace-heading-actions">{children}</div>}
  </header>;
}

export function revealOnMobile(id) {
  if (window.matchMedia("(max-width: 640px)").matches) {
    document.getElementById(id)?.scrollIntoView({ block: "start" });
  }
}

export function PanelHeading({ icon, title, children }) {
  return <div className="panel-heading">
    <div className="panel-title"><span className="panel-icon"><Icon name={icon} size={18} /></span><h2>{title}</h2></div>
    {children}
  </div>;
}

export function EmptyState({ icon = "stack", title, description }) {
  return <div className="empty-state">
    <span className="empty-icon"><Icon name={icon} size={26} /></span>
    <strong>{title}</strong>
    {description && <p>{description}</p>}
  </div>;
}
