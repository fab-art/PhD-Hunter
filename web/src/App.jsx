import { useMemo, useState } from "react";
import {
  Activity, ArrowDownToLine, ArrowUpRight, Bell, BookOpen, BriefcaseBusiness,
  Check, ChevronDown, CircleHelp, Clock3, FileText, Filter, GraduationCap,
  LayoutDashboard, LoaderCircle, Menu, Search, Settings2, Sparkles, Target,
  Upload, UserRound, X
} from "lucide-react";
import { explainMatch } from "./matching.js";
import { searchOpportunities } from "./search-client.js";
import { getOpportunityCounts, isDeadlineUpcoming, normalizeOpportunity, updateOpportunity } from "./opportunity-tracking.js";

const API_URL = (import.meta.env.VITE_API_URL || "https://phd-hunter-api.onrender.com").replace(/\/$/, "");
const sample = [
  { id:"demo-1", title:"PhD Studentship in Precision Medicine and Digital Health", country:"United Kingdom", date:"Applications open", source:"Demo opportunity", institution:"Centre for Health Data Science", url:"https://example.org" },
  { id:"demo-2", title:"Doctoral Researcher — Global Health Systems and NCD Prevention", country:"Sweden", date:"Deadline approaching", source:"Demo opportunity", institution:"Nordic Institute of Public Health", url:"https://example.org" },
  { id:"demo-3", title:"Fully Funded PhD in Clinical Pharmacy and Outcomes Research", country:"Netherlands", date:"Recently posted", source:"Demo opportunity", institution:"University Medical Centre", url:"https://example.org" }
];
const nav = [
  ["Overview", LayoutDashboard], ["Discover opportunities", Search],
  ["My applications", BriefcaseBusiness], ["Academic profile", UserRound],
  ["Application studio", FileText]
];

function readSaved() {
  try { return JSON.parse(localStorage.getItem("phd-hunter-saved") || "[]").map(normalizeOpportunity); }
  catch { return []; }
}

function readProfile() {
  try { return JSON.parse(localStorage.getItem("phd-hunter-profile") || "{}"); }
  catch { return {}; }
}

export default function App() {
  const [section, setSection] = useState("Overview");
  const [query, setQuery] = useState("clinical research, precision medicine, digital health");
  const [country, setCountry] = useState("");
  const [results, setResults] = useState([]);
  const [saved, setSaved] = useState(readSaved);
  const [profile, setProfile] = useState(readProfile);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("Search live academic vacancy sources. Results link to the original listing; verify funding and deadlines before applying.");
  const [document, setDocument] = useState("I am a pharmacy graduate interested in clinical research, precision medicine and digital health. My experience includes pharmaceutical verification, reviewing treatment records and assessing prescribing against national guidelines.");
  const [documentType, setDocumentType] = useState("Academic CV summary");
  const [modelStatus, setModelStatus] = useState("Not loaded");
  const [engine, setEngine] = useState(null);
  const [mobileNav, setMobileNav] = useState(false);

  const savedIds = new Set(saved.map((item) => item.id));
  const statusCounts = getOpportunityCounts(saved);
  const upcomingDeadlines = saved.filter((item) => isDeadlineUpcoming(item.deadline)).length;
  const matches = useMemo(() => results.map((item) => ({...item, match: explainMatch(profile, item)}))
    .sort((a,b) => b.match.score - a.match.score), [results, profile]);

  function updateProfile(key, value) {
    const next = {...profile, [key]: value};
    setProfile(next);
    localStorage.setItem("phd-hunter-profile", JSON.stringify(next));
  }

  async function search() {
    if (query.trim().length < 2 || busy) return;
    setBusy(true);
    setNotice("Searching academic sources. The previous results remain available while we retry temporary failures.");
    try {
      const data = await searchOpportunities({
        apiUrl: API_URL,
        payload: {keywords:query.trim(), countries:country ? country.split(",").map(x=>x.trim()).filter(Boolean) : [], max_pages:2},
        timeoutMs: 140000,
        attempts: 2,
      });
      setResults(data.results);
      const warningText = data.warnings?.length ? ` Partial results: ${data.warnings.join("; ")}.` : "";
      setNotice(`Found ${data.total} live opportunities from ${(data.sources || []).join(", ") || "available sources"}.${warningText}`);
    } catch (error) {
      setNotice(`Live search failed: ${error.message} Your previous results have been kept. Please retry shortly.`);
    } finally { setBusy(false); }
  }

  function persistSaved(next) {
    setSaved(next);
    localStorage.setItem("phd-hunter-saved", JSON.stringify(next));
  }

  function toggleSave(item) {
    const exists = savedIds.has(item.id);
    const next = exists
      ? saved.filter((row)=>row.id!==item.id)
      : [...saved, normalizeOpportunity(item)];
    persistSaved(next);
  }

  function updateSaved(id, patch) {
    persistSaved(updateOpportunity(saved, id, patch));
  }

  async function loadModel() {
    if (!("gpu" in navigator)) { setModelStatus("WebGPU unavailable in this browser"); return; }
    setModelStatus("Downloading local model…");
    try {
      const { CreateMLCEngine } = await import("@mlc-ai/web-llm");
      const modelId = "Qwen2.5-1.5B-Instruct-q4f16_1-MLC";
      const instance = await CreateMLCEngine(modelId, {
        initProgressCallback: (progress) => setModelStatus(progress.text || "Loading model…")
      });
      setEngine(instance);
      setModelStatus("Ready on this device");
    } catch (error) { setModelStatus(`Model could not load: ${error.message}`); }
  }

  async function generateDocument() {
    if (!engine) { setNotice("Load the local WebLLM model first. Your text stays in this browser."); return; }
    setBusy(true);
    try {
      const response = await engine.chat.completions.create({
        messages:[
          {role:"system", content:"You are an academic application editor. Improve clarity, specificity and professional tone. Do not invent degrees, publications, awards, dates, achievements or experience. Preserve all factual claims. Return only the revised document."},
          {role:"user", content:`Rewrite this as a ${documentType}. Keep it truthful and suitable for a funded PhD application.\n\n${document}`}
        ],
        temperature:0.25, max_tokens:900
      });
      setDocument(response.choices?.[0]?.message?.content || document);
      setNotice("Draft revised locally. Review every claim before using it.");
    } catch (error) { setNotice(`Generation failed: ${error.message}`); }
    finally { setBusy(false); }
  }

  function exportSaved() {
    const blob = new Blob([JSON.stringify(saved, null, 2)], {type:"application/json"});
    const url = URL.createObjectURL(blob);
    const anchor = Object.assign(globalThis.document.createElement("a"), {href:url, download:"phd-hunter-saved-opportunities.json"});
    anchor.click(); URL.revokeObjectURL(url);
  }

  return <div className="app-shell">
    <aside className={`sidebar ${mobileNav ? "open" : ""}`}>
      <div className="brand"><div className="brand-mark"><GraduationCap size={22}/></div><div><strong>PhD Hunter</strong><span>OPPORTUNITY INTELLIGENCE</span></div><button className="icon-btn close-nav" onClick={()=>setMobileNav(false)}><X size={18}/></button></div>
      <div className="workspace-label">WORKSPACE</div>
      <nav>{nav.map(([label, Icon])=><button key={label} className={section===label?"nav-item active":"nav-item"} onClick={()=>{setSection(label);setMobileNav(false)}}><Icon size={18}/><span>{label}</span>{label==="My applications"&&saved.length>0&&<em>{saved.length}</em>}</button>)}</nav>
      <div className="sidebar-bottom"><div className="help-card"><div className="help-icon"><CircleHelp size={17}/></div><strong>Make your next move</strong><p>Build a stronger academic application, one opportunity at a time.</p><button onClick={()=>setSection("Application studio")}>Open application studio <ArrowUpRight size={14}/></button></div><div className="user-chip"><div className="avatar">FH</div><div><strong>My workspace</strong><span>Local profile</span></div><Settings2 size={17}/></div></div>
    </aside>
    {mobileNav&&<button className="scrim" onClick={()=>setMobileNav(false)} aria-label="Close navigation"/>}
    <main className="main-area">
      <header className="topbar"><button className="icon-btn menu-btn" onClick={()=>setMobileNav(true)}><Menu/></button><div className="breadcrumbs">Workspace <span>/</span> <b>{section}</b></div><div className="top-actions"><span className="privacy-pill"><span/> Local-first workspace</span><button className="icon-btn" aria-label="Notifications"><Bell size={18}/></button><div className="avatar small">FH</div></div></header>
      <div className="page-content">
        {section==="Overview"&&<><div className="welcome-row"><div><div className="eyebrow">TUESDAY, DECEMBER 1, 2026</div><h1>Your next chapter starts here.</h1><p className="subhead">A clearer path from academic ambition to funded PhD opportunities.</p></div><button className="primary-btn" onClick={()=>setSection("Discover opportunities")}><Search size={16}/> Find opportunities</button></div>
          <div className="hero-card"><div className="hero-copy"><div className="hero-kicker"><Sparkles size={15}/> YOUR ACADEMIC JOURNEY</div><h2>Find the right research.<br/><i>Build the right application.</i></h2><p>Discover doctoral opportunities, understand your fit, and prepare every application with confidence.</p><button className="light-btn" onClick={()=>setSection("Academic profile")}>Complete your profile <ArrowUpRight size={15}/></button></div><div className="hero-art"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="orb-center"><GraduationCap size={46}/></div><div className="float-card float-top"><Target size={16}/><span>Profile matching</span><b>Explainable</b></div><div className="float-card float-bottom"><BookOpen size={16}/><span>Application studio</span><b>AI-assisted</b></div></div></div>
          <div className="stats-grid"><Stat icon={Search} label="Opportunities found" value={results.length.toString()} note="In current search" tone="blue"/><Stat icon={BriefcaseBusiness} label="Saved opportunities" value={saved.length.toString()} note="Your shortlist" tone="purple"/><Stat icon={Target} label="Profile readiness" value={profile.discipline?"In progress":"Not started"} note="Complete your profile" tone="green"/><Stat icon={Clock3} label="Upcoming deadlines" value={upcomingDeadlines.toString()} note="Saved deadlines in the next 30 days" tone="amber"/></div>
          <div className="section-heading"><div><h3>Recommended opportunities</h3><p>Ranked using transparent keyword overlap with your profile.</p></div><button className="text-btn" onClick={()=>setSection("Discover opportunities")}>View all <ArrowUpRight size={15}/></button></div>
          <OpportunityList items={matches.slice(0,3)} savedIds={savedIds} onSave={toggleSave}/>
          <div className="notice"><CircleHelp size={17}/><span>{notice}</span></div>
        </>}
        {section==="Discover opportunities"&&<><PageTitle eyebrow="DISCOVERY" title="Find your research fit" description="Search academic sources and explore opportunities aligned with your interests."/><div className="search-panel"><label>Research keywords</label><div className="search-input"><Search size={18}/><input value={query} onChange={e=>setQuery(e.target.value)} onKeyDown={e=>e.key==="Enter"&&search()} placeholder="e.g. precision medicine, epidemiology"/><button className="primary-btn" onClick={search} disabled={busy}>{busy?<LoaderCircle className="spin" size={16}/>:<Search size={16}/>} Search</button></div><div className="filter-row"><div className="filter-field"><Filter size={15}/><input value={country} onChange={e=>setCountry(e.target.value)} placeholder="Country filters (comma separated)"/></div><span>Live academic providers · Up to 100 API results plus public listings</span></div></div><div className="section-heading results-heading"><div><h3>{results.length} opportunities</h3><p>{notice}</p></div><button className="secondary-btn" onClick={exportSaved}><ArrowDownToLine size={15}/> Export saved</button></div><OpportunityList items={matches} savedIds={savedIds} onSave={toggleSave}/></>}
        {section==="My applications"&&<><PageTitle eyebrow="YOUR SHORTLIST" title="My applications" description="Keep track of the opportunities you want to pursue."/><div className="section-heading"><div><h3>{saved.length} saved opportunities</h3><p>Saved locally in this browser.</p></div><button className="secondary-btn" onClick={exportSaved}><ArrowDownToLine size={15}/> Export</button></div>{saved.length?<><div className="tracker-summary">{Object.entries(statusCounts).filter(([,count])=>count>0).map(([status,count])=><span key={status}>{status}<b>{count}</b></span>)}</div><OpportunityList items={saved.map(item=>({...item,match:explainMatch(profile,item)}))} savedIds={savedIds} onSave={toggleSave} onUpdate={updateSaved} tracking/></>:<EmptyState title="Your shortlist is waiting" text="Save opportunities from Discovery to keep them here."/>}</>}
        {section==="Academic profile"&&<><PageTitle eyebrow="YOUR FOUNDATION" title="Academic profile" description="Add the context needed to assess relevance. Your profile stays in this browser unless you choose to export it."/><div className="form-card"><div className="form-grid">{[["discipline","Academic discipline","e.g. Pharmacy, Public Health"],["degree","Highest qualification","e.g. Bachelor of Pharmacy"],["researchInterests","Research interests","e.g. clinical research, NCDs, precision medicine"],["skills","Research and technical skills","e.g. data analysis, claims verification"],["experience","Relevant experience","Summarise roles and research experience"],["countries","Preferred countries","e.g. Canada, Germany, Netherlands"]].map(([key,label,placeholder])=><label className="form-field" key={key}>{label}{key==="experience"||key==="researchInterests"?<textarea rows="3" value={profile[key]||""} onChange={e=>updateProfile(key,e.target.value)} placeholder={placeholder}/>:<input value={profile[key]||""} onChange={e=>updateProfile(key,e.target.value)} placeholder={placeholder}/>}</label>)}</div><div className="form-footer"><span><Check size={15}/> Saved automatically to this browser</span><button className="primary-btn" onClick={()=>setSection("Discover opportunities")}>Explore matching PhDs <ArrowUpRight size={15}/></button></div></div></>}
        {section==="Application studio"&&<><PageTitle eyebrow="APPLICATION STUDIO" title="Make every word count" description="Use a small language model in your browser to improve your application documents without uploading them."/><div className="studio-grid"><div className="form-card editor-card"><div className="editor-head"><div><span className="eyebrow">DOCUMENT EDITOR</span><h3>Application draft</h3></div><select value={documentType} onChange={e=>setDocumentType(e.target.value)}><option>Academic CV summary</option><option>Motivation letter</option><option>Statement of purpose</option><option>Research statement</option><option>Supervisor email</option></select></div><textarea className="document-editor" value={document} onChange={e=>setDocument(e.target.value)} rows="14"/><div className="editor-actions"><button className="secondary-btn" onClick={()=>navigator.clipboard?.writeText(document)}><FileText size={15}/> Copy text</button><button className="primary-btn" onClick={generateDocument} disabled={busy||!engine}>{busy?<LoaderCircle className="spin" size={16}/>:<Sparkles size={16}/>} Improve draft locally</button></div></div><div className="model-card"><div className="model-icon"><Sparkles size={20}/></div><h3>On-device AI</h3><p>Load a compact language model using WebGPU. Model weights are downloaded to your browser and inference runs on your device.</p><div className="model-status"><span className={modelStatus==="Ready on this device"?"status-dot ready":"status-dot"}/>{modelStatus}</div><button className="primary-btn full" onClick={loadModel} disabled={!!engine}><Upload size={15}/> {engine?"Model ready":"Load local model"}</button><div className="privacy-note"><Check size={14}/> Documents are not sent to our server.</div><small>Requires a WebGPU-capable browser and several GB of available storage/memory. Review all AI-generated content for accuracy.</small></div></div><div className="notice"><CircleHelp size={17}/><span>{notice}</span></div></>}
      </div>
      <footer className="footer"><span>PhD Hunter <b>·</b> Opportunity Intelligence</span><span>Built for thoughtful academic journeys</span></footer>
    </main>
  </div>;
}

function Stat({icon:Icon,label,value,note,tone}){return <div className="stat-card"><div className={`stat-icon ${tone}`}><Icon size={18}/></div><div className="stat-label">{label}</div><div className="stat-value">{value}</div><div className="stat-note">{note}</div></div>}
function PageTitle({eyebrow,title,description}){return <div className="page-title"><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>}
function OpportunityList({items,savedIds,onSave,onUpdate,tracking=false}){return <div className="opportunity-list">{items.map(item=><article className="opportunity-card" key={item.id}><div className="opportunity-symbol"><GraduationCap size={21}/></div><div className="opportunity-main"><div className="opportunity-meta"><span>{item.source}</span><span>·</span><span>{item.country}</span></div><h4>{item.title}</h4><p>{item.institution} <span>·</span> {item.date}</p>{(item.deadline||item.field||item.fundingSource||item.salaryInfo)&&<div className="opportunity-extra">{item.field&&<span>{item.field}</span>}{item.fundingSource&&<span>Funding: {item.fundingSource}</span>}{item.salaryInfo&&<span>{item.salaryInfo}</span>}{item.deadline&&<span>Deadline: {item.deadline}</span>}</div>}{item.match&&<div className="match-line"><div className="match-track"><span style={{width:`${item.match.score}%`}}/></div><span>{item.match.score}% relevance</span>{item.match.matchedTerms.length>0&&<small>Matched: {item.match.matchedTerms.slice(0,4).join(", ")}</small>}</div>}{tracking&&<div className="tracking-fields"><label>Stage<select value={item.status||"Interested"} onChange={e=>onUpdate(item.id,{status:e.target.value})}>{["Interested","Preparing","Submitted","Interview","Offer","Rejected","Withdrawn"].map(status=><option key={status}>{status}</option>)}</select></label><label>Deadline<input type="date" value={item.deadline||""} onChange={e=>onUpdate(item.id,{deadline:e.target.value})}/></label><label>Next action<input value={item.nextAction||""} onChange={e=>onUpdate(item.id,{nextAction:e.target.value})} placeholder="e.g. Email supervisor"/></label><label>Notes<input value={item.notes||""} onChange={e=>onUpdate(item.id,{notes:e.target.value})} placeholder="Add application notes"/></label></div>}</div><div className="opportunity-actions"><button className={savedIds.has(item.id)?"save-btn saved":"save-btn"} onClick={()=>onSave(item)}>{savedIds.has(item.id)?<Check size={15}/>:<span>+</span>}{savedIds.has(item.id)?"Saved":"Save"}</button>{item.url&&<a className="open-link" href={item.url} target="_blank" rel="noreferrer" aria-label="Open opportunity"><ArrowUpRight size={17}/></a>}</div></article>)}</div>}
function EmptyState({title,text}){return <div className="empty-state"><div><BriefcaseBusiness size={24}/></div><h3>{title}</h3><p>{text}</p></div>}
