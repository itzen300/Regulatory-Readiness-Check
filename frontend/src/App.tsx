import { Link, NavLink, Navigate, Route, Routes } from "react-router-dom";
import type { ReactNode } from "react";
import { useAuth } from "./auth";
import AuthPage from "./pages/auth/AuthPage";
import KnowledgeCentre from "./pages/knowledge-centre/KnowledgeCentre";
import AssessmentList from "./pages/assessment/AssessmentList";
import Wizard from "./pages/assessment/Wizard";
import GapAnalysis from "./pages/gap-analysis/GapAnalysis";
import Assistant from "./pages/ai-assistant/Assistant";
import Consultation from "./pages/consultation/Consultation";
import LeadsDashboard from "./pages/consultation/LeadsDashboard";

const INTERNAL = ["consultant", "platform_admin"];

function Guard({ children, internal = false }: { children: ReactNode; internal?: boolean }) {
  const { user, loading } = useAuth();
  if (loading) return <p>Loading...</p>;
  if (!user) return <Navigate to="/login" replace />;
  const isInternal = INTERNAL.includes(user.role);
  if (internal !== isInternal) return <Navigate to={isInternal ? "/internal/leads" : "/assessments"} replace />;
  return <>{children}</>;
}

export default function App() {
  const { user, signOut } = useAuth();
  const isInternal = !!user && INTERNAL.includes(user.role);
  return (
    <>
      <header className="topbar">
        <Link to="/" className="brand">DPDPA Readiness</Link>
        <nav>
          <NavLink to="/">Knowledge Centre</NavLink>
          {user && !isInternal && <>
            <NavLink to="/assessments">Assessments</NavLink>
            <NavLink to="/assistant">AI Assistant</NavLink>
            <NavLink to="/consultation">Consultation</NavLink>
          </>}
          {isInternal && <NavLink to="/internal/leads">Leads</NavLink>}
        </nav>
        <div className="spacer" />
        {user ? <><span className="muted small">{user.full_name} ({user.role.replace("_", " ")})</span><button onClick={signOut}>Sign out</button></>
              : <Link to="/login" className="btn">Sign in</Link>}
      </header>
      <main>
        <Routes>
          <Route path="/" element={<KnowledgeCentre />} />
          <Route path="/login" element={<AuthPage />} />
          <Route path="/assessments" element={<Guard><AssessmentList /></Guard>} />
          <Route path="/assessments/:id" element={<Guard><Wizard /></Guard>} />
          <Route path="/assessments/:id/results" element={<Guard><GapAnalysis /></Guard>} />
          <Route path="/assistant" element={<Guard><Assistant /></Guard>} />
          <Route path="/consultation" element={<Guard><Consultation /></Guard>} />
          <Route path="/internal/leads" element={<Guard internal><LeadsDashboard /></Guard>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <footer className="foot muted small">
        Educational tool. Not legal advice. Do not enter personal data, customer records or identity documents anywhere in this application.
      </footer>
    </>
  );
}
