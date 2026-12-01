"use client";

import { useState, type FormEvent } from "react";
import {
  Activity, ArrowRight, BarChart3, Building2, CloudSun, Droplets, Eye,
  EyeOff, Layers3, LockKeyhole, Plane, TrainFront, Waves, Zap,
} from "lucide-react";

const hostedDemo = process.env.NEXT_PUBLIC_DATANEXUS_HOSTED_DEMO === "true";
const demoCredentials = { username: "demo", password: "DataNexus-Preview-2026" };

const domains = [
  { name: "Aviation", detail: "Aircraft telemetry", Icon: Plane, color: "sky" },
  { name: "Urban Mobility", detail: "NYC taxi and transit", Icon: TrainFront, color: "violet" },
  { name: "Weather & Climate", detail: "Station observations", Icon: CloudSun, color: "amber" },
  { name: "Seismic Activity", detail: "Earthquake records", Icon: Activity, color: "rose" },
  { name: "Coastal Water Levels", detail: "Tides and gauges", Icon: Waves, color: "sky" },
  { name: "River & Watershed", detail: "Streamflow and discharge", Icon: Droplets, color: "mint" },
  { name: "Dubai Property", detail: "Real estate transactions", Icon: Building2, color: "violet" },
  { name: "Energy Grid", detail: "Electricity demand", Icon: Zap, color: "amber" },
] as const;

export default function SignIn() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const [demoFilled, setDemoFilled] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setWorking(true);

    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
        credentials: "same-origin",
      });

      if (response.ok) {
        window.location.assign(hostedDemo ? "/workspaces" : "/");
        return;
      }
      if (response.status === 401) {
        setError("Incorrect username or password.");
      } else if (response.status === 429) {
        setError("Too many attempts. Wait a moment and try again.");
      } else {
        setError("Sign-in is temporarily unavailable. Try again shortly.");
      }
    } catch {
      setError("Unable to reach the sign-in service. Check your connection and try again.");
    } finally {
      setWorking(false);
    }
  }

  function fillDemoCredentials() {
    setUsername(demoCredentials.username);
    setPassword(demoCredentials.password);
    setVisible(false);
    setError("");
    setDemoFilled(true);
  }

  return (
    <main className="dn-entry">
      <header className="dn-entry-brand">
        <span className="dn-entry-brand-mark" aria-hidden="true"><Layers3 size={24} /></span>
        <span>DataNexus <strong>AI</strong><small>ENTERPRISE</small></span>
      </header>

      <section className="dn-entry-intro" aria-labelledby="entry-title">
        <h1 id="entry-title">Big data. Generative AI.<br /><span>Agentic AI.</span></h1>
        <p>Explore eight data domains, Power BI reporting, and AI workflows in one governed workspace.</p>
      </section>

      <div className="dn-entry-art" aria-hidden="true" />

      <section className="dn-entry-domains" aria-labelledby="entry-domains-title">
        <h2 id="entry-domains-title">Data domains</h2>
        <ul className="dn-entry-grid">
          {domains.map(({ name, detail, Icon, color }) => (
            <li key={name}>
              <span className={`dn-entry-icon dn-entry-icon-${color}`} aria-hidden="true"><Icon size={19} strokeWidth={1.75} /></span>
              <div><strong>{name}</strong><span>{detail}</span></div>
            </li>
          ))}
        </ul>
      </section>

      <section className="dn-entry-access" aria-labelledby="entry-signin-title">
        <div className="dn-entry-access-inner">
          <div className="dn-entry-access-top">
            <span className="dn-entry-lock" aria-hidden="true"><LockKeyhole size={22} /></span>
            <span className="dn-entry-environment">{hostedDemo ? "Hosted demo" : "Local workspace"}</span>
          </div>
          <h2 id="entry-signin-title">Sign in to DataNexus</h2>
          <p>Access your enterprise workspace.</p>

          <form className="dn-entry-form" onSubmit={submit} aria-busy={working}>
            <label htmlFor="entry-username">Username</label>
            <input id="entry-username" name="username" value={username} autoComplete="username"
              autoCapitalize="none" spellCheck={false} placeholder="Enter your username" required
              onChange={event => { setUsername(event.target.value); setDemoFilled(false); }} />
            <label htmlFor="entry-password">Password</label>
            <div className="dn-entry-password">
              <input id="entry-password" name="password" type={visible ? "text" : "password"}
                value={password} autoComplete="current-password" placeholder="Enter your password" required
                onChange={event => { setPassword(event.target.value); setDemoFilled(false); }} />
              <button type="button" aria-label={visible ? "Hide password" : "Show password"}
                onClick={() => setVisible(!visible)}>
                {visible ? <EyeOff size={19} /> : <Eye size={19} />}
              </button>
            </div>
            {error && <p className="dn-entry-error" role="alert">{error}</p>}
            <button className="dn-entry-submit" type="submit" disabled={working}>
              {working ? "Signing in…" : "Sign in"} <ArrowRight size={19} aria-hidden="true" />
            </button>
          </form>

          {hostedDemo ? (
            <aside className="dn-entry-demo" aria-labelledby="entry-demo-title">
              <div className="dn-entry-demo-heading">
                <BarChart3 size={18} aria-hidden="true" />
                <h3 id="entry-demo-title">Explore the demo</h3>
              </div>
              <p>Read-only access with synthetic data.</p>
              <dl>
                <div><dt>Username</dt><dd><code>{demoCredentials.username}</code></dd></div>
                <div><dt>Password</dt><dd><code>{demoCredentials.password}</code></dd></div>
              </dl>
              <button className="dn-entry-demo-button" type="button" onClick={fillDemoCredentials} disabled={working}>
                Use demo credentials
              </button>
              <span className="dn-entry-sr-only" role="status">{demoFilled ? "Demo credentials filled. Select Sign in to continue." : ""}</span>
            </aside>
          ) : (
            <p className="dn-entry-local-help">To configure local access, run <code>python scripts/create_portal_env.py</code> from the project directory.</p>
          )}
        </div>
      </section>
    </main>
  );
}
