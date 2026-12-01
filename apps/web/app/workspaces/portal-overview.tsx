"use client";

import Link from "next/link";
import type { LucideIcon } from "lucide-react";
import { ArrowRight, FileBarChart, Layers3, Plane, ShieldCheck, Sparkles } from "lucide-react";
import type { DomainId } from "./studio";

type Domain = { id: DomainId; name: string; historical: string; icon: LucideIcon };
type Shortcut = "powerbi-studio" | "ai-studio" | "capabilities" | "security-studio";

const shortcuts = [
  { view: "powerbi-studio", title: "Power BI Studio", detail: "Review dashboard designs and reporting scope.", Icon: FileBarChart },
  { view: "ai-studio", title: "AI & Agents", detail: "Explore forecasts, grounded answers, and agent workflows.", Icon: Sparkles },
  { view: "capabilities", title: "Capability catalog", detail: "Browse 72 designs and their acceptance criteria.", Icon: Layers3 },
  { view: "security-studio", title: "Security Center", detail: "Inspect identity, permissions, and audit designs.", Icon: ShieldCheck },
] as const;

export default function PortalOverview({ domains, aviationUrl, hostedDemo, onDomain, onShortcut }: {
  domains: readonly Domain[];
  aviationUrl: string;
  hostedDemo: boolean;
  onDomain: (domain: DomainId) => void;
  onShortcut: (view: Shortcut) => void;
}) {
  return <div className="nx-home">
    <section className="nx-home-hero" aria-labelledby="nx-home-title">
      <div className="nx-home-hero-copy">
        <h1 id="nx-home-title">From raw data to <span>governed AI.</span></h1>
        <p>Explore historical analytics, Power BI reporting, generative AI, and agentic AI across eight data domains.</p>
        <div className="nx-home-hero-actions">
          <a href="#nx-home-domains">Browse data domains <ArrowRight size={16} aria-hidden="true" /></a>
          <button type="button" onClick={() => onShortcut("capabilities")}>Browse 72 capability designs</button>
        </div>
      </div>
      {hostedDemo && <p className="nx-home-demo">Read-only demo with synthetic data</p>}
    </section>

    <section className="nx-home-section" id="nx-home-domains" aria-labelledby="nx-home-domains-title">
      <div className="nx-home-section-heading">
        <h2 id="nx-home-domains-title">Data domains</h2>
        <p>Choose a domain to see its sources and analysis.</p>
      </div>
      <div className="nx-home-grid">
        <Link href={aviationUrl} className="nx-home-tile">
          <span className="nx-home-icon"><Plane size={19} aria-hidden="true" /></span>
          <span><strong>Aviation</strong><small>Aircraft events and telemetry</small></span>
          <ArrowRight className="nx-home-arrow" size={15} aria-hidden="true" />
        </Link>
        {domains.map(({ id, name, historical, icon: Icon }) => (
          <button className="nx-home-tile" type="button" key={id} onClick={() => onDomain(id)}>
            <span className="nx-home-icon"><Icon size={19} aria-hidden="true" /></span>
            <span><strong>{name}</strong><small>{historical}</small></span>
            <ArrowRight className="nx-home-arrow" size={15} aria-hidden="true" />
          </button>
        ))}
      </div>
    </section>

    <section className="nx-home-section" aria-labelledby="nx-home-studio-title">
      <div className="nx-home-section-heading"><h2 id="nx-home-studio-title">Reporting & AI</h2></div>
      <div className="nx-home-grid">
        {shortcuts.map(({ view, title, detail, Icon }) => (
          <button className="nx-home-tile nx-home-studio-tile" type="button" key={view} onClick={() => onShortcut(view)}>
            <span className="nx-home-icon"><Icon size={19} aria-hidden="true" /></span>
            <span><strong>{title}</strong><small>{detail}</small></span>
            <ArrowRight className="nx-home-arrow" size={15} aria-hidden="true" />
          </button>
        ))}
      </div>
    </section>
  </div>;
}
