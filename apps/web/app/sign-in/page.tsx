"use client";

import { useRef, useState, type FormEvent } from "react";
import {
  Activity, ArrowRight, Building2, CloudSun, Droplets, Eye, EyeOff,
  Layers3, LockKeyhole, Plane, TrainFront, Waves, Zap,
} from "lucide-react";

const hostedDemo = process.env.NEXT_PUBLIC_DATANEXUS_HOSTED_DEMO === "true";
const demoCredentials = { username: "demo", password: "DataNexus-Preview-2026" };

const domains = [
  { name: "Aviation", Icon: Plane },
  { name: "Urban Mobility", Icon: TrainFront },
  { name: "Weather & Climate", Icon: CloudSun },
  { name: "Seismic Activity", Icon: Activity },
  { name: "Coastal Water Levels", Icon: Waves },
  { name: "River & Watershed", Icon: Droplets },
  { name: "Dubai Property", Icon: Building2 },
  { name: "Energy Grid", Icon: Zap },
] as const;

export default function SignIn() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [pending, setPending] = useState<"demo" | "account" | null>(null);
  const [error, setError] = useState("");
  const accountRef = useRef<HTMLDetailsElement>(null);
  const usernameRef = useRef<HTMLInputElement>(null);

  async function signIn(mode: "demo" | "account") {
    if (pending) return;
    const credentials = mode === "demo" ? demoCredentials : { username, password };
    setError("");
    setPending(mode);

    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(credentials),
        credentials: "same-origin",
      });

      if (response.ok) {
        window.location.assign(hostedDemo ? "/workspaces" : "/");
        return;
      }
      if (response.status === 429) {
        setError("Too many attempts. Wait a moment and try again.");
      } else if (response.status === 401 && mode === "account") {
        setError("Incorrect username or password.");
      } else {
        setError("Sign-in is temporarily unavailable. Try again shortly.");
      }
    } catch {
      setError("Unable to reach the sign-in service. Check your connection and try again.");
    } finally {
      setPending(null);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void signIn("account");
  }

  function useDemoCredentials() {
    if (accountRef.current) accountRef.current.open = true;
    setUsername(demoCredentials.username);
    setPassword(demoCredentials.password);
    setVisible(false);
    setError("");
    usernameRef.current?.focus();
  }

  const form = (
    <form className="dn-entry-form" onSubmit={submit} aria-busy={pending === "account"}>
      <label htmlFor="entry-username">Username</label>
      <input id="entry-username" name="username" ref={usernameRef} value={username}
        autoComplete="username" autoCapitalize="none" spellCheck={false}
        placeholder="Enter your username" required onChange={event => setUsername(event.target.value)} />
      <label htmlFor="entry-password">Password</label>
      <div className="dn-entry-password">
        <input id="entry-password" name="password" type={visible ? "text" : "password"}
          value={password} autoComplete="current-password" placeholder="Enter your password"
          required onChange={event => setPassword(event.target.value)} />
        <button type="button" aria-label={visible ? "Hide password" : "Show password"}
          onClick={() => setVisible(!visible)}>
          {visible ? <EyeOff size={19} /> : <Eye size={19} />}
        </button>
      </div>
      <button className="dn-entry-submit" type="submit" disabled={Boolean(pending)}>
        {pending === "account" ? "Signing in…" : "Sign in"} <ArrowRight size={18} aria-hidden="true" />
      </button>
    </form>
  );

  return (
    <main className="dn-entry">
      <header className="dn-entry-brand">
        <span className="dn-entry-brand-mark" aria-hidden="true"><Layers3 size={23} strokeWidth={1.8} /></span>
        <span>DataNexus <strong>AI Enterprise</strong></span>
      </header>

      <section className="dn-entry-intro" aria-labelledby="entry-title">
        <h1 id="entry-title">
          <span>Big data.</span> <span>Generative AI.</span> <span>Agentic AI.</span>
        </h1>
        <p>Explore how eight data domains come together in a workspace for historical analytics, Power BI, and governed AI workflows.</p>
      </section>

      <section className="dn-entry-project" aria-label="Project overview">
        <div className="dn-entry-art" aria-hidden="true" />
        <section className="dn-entry-domains" aria-labelledby="entry-domains-title">
          <h2 id="entry-domains-title">Data domains</h2>
          <ul className="dn-entry-grid">
            {domains.map(({ name, Icon }) => (
              <li key={name}><Icon size={16} strokeWidth={1.7} aria-hidden="true" /><span>{name}</span></li>
            ))}
          </ul>
        </section>
      </section>

      <section className="dn-entry-access" aria-labelledby="entry-signin-title">
        <div className="dn-entry-access-header">
          <span className="dn-entry-lock" aria-hidden="true"><LockKeyhole size={20} strokeWidth={1.8} /></span>
          <h2 id="entry-signin-title">{hostedDemo ? "Explore DataNexus" : "Sign in to DataNexus"}</h2>
          <p>{hostedDemo ? "Start with the portfolio demo or sign in with your own account." : "Access your enterprise workspace."}</p>
        </div>

        {hostedDemo ? (
          <>
            <button className="dn-entry-launch" type="button" disabled={Boolean(pending)}
              onClick={() => void signIn("demo")}>
              {pending === "demo" ? "Opening demo…" : "Launch live demo"} <ArrowRight size={19} aria-hidden="true" />
            </button>
            <p className="dn-entry-demo-scope">Read-only workspace · Synthetic data</p>
            <details className="dn-entry-account" ref={accountRef}>
              <summary>Sign in with an account</summary>
              {form}
              <button className="dn-entry-fill" type="button" onClick={useDemoCredentials} disabled={Boolean(pending)}>
                Use demo credentials
              </button>
            </details>
          </>
        ) : (
          <>
            {form}
            <p className="dn-entry-local-help">To configure local access, run <code>python scripts/create_portal_env.py</code> from the project directory.</p>
          </>
        )}
        {error && <p className="dn-entry-error" role="alert">{error}</p>}
      </section>
    </main>
  );
}
