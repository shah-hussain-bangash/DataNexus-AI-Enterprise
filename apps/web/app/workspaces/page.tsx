"use client";
import Image from "next/image";
import Link from "next/link";
import {useCallback,useEffect,useRef,useState} from "react";
import {Activity,Bell,Building2,CloudSun,Database,Droplets,FileBarChart,Gauge,Layers3,Link2,MapPin,Menu,Plane,Radio,Search,ShieldCheck,Sparkles,TrainFront,Waves,Zap} from "lucide-react";
import "./workspaces.css";
import "./studio.css";
import "./finishing.css";
import "./backend-evidence.css";
import "./historical-gold-explorer.css";
import "./capability-studio.css";
import "./advanced-enterprise.css";
import "./experience-extensions.css";
import "./implementation-roadmap.css";
import "./portal-overview.css";
import ImplementationRoadmap from "./implementation-roadmap";
import ExperienceExtensions from "./experience-extensions";
import AdvancedEnterprise from "./advanced-enterprise";
import CapabilityStudio from "./capability-studio";
import BackendEvidence from "./backend-evidence";
import {FinishingExperience, type PreviewState} from "./finishing";
import {StudioScreens} from "./studio";
import PortalOverview from "./portal-overview";
const hostedDemo = process.env.NEXT_PUBLIC_DATANEXUS_HOSTED_DEMO === "true";
const aviationUrl = hostedDemo ? "/?view=aviation" : "/";
type Mode="overview"|"explore"|"catalog"|"alerts"|"account"|"historical"|"live"|"station"|"health"|"reports"|"roadmap"|"capabilities"|"powerbi-studio"|"ai-studio"|"security-studio"|"operations-studio"|"experience"|"implementation";
type Id="mobility"|"weather"|"seismic"|"coastal"|"river"|"property"|"energy";
const domains=[
{id:"mobility",name:"Urban Mobility",historical:"NYC TLC taxi Parquet + MTA station ridership",latest:"MTA GTFS-Realtime trip updates and alerts",icon:TrainFront,region:"NYC"},
{id:"weather",name:"Weather & Climate",historical:"NOAA GHCN-hourly station archive",latest:"NWS observations and active alerts",icon:CloudSun,region:"US"},
{id:"seismic",name:"Seismic Activity",historical:"USGS ComCat earthquake catalog",latest:"USGS GeoJSON recent earthquakes",icon:Activity,region:"Global"},
{id:"coastal",name:"Coastal Water Levels",historical:"NOAA CO-OPS verified station levels",latest:"NOAA CO-OPS water levels",icon:Waves,region:"US coast"},
{id:"river",name:"River & Watershed",historical:"USGS historical streamflow and gauges",latest:"USGS latest-continuous observations",icon:Droplets,region:"US"},
{id:"property",name:"Dubai Property",historical:"DLD scheduled sales and rental snapshots",latest:"Scheduled batch (not a live stream)",icon:Building2,region:"Dubai"},
{id:"energy",name:"Energy Grid",historical:"EIA-930 archive",latest:"EIA latest available hourly data",icon:Zap,region:"US"}
] as const;
const reportNames=["Executive Overview","Mobility Explorer","Station Detail","Feed Health","Power BI Build"] as const;
const modes:[Mode,string,typeof Database][]=[["overview","Overview",Layers3],["explore","Source Explorer",Search],["catalog","Data Catalog",Database],["alerts","Alerts & Incidents",Bell],["account","Settings",ShieldCheck],["historical","Historical Analytics",Database],["live","Live Operations",Radio],["station","Station Detail",MapPin],["health","Data Health",Gauge],["reports","Power BI",FileBarChart],["roadmap","AI & Security",ShieldCheck],["capabilities","All Capabilities",Layers3],["powerbi-studio","Power BI Studio",FileBarChart],["ai-studio","AI & Agents",Sparkles],["security-studio","Security Center",ShieldCheck],["operations-studio","Operations Center",Gauge],["experience","UX Enhancements",Layers3],["implementation","76-Task Roadmap",Layers3]];
function Figure({live=false}:{live?:boolean}){return <div className="nx-figure"><svg viewBox="0 0 460 120" role="img" aria-label="Decorative fixture chart not measured data"><path d="M0 100H460 M0 65H460 M0 30H460" stroke="#dce7f2"/><polyline points="4,92 38,80 72,88 106,60 140,55 174,73 208,35 242,51 276,24 310,43 344,20 378,42 412,25 456,17" fill="none" stroke={live?"#0bb9aa":"#3d8bdc"} strokeWidth="3"/></svg><small>ILLUSTRATIVE CHART • NOT MEASURED DATA</small></div>}
function State({stale=false}:{stale?:boolean}){return <span className={stale?"nx-state stale":"nx-state"}>{stale?"Stale (simulated)":"Unavailable"}</span>}
export default function Workspaces(){
const [domain,setDomain]=useState<Id>("mobility"),[mode,setMode]=useState<Mode>("overview"),[report,setReport]=useState(0),[station,setStation]=useState("Sample station"),[period,setPeriod]=useState("2025 Q4"),[region,setRegion]=useState("All regions"),[search,setSearch]=useState(""),[stale,setStale]=useState(false),[mobile,setMobile]=useState(false),[previewState,setPreviewState]=useState<PreviewState>("ready");
useEffect(() => {
  function restoreLocation() {
    const params = new URLSearchParams(window.location.search);
    const selectedDomain = domains.find(({ id }) => id === params.get("domain"));
    const selectedMode = modes.find(([id]) => id === params.get("view"));
    const selectedPeriod = params.get("period");
    const selectedRegion = params.get("region");

    setDomain(selectedDomain?.id ?? "mobility");
    setMode(selectedMode?.[0] ?? "overview");
    setStation(params.get("station")?.slice(0, 80) || "Sample station");
    setPeriod(selectedPeriod && ["2025 Q4", "2025 Q3", "2024"].includes(selectedPeriod) ? selectedPeriod : "2025 Q4");
    setRegion(selectedRegion && ["All regions", "NYC", "US", "Dubai", "Global"].includes(selectedRegion) ? selectedRegion : "All regions");
    setMobile(false);
  }

  restoreLocation();
  window.addEventListener("popstate", restoreLocation);
  return () => window.removeEventListener("popstate", restoreLocation);
}, []);
const [signOutError, setSignOutError] = useState("");
const [copyStatus, setCopyStatus] = useState("");
async function copyWorkspaceLink() {
  setCopyStatus("");
  try {
    await navigator.clipboard.writeText(window.location.href);
    setCopyStatus("Workspace link copied.");
  } catch {
    setCopyStatus("Could not copy the link. You can copy it from your browser’s address bar.");
  }
}
const navigation = useRef<HTMLElement>(null);
const menuTrigger = useRef<HTMLButtonElement>(null);
const menuClose = useRef<HTMLButtonElement>(null);
const closeMenu = useCallback(() => {
  setMobile(false);
  menuTrigger.current?.focus();
}, []);

useEffect(() => {
  if (!mobile) return;
  menuClose.current?.focus();
  function handleDrawerKey(event: KeyboardEvent) {
    if (event.defaultPrevented) return;
    if (event.key === "Escape") {
      event.preventDefault();
      closeMenu();
      return;
    }
    if (event.key !== "Tab" || !navigation.current) return;
    const drawer = navigation.current;
    const controls = drawer.querySelectorAll<HTMLElement>("button:not([disabled]), a[href]");
    const first = controls[0];
    const last = controls[controls.length - 1];
    const focused = document.activeElement;
    if (!first || !last) return;
    const atEdge = event.shiftKey ? focused === first : focused === last;
    if (drawer.contains(focused) && !atEdge) return;
    event.preventDefault();
    (event.shiftKey ? last : first).focus();
  }
  const desktop = window.matchMedia("(min-width: 951px)");
  function closeOnDesktop(event: MediaQueryListEvent) {
    if (event.matches) setMobile(false);
  }
  document.addEventListener("keydown", handleDrawerKey);
  desktop.addEventListener("change", closeOnDesktop);
  return () => {
    document.removeEventListener("keydown", handleDrawerKey);
    desktop.removeEventListener("change", closeOnDesktop);
  };
}, [mobile, closeMenu]);
const data=domains.find(x=>x.id===domain)!;
const activeLabel = modes.find(([id]) => id === mode)?.[1];
async function signOut() {
  setSignOutError("");
  try {
    const response = await fetch("/api/auth/logout", { method: "POST" });
    if (!response.ok) throw new Error("Sign-out request failed");
    window.location.assign("/sign-in");
  } catch {
    setSignOutError("Could not sign out. Please try again.");
  }
}
function navigate(id: Id, view: Mode) {
  setCopyStatus("");
  if (mobile) closeMenu();
  if (id === domain && view === mode) return;

  const url = new URL(window.location.href);
  url.searchParams.set("domain", id);
  url.searchParams.set("view", view);
  url.hash = "";
  window.history.pushState(null, "", url);
  setDomain(id);
  setMode(view);
  window.scrollTo(0, 0);
}
const updateQuery=(key:string,value:string)=>{const u=new URL(location.href);u.searchParams.set(key,value);history.replaceState(null,"",u)};
const changeStation=(s:string)=>{setStation(s);const u=new URL(location.href);u.searchParams.set("station",s);history.replaceState(null,"",u)};
const fields=[["Historical source",data.historical],["Latest upstream",data.latest],["Region",region],["Reference period",period],["Approved snapshot","—"],["Provider timestamp","—"],["Last successful fetch","—"]];
return <div className="nx-shell">{mobile&&<button type="button" className="nx-backdrop" onClick={closeMenu} tabIndex={-1} aria-hidden="true"/>}<aside id="nx-workspace-navigation" ref={navigation} role={mobile?"dialog":undefined} aria-modal={mobile||undefined} aria-label={mobile?"Workspace navigation":undefined} className={"nx-sidebar "+(mobile?"open":"")}><div className="nx-brand"><Image src="/images/datanexus-nexus-mark.webp" width={33} height={33} alt="" unoptimized /> <div>DataNexus<strong>AI Enterprise</strong></div><button className="nx-sidebar-close" type="button" ref={menuClose} onClick={closeMenu} aria-label="Close navigation menu">×</button></div><nav aria-label="Workspace home" className="nx-home-nav">
<button type="button" className={mode==="overview"?"active":""} aria-current={mode==="overview"?"page":undefined} onClick={()=>navigate(domain,"overview")}><Layers3 size={17}/> Overview</button>
</nav><small>DATA WORKSPACES</small><nav>{domains.filter(x=>(x.name+x.historical+x.latest).toLowerCase().includes(search.toLowerCase())).map(x=><button key={x.id} className={domain===x.id&&["historical","live","station"].includes(mode)?"active":""} onClick={()=>navigate(x.id,"historical")}><x.icon size={17}/>{x.name}</button>)}</nav><small>REPORTING & GOVERNANCE</small><nav>{modes.filter(x=>["explore","catalog","alerts","account","health","reports","roadmap","capabilities","powerbi-studio","ai-studio","security-studio","operations-studio","experience","implementation"].includes(x[0])).map(([id,label,Icon])=><button key={id} className={mode===id?"active":""} onClick={()=>navigate(domain,id)}><Icon size={17}/>{label}</button>)}</nav><div className="nx-side-bottom"><Link href={aviationUrl}><Plane size={16}/> Aviation</Link><Link href="/dubai-property"><Building2 size={16}/> Dubai Property UI</Link></div></aside><main className="nx-main"><header className="nx-top"><button type="button" className="nx-mobile" ref={menuTrigger} onClick={()=>setMobile(true)} aria-label="Open menu" aria-expanded={mobile} aria-controls="nx-workspace-navigation"><Menu size={20}/></button><span className="nx-top-breadcrumb">Workspace <span aria-hidden="true">/</span> <strong>{activeLabel}</strong></span>
<div className="nx-top-session">{hostedDemo && <span>Hosted demo</span>}
<button type="button" className="nx-share-link" onClick={() => void copyWorkspaceLink()}>
<Link2 size={15} aria-hidden="true"/> Copy link
</button><button type="button" onClick={() => void signOut()}>Sign out</button></div></header><div className="nx-content">
<p className="nx-copy-status" role="status">{copyStatus}</p>
{signOutError && <p className="nx-session-error" role="alert">{signOutError}</p>}
{mode==="overview" ? <PortalOverview domains={domains} aviationUrl={aviationUrl} hostedDemo={hostedDemo}
  onDomain={id=>navigate(id,"historical")} onShortcut={view=>navigate(domain,view)} /> : <>
<section className={"nx-hero nx-hero-"+domain}><div><small>ENTERPRISE DATA INTELLIGENCE</small><h1>{mode==="reports"?"Power BI Reporting":mode==="health"?"Operational Data Health":mode==="roadmap"?"AI & Governance":mode==="powerbi-studio"?"Power BI Studio":mode==="ai-studio"?"AI & Agent Operations":mode==="security-studio"?"Security & Governance":mode==="operations-studio"?"Production Operations":mode==="experience"?"Dashboard Experience":mode==="implementation"?"Implementation Roadmap":data.name}</h1><p>{data.region} • Historical analytics and source-aware operational intelligence</p><div><Link href={aviationUrl}>Existing Aviation Portal</Link><Link href="/dubai-property">Dubai Property Preview</Link></div></div><data.icon size={84}/></section><div className="nx-warning"><ShieldCheck size={19}/><div><strong>DESIGN FIXTURES ONLY — NO REAL MULTI-DOMAIN DATA CONNECTED</strong><p>Charts are illustrative. Unknown measurements show —. Simulated outages do not change the backend.</p></div></div><div className="nx-filters"><label><Search size={16}/><input aria-label="Search domains" value={search} onChange={e=>setSearch(e.target.value)} placeholder="Search workspaces"/></label><label>Region<select value={region} onChange={e=>{setRegion(e.target.value);updateQuery("region",e.target.value)}}><option>All regions</option><option>NYC</option><option>US</option><option>Dubai</option><option>Global</option></select></label><label>Period<select value={period} onChange={e=>{setPeriod(e.target.value);updateQuery("period",e.target.value)}}><option>2025 Q4</option><option>2025 Q3</option><option>2024</option></select></label><label>Entity<select value={station} onChange={e=>changeStation(e.target.value)}><option>Sample station</option><option>Station A</option><option>Station B</option><option>Station C</option><option>Station D</option></select></label></div><nav className="nx-tabs">{modes.map(([id,label,Icon])=><button key={id} className={mode===id?"active":""} onClick={()=>navigate(domain,id)}><Icon size={16}/>{label}</button>)}</nav>
{(mode==="explore"||mode==="catalog"||mode==="alerts"||mode==="account")&&<StudioScreens mode={mode} domain={domain} onNavigate={m=>navigate(domain,m)} onDomain={(d,m)=>navigate(d,m)}/>}
{(mode==="historical"||mode==="live")&&<><h2>Historical Big Data <span className="nx-muted">vs</span> Live Streaming APIs</h2><div className="nx-pair">{[false,true].map(live=><section className={"nx-card "+((live&&mode==="live"||!live&&mode==="historical")?"emphasis":"")} key={String(live)}><div className="nx-card-head">{live?<Radio size={23} color="#0ca8a0"/>:<Database size={23} color="#3783d9"/>}<div><h3>{live?(domain==="property"?"Scheduled batch":"Live Streaming APIs"):"Historical Analytics"}</h3><small>{live?"Operational source":"Bronze / Silver / Gold"}</small></div><State stale={live&&stale}/></div><div className="nx-source"><small>{live?"Planned provider":"Source dataset"}</small><strong>{live?data.latest:data.historical}</strong><span>{live?"Provider observed — · Last fetch —":"Coverage — · Approved snapshot —"}</span></div><div className="nx-metrics">{[live?"Latest observation":"Records in scope",live?"Source age":"Coverage",live?"Serving lag":"Snapshot version"].map(t=><div key={t}><small>{t}</small><strong>—</strong><span>Not connected</span></div>)}</div><h3>{live?"Latest observations":"Historical observations"}</h3><Figure live={live}/>{live?<div className="nx-incident">{stale?"Simulated Stale state — previous approved value would remain visible":"No verified latest feed available"}<button onClick={()=>setStale(!stale)}>{stale?"Clear simulation":"Simulate stale"}</button></div>:<button className="nx-action" onClick={()=>navigate(domain,"station")}>Explore geography and station detail</button>}</section>)}</div><section className="nx-card nx-margin"><h3>Source coverage, evidence and provenance</h3><div className="nx-fields">{fields.map(([name,value])=><div key={name}><span>{name}</span><strong>{value}</strong></div>)}</div><p>Authorized raw data export, maps and paginated query results require verified data sources and permissions.</p></section></>}
{mode==="station"&&<><h2>Station Detail — {station}</h2><div className="nx-pair">{[false,true].map(live=><section className="nx-card" key={String(live)}><h3>{live?"Latest arrivals and alerts":"Historical station baseline"}</h3><div className="nx-empty">— <small>Not connected</small></div><Figure live={live}/><p>{live?"Provider timestamp — · Last successful fetch —":"Historical reference "+period+" · Snapshot —"}</p></section>)}</div><section className="nx-card nx-margin"><h3>Evidence & provenance</h3><div className="nx-fields">{fields.map(([k,v])=><div key={k}><span>{k}</span><strong>{v}</strong></div>)}</div><p>Station-complex ID, taxi zone crosswalk and verified live direction will be integrated later. Selected station is preserved in the URL.</p></section></>}
{mode==="health"&&<><h2>Data Health & Source Freshness</h2><div className="nx-health">{["Batch manifest","Kafka lag","Spark checkpoints","Quarantined rows"].map(n=><div key={n}><small>{n}</small><strong>—</strong><span>Telemetry unavailable</span></div>)}</div><section className="nx-card"><h3>Source health overview</h3><div className="nx-scroll"><table><thead><tr><th>Source</th><th>Observed UTC</th><th>Last poll</th><th>Published</th><th>State</th></tr></thead><tbody>{domains.map((d,i)=><tr key={d.id}><td>{d.name}</td><td>—</td><td>—</td><td>—</td><td>{d.id==="property"?"Scheduled batch":stale&&i===0?"Stale (simulated)":"Unavailable"}</td></tr>)}</tbody></table></div><button className="nx-action" onClick={()=>setStale(!stale)}>{stale?"Clear simulated outage":"Simulate outage"}</button><p>Iceberg snapshot ID, last-good projection, rejected rows and incident history remain uninstrumented.</p></section></>}
{mode==="reports"&&<><h2>Power BI Report Studio</h2><div className="nx-report-tabs">{reportNames.map((name,i)=><button key={name} className={report===i?"active":""} onClick={()=>setReport(i)}>{name}</button>)}</div><section className="nx-card"><small className="nx-report-tag">ILLUSTRATIVE REPORT SCREEN — POWER BI NOT CONNECTED</small><h2>{reportNames[report]}</h2>{report===0&&<><div className="nx-health">{["Observed pickups","Year-over-year change","Active pickup zones","Batch completeness"].map(n=><div key={n}><small>{n}</small><strong>—</strong><span>Not published</span></div>)}</div><Figure/></>}{report===1&&<><h3>Pickup demand by hour and weekday</h3><div className="nx-heatmap">{["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].map((day,row)=><div key={day}><span>{day}</span>{Array.from({length:12},(_,col)=><i key={col} style={{opacity:.2+((row*3+col*5)%8)/11}}/>)}</div>)}</div><p>Taxi-zone ranking and drillthrough are proposed.</p></>}{report===2&&<><Figure/><button className="nx-action" onClick={()=>navigate("mobility","station")}>Open station detail</button></>}{report===3&&<div className="nx-fields">{domains.slice(0,5).map(d=><div key={d.id}><strong>{d.name}</strong><span>Unknown • No telemetry</span></div>)}</div>}{report===4&&<div className="nx-fields">{["reporting.taxi_hour_zone","reporting.station_hour_baseline","reporting.feed_health_snapshot","dim_date, dim_zone, dim_station, dim_source"].map(t=><div key={t}><strong>{t}</strong><span>Proposed PostgreSQL reporting view / dimension</span></div>)}</div>}</section></>}
{mode==="roadmap"&&<><h2>AI, Security & Governance Roadmap</h2><div className="nx-roadmap">{[["Predictive ML","Chronological forecast evaluation, MAE/WAPE, drift"],["Generative AI","Grounded answers, sources and read-only tools"],["Agentic AI","Human-approved investigations and audit"],["Enterprise Identity","OIDC, MFA, RBAC and two-tenant checks"],["Data Governance","Catalog, lineage, classification and retention"],["Operations","Observability, backup/restore and 16 release controls"]].map(([title,desc])=><section className="nx-card" key={title}><Sparkles color="#0aa7a4" size={23}/><h3>{title}</h3><p>{desc}</p><State/></section>)}</div><p>Release evidence remains BLOCKED (0/16); these are requirements placeholders, not production features.</p></>}
{mode==="capabilities"&&<CapabilityStudio/>}
{mode==="powerbi-studio"&&<AdvancedEnterprise mode="powerbi" domain={domain}/>}
{mode==="ai-studio"&&<AdvancedEnterprise mode="ai" domain={domain}/>}
{mode==="security-studio"&&<AdvancedEnterprise mode="security" domain={domain}/>}
{mode==="operations-studio"&&<AdvancedEnterprise mode="ops" domain={domain}/>}
{mode==="experience"&&<ExperienceExtensions domain={domain} onGo={m=>navigate(domain,m as Mode)}/>}
{mode==="implementation"&&<ImplementationRoadmap/>}
</>}
{mode==="overview" ? <>
  <details className="nx-home-disclosure"><summary>Data sources & backend evidence</summary><BackendEvidence/></details>
  <details className="nx-home-disclosure"><summary>Workspace interactions & preview states</summary><FinishingExperience domain={domain} station={station} region={region} period={period} selectedState={previewState} setSelectedState={setPreviewState} onStationChange={changeStation}/></details>
</> : <>
  <BackendEvidence/>
  <FinishingExperience domain={domain} station={station} region={region} period={period} selectedState={previewState} setSelectedState={setPreviewState} onStationChange={changeStation}/>
</>}
<footer className="nx-footer">DataNexus AI Enterprise</footer></div></main></div>}
