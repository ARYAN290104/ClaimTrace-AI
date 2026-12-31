import React, { useEffect, useMemo, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Activity, ArrowUpRight, BookOpenCheck, BrainCircuit, CheckCircle2, CircleAlert, Clock3, ExternalLink, FileCheck2, FileDown, Fingerprint, FlaskConical, Globe2, LoaderCircle, Search, ShieldCheck, Sparkles, Upload, XCircle } from 'lucide-react'
import './style.css'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const sample = `The World Health Organization was established in 1948. The internet was invented in 1995. Solar power is the largest source of electricity in every country. The United Nations has 193 member states.`

function App() {
  const [text, setText] = useState('')
  const [topic, setTopic] = useState('')
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [health, setHealth] = useState(null)
  const [filter, setFilter] = useState('all')

  useEffect(() => { fetch(`${API}/api/health`).then(r => r.json()).then(setHealth).catch(() => setHealth({status:'offline'})) }, [])
  const visibleClaims = useMemo(() => result?.claims?.filter(c => filter === 'all' || c.status === filter) || [], [result, filter])

  async function analyze() {
    if (text.trim().length < 30) { setError('Add at least 30 characters so we have enough context to analyze.'); return }
    setBusy(true); setError(''); setResult(null)
    try {
      const res = await fetch(`${API}/api/analyze`, { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({text, topic}) })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Analysis failed. Check that the API server is running.')
      setResult(data)
    } catch (e) { setError(e.message || 'Could not connect to ClaimTrace API.') }
    finally { setBusy(false) }
  }

  function exportReport() {
    if (!result) return
    const lines = [`# ${result.title}`, '', result.summary, '', `Mode: ${result.mode}`, `Elapsed: ${result.elapsed_ms} ms`, '', ...result.claims.flatMap((c,i) => [`## Claim ${i+1}: ${c.claim}`, `Status: ${c.status}`, `Confidence: ${c.confidence}%`, c.explanation, '', '### Evidence', ...(c.evidence.length ? c.evidence.flatMap(e => [`- [${e.title}](${e.url}) — ${e.snippet}`]) : ['- No sources returned']), '']), '## Important limitation', result.disclaimer]
    const blob = new Blob([lines.join('\n')], {type:'text/markdown'})
    const url = URL.createObjectURL(blob); const a = document.createElement('a'); a.href=url; a.download='claimtrace-report.md'; a.click(); URL.revokeObjectURL(url)
  }

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-icon"><Fingerprint size={22}/></div><div><b>claimtrace<span>AI</span></b><small>RESEARCH INTELLIGENCE</small></div></div>
      <div className="workspace-label">WORKSPACE</div>
      <div className="nav-item active"><Activity size={17}/> Claim verification</div>
      <div className="nav-item"><BookOpenCheck size={17}/> Research reports <span className="soon">SOON</span></div>
      <div className="nav-item"><FlaskConical size={17}/> Experiments <span className="soon">SOON</span></div>
      <div className="sidebar-bottom"><div className="status-line"><span className={`pulse ${health?.status === 'ok' ? 'online' : ''}`}></span><span>{health?.status === 'ok' ? 'API connected' : 'API not connected'}</span></div><div className="profile"><div className="avatar">AS</div><div><b>The AI Syndicate</b><small>Independent researcher</small></div></div></div>
    </aside>

    <main className="main">
      <header className="topbar"><div className="breadcrumb">Workspace <span>/</span> <b>Claim verification</b></div><div className="top-actions"><span className="open-label"><span className="green-dot"></span> Open-source project</span><div className="avatar mini">AS</div></div></header>
      <section className="content">
        <div className="hero"><div className="eyebrow"><Sparkles size={14}/> EVIDENCE-AWARE AI RESEARCH</div><h1>Don't just trust the answer.<br/><em>Trace the evidence.</em></h1><p>Break research into individual claims, discover supporting sources, and surface what still needs human verification.</p><div className="hero-tags"><span><ShieldCheck size={14}/> Evidence-first</span><span><BrainCircuit size={14}/> AI-assisted</span><span><Globe2 size={14}/> Source-linked</span></div></div>

        <div className="work-grid">
          <section className="panel input-panel">
            <div className="panel-head"><div><div className="section-kicker">01 / INPUT</div><h2>Analyze research</h2></div><div className="icon-tile"><Search size={18}/></div></div>
            <label htmlFor="topic">REPORT TITLE <span>OPTIONAL</span></label><input id="topic" value={topic} onChange={e=>setTopic(e.target.value)} placeholder="e.g. Renewable energy claims"/>
            <div className="textarea-label"><label htmlFor="research">PASTE TEXT OR AI-GENERATED ANSWER</label><button className="text-btn" onClick={()=>{setText(sample);setTopic('Sample research: checking factual claims')}}>Load sample</button></div>
            <textarea id="research" value={text} onChange={e=>setText(e.target.value)} placeholder="Paste a paragraph, report excerpt, or AI-generated answer. ClaimTrace will identify factual claims and look for relevant evidence..." maxLength={12000}/>
            <div className="input-foot"><span>{text.length.toLocaleString()} / 12,000 characters</span><span>Minimum 30 characters</span></div>
            {error && <div className="error-box"><CircleAlert size={16}/>{error}</div>}
            <button className="primary-btn" onClick={analyze} disabled={busy || text.trim().length < 30}>{busy ? <><LoaderCircle className="spin" size={17}/> Analyzing claims...</> : <><Sparkles size={17}/> Analyze evidence <ArrowUpRight size={16}/></>}</button>
            <div className="privacy-note"><ShieldCheck size={14}/> Your text is processed by your configured backend. Do not submit confidential or sensitive information.</div>
          </section>

          <section className="panel how-panel"><div className="section-kicker">HOW IT WORKS</div><h2>From answer to evidence</h2><div className="steps"><div className="step"><div className="step-icon"><FileCheck2 size={17}/></div><div><b>Extract claims</b><p>Separate checkable statements from the text.</p></div></div><div className="step"><div className="step-icon"><Globe2 size={17}/></div><div><b>Find evidence</b><p>Discover relevant public sources for each claim.</p></div></div><div className="step"><div className="step-icon"><BrainCircuit size={17}/></div><div><b>Assess carefully</b><p>Identify support, conflicts, and evidence gaps.</p></div></div><div className="step"><div className="step-icon"><FileDown size={17}/></div><div><b>Export a report</b><p>Keep claim-level explanations and source links.</p></div></div></div><div className="note-card"><Sparkles size={16}/><div><b>Built for transparency</b><p>When no AI key is configured, the demo will not pretend that search results prove a claim.</p></div></div></section>
        </div>

        {result && <section className="results-section"><div className="results-heading"><div><div className="section-kicker">02 / ANALYSIS RESULTS</div><h2>{result.title}</h2><p>{result.summary}</p></div><button className="secondary-btn" onClick={exportReport}><FileDown size={16}/> Export report</button></div>
          <div className="result-meta"><span className="mode-pill"><Activity size={13}/>{result.mode}</span><span><Clock3 size={13}/>{result.elapsed_ms} ms</span><span className="overall">{result.overall_status}</span></div>
          <div className="filter-row">{[['all','All claims'],['potentially_supported','Potentially supported'],['contradicted','Contradicted'],['insufficient_evidence','Insufficient evidence'],['needs_review','Needs review']].map(([v,l])=><button key={v} className={filter===v?'filter active-filter':'filter'} onClick={()=>setFilter(v)}>{l}</button>)}</div>
          <div className="claim-list">{visibleClaims.map((c,i)=><article className="claim-card" key={i}><div className="claim-top"><div className="claim-number">CLAIM {String(i+1).padStart(2,'0')}</div><StatusBadge status={c.status}/></div><h3>{c.claim}</h3><p className="explanation">{c.explanation}</p><div className="claim-foot"><span>Model confidence: {c.confidence}%</span><span>{c.evidence.length} source(s) found</span></div>{c.evidence.length>0 && <div className="evidence-list"><div className="evidence-title">DISCOVERED SOURCES <span>Open and verify original context</span></div>{c.evidence.map((e,j)=><a className="source" href={e.url} target="_blank" rel="noreferrer" key={j}><div className="source-icon"><Globe2 size={15}/></div><div className="source-text"><b>{e.title}</b><small>{e.source} · {e.snippet}</small></div><ExternalLink size={15}/></a>)}</div>}</article>)}</div>
          <div className="disclaimer"><CircleAlert size={17}/><p><b>Human verification required.</b> {result.disclaimer}</p></div>
        </section>}
        <footer><span>CLAIMTRACE AI <i>·</i> BUILT BY THE AI SYNDICATE</span><span>Research assistance, with evidence in view.</span></footer>
      </section>
    </main>
  </div>
}

function StatusBadge({status}) {
  const map = {potentially_supported:['Potentially supported','supported',CheckCircle2], contradicted:['Contradicted','contradicted',XCircle], insufficient_evidence:['Insufficient evidence','insufficient',CircleAlert], needs_review:['Needs human review','review',CircleAlert]}
  const [label, cls, Icon] = map[status] || map.needs_review
  return <span className={`status-badge ${cls}`}><Icon size={13}/>{label}</span>
}

createRoot(document.getElementById('root')).render(<App />)
