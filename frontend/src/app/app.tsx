import { Link, NavLink, Route, Routes } from "react-router-dom";
import { DiagnosticsPage } from "../features/diagnostics/page";
import { NewProjectPage } from "../features/projects/new/page";
import { ResourceStatus } from "../components/shared/resource-status";
import { Button } from "../components/ui/button";
import { IMPORT_AUTHORIZATION_NOTICE } from "../lib/generated";

export function Dashboard() {
  return <section className="max-w-3xl"><p className="eyebrow">PROJECT FOUNDATION</p>
    <h1>Your local editing workspace</h1>
    <p className="mt-4 text-muted">ClipForge runs on your machine. The foundation is being built; importing, editing and exporting video arrive in later phases.</p>
    <aside className="panel mt-8" aria-label="Import permissions"><h2>Import permissions</h2><p className="mt-2 text-muted">{IMPORT_AUTHORIZATION_NOTICE}</p></aside>
    <div className="panel mt-8"><h2>Start a project</h2><p className="mb-6 mt-2 text-muted">Import an authorized YouTube video or upload a local file.</p>
      <Button asChild><Link to="/projects/new">New project</Link></Button></div>
    <div className="panel mt-8"><h2>Check your system first</h2><p className="mb-6 mt-2 text-muted">Review hardware and installed tools before processing media.</p>
      <Button variant="outline" asChild><Link to="/settings/diagnostics">System diagnostics</Link></Button></div>
  </section>;
}

import { HealthStatus } from "../components/shared/health-status";
import { useNavigation } from "../stores/navigation";

export function App() {
  const expanded = useNavigation((state) => state.expanded);
  const toggle = useNavigation((state) => state.toggle);
  return <div className={`app-shell ${expanded ? "" : "nav-collapsed"}`}><a className="skip-link" href="#content">Skip to content</a>
    <header className="topbar"><Link to="/" className="brand">ClipForge <span className="text-muted">AI</span></Link><div className="flex items-center gap-4"><HealthStatus /><Button variant="outline" aria-expanded={expanded} aria-controls="sidebar" onClick={toggle}>Navigation</Button></div></header>
    <aside id="sidebar" className="sidebar" hidden={!expanded}><nav aria-label="Main navigation">
      <NavLink to="/" end>Dashboard</NavLink><NavLink to="/projects/new">New project</NavLink><NavLink to="/settings/diagnostics">Diagnostics</NavLink><NavLink to="/settings" end>Settings</NavLink>
    </nav><p className="text-sm text-muted">Windows first<br />CPU first</p></aside>
    <main id="content" className="content" tabIndex={-1}><Routes>
      <Route path="/" element={<Dashboard />} />
      <Route path="/projects/new" element={<NewProjectPage />} />
      <Route path="/settings/diagnostics" element={<DiagnosticsPage />} />
      <Route path="/settings" element={<section><h1>Settings</h1><p className="mt-4 text-muted">Configuration currently lives in your local environment file. Settings controls arrive in a later phase.</p></section>} />
      <Route path="*" element={<section><h1>Page not found</h1><Link to="/">Return to dashboard</Link></section>} />
    </Routes></main><footer className="statusbar"><ResourceStatus /></footer></div>;
}
