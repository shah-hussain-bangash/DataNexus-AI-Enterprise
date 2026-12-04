"use client";

import Image from "next/image";
import { useState, type FormEvent } from "react";
import {
  Activity, ArrowRight, Building2, CloudSun, Droplets, Eye, EyeOff,
  Plane, TrainFront, Waves, Zap,
} from "lucide-react";

const hostedDemo = process.env.NEXT_PUBLIC_DATANEXUS_HOSTED_DEMO === "true";
const logoSource = "/images/datanexus-nexus-mark.webp";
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

function signedInDestination(location: Location) {
  if (!hostedDemo) return "/";
  const requested = new URLSearchParams(location.search).get("returnTo");
  // Only allow relative workspace links. The destination path is always fixed.
  return requested?.startsWith("/workspaces?") ? requested : "/workspaces";
}

export default function SignIn() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [pending, setPending] = useState<"demo" | "account" | null>(null);
  const [error, setError] = useState("");

  async function signIn(mode: "demo" | "account") {
    if (pending) return;
    const credentials = mode === "demo" ? demoCredentials : { username, password };
    setError("");
    setPending(mode);
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 15_000);

    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(credentials),
        credentials: "same-origin",
        signal: controller.signal,
      });

      if (response.ok) {
        window.location.assign(signedInDestination(window.location));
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
      setError(controller.signal.aborted
        ? "Sign-in took too long. Please try again."
        : "Unable to reach the sign-in service. Check your connection and try again.");
    } finally {
      window.clearTimeout(timeout);
      setPending(null);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void signIn("account");
  }

  const form = (
    <form className="dn-entry-form" onSubmit={submit} aria-busy={pending === "account"}>
      <label htmlFor="entry-username">Username</label>
      <input id="entry-username" name="username" value={username}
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
        <span className="dn-entry-brand-mark" aria-hidden="true">
          <Image src={logoSource} width={42} height={42} alt="" unoptimized />
        </span>
        <span>DataNexus <strong>AI Enterprise</strong></span>
      </header>

      <section className="dn-entry-intro" aria-labelledby="entry-title">
        <h1 id="entry-title">From raw data to <span>governed AI.</span></h1>
        <p>Explore historical analytics, Power BI reporting, generative AI, and agentic AI across eight data domains.</p>
      </section>

      <section className="dn-entry-project" aria-label="Project overview">
        <Image
          className="dn-entry-project-illustration"
          src="/images/datanexus-signin-flow.webp"
          width={1500}
          height={500}
          alt="Data from transportation, cities, and power grids flows through a lakehouse to a network of AI agents."
          priority
          unoptimized
        />
        <dl className="dn-entry-facts">
          <div><dt>Data domains</dt><dd>8</dd></div>
          <div><dt>Capability designs</dt><dd>72</dd></div>
          <div><dt>Reporting</dt><dd>Power BI</dd></div>
        </dl>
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
          <Image src={logoSource} width={38} height={38} alt="" unoptimized />
          <div>
            <h2 id="entry-signin-title">Sign in to DataNexus</h2>
            <p>{hostedDemo ? "Explore the public demo or use your account." : "Access your enterprise workspace."}</p>
          </div>
        </div>

        {hostedDemo && (
          <aside className="dn-entry-demo" aria-labelledby="entry-demo-title">
            <h3 id="entry-demo-title">Public demo</h3>
            <p>Read-only access with synthetic data.</p>
            <button className="dn-entry-launch" type="button" disabled={Boolean(pending)}
              onClick={() => void signIn("demo")}>
              {pending === "demo" ? "Opening demo…" : "Launch live demo"} <ArrowRight size={17} aria-hidden="true" />
            </button>
            <dl>
              <div><dt>Username</dt><dd><code>{demoCredentials.username}</code></dd></div>
              <div><dt>Password</dt><dd><code>{demoCredentials.password}</code></dd></div>
            </dl>
          </aside>
        )}

        {hostedDemo && <h3 className="dn-entry-form-title">Sign in with credentials</h3>}
        {form}

        {!hostedDemo && (
          <p className="dn-entry-local-help">To configure local access, run <code>python scripts/create_portal_env.py</code> from the project directory.</p>
        )}
        {error && <p className="dn-entry-error" role="alert">{error}</p>}
      </section>
    </main>
  );
}
