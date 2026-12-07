import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../auth";
import { api } from "../../services/api";

const INDUSTRIES = ["it_services", "bfsi", "healthcare", "ecommerce", "education", "manufacturing", "telecom", "public", "other"];

export default function AuthPage() {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [f, setF] = useState({ organization_name: "", full_name: "", email: "", password: "", industry: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const { signIn } = useAuth();
  const nav = useNavigate();
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault(); setErr(""); setBusy(true);
    try {
      const r = mode === "login" ? await api.login(f.email, f.password)
        : await api.register({ ...f, industry: f.industry || undefined });
      await signIn(r.access_token);
      nav("/assessments");
    } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }

  return (
    <section className="narrow">
      <h1>{mode === "login" ? "Sign in" : "Register your organisation"}</h1>
      <form onSubmit={submit} className="stack">
        {mode === "register" && <>
          <label>Organisation name<input required minLength={2} value={f.organization_name} onChange={set("organization_name")} /></label>
          <label>Your name<input required minLength={2} value={f.full_name} onChange={set("full_name")} /></label>
          <label>Industry<select value={f.industry} onChange={set("industry")}><option value="">Select</option>{INDUSTRIES.map((i) => <option key={i}>{i}</option>)}</select></label>
        </>}
        <label>Work email<input required type="email" autoComplete="username" value={f.email} onChange={set("email")} /></label>
        <label>Password<input required type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} minLength={mode === "register" ? 12 : 1} value={f.password} onChange={set("password")} /></label>
        {mode === "register" && <p className="muted small">At least 12 characters with upper-case, lower-case and a digit.</p>}
        {err && <p className="error" role="alert">{err}</p>}
        <button className="primary" disabled={busy}>{busy ? "Please wait..." : mode === "login" ? "Sign in" : "Create account"}</button>
      </form>
      <p className="small">{mode === "login" ? "New here? " : "Already registered? "}
        <button className="link" onClick={() => { setMode(mode === "login" ? "register" : "login"); setErr(""); }}>{mode === "login" ? "Register your organisation" : "Sign in"}</button></p>
    </section>
  );
}
