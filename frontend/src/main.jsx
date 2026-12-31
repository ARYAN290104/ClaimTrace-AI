import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import {
  Activity,
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  CircleAlert,
  Clock3,
  ExternalLink,
  FileDown,
  Fingerprint,
  Globe2,
  LoaderCircle,
  Search,
  ShieldCheck,
  Sparkles,
  XCircle,
} from 'lucide-react';
import './style.css';

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const sample = `The World Health Organization was established in 1948. The internet was invented in 1995. Solar power is the largest source of electricity in every country. The United Nations has 193 member states.`;

const FILTERS = [
  ['all', 'All claims'],
  ['potentially_supported', 'Potentially supported'],
  ['contradicted', 'Contradicted'],
  ['insufficient_evidence', 'Insufficient evidence'],
  ['needs_review', 'Needs review'],
];

function App() {
  const [text, setText] = useState('');
  const [topic, setTopic] = useState('');
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [health, setHealth] = useState('checking');
  const [filter, setFilter] = useState('all');
  const [showAbout, setShowAbout] = useState(false);

  useEffect(() => {
    let active = true;

    fetch(`${API}/api/health`)
      .then((response) => {
        if (!response.ok) throw new Error('API unavailable');
        return response.json();
      })
      .then((data) => {
        if (active) setHealth(data.status === 'ok' ? 'online' : 'offline');
      })
      .catch(() => {
        if (active) setHealth('offline');
      });

    return () => {
      active = false;
    };
  }, []);

  const visibleClaims = useMemo(
    () => result?.claims?.filter((claim) => filter === 'all' || claim.status === filter) || [],
    [result, filter]
  );

  // Automatically bring the user to the evidence as soon as analysis finishes.
  useEffect(() => {
    if (!result) return;
    requestAnimationFrame(() => {
      document.getElementById('analysis-results')?.scrollIntoView({
        behavior: 'smooth',
        block: 'start',
      });
    });
  }, [result]);

  async function analyze() {
    if (text.trim().length < 30) {
      setError('Enter at least 30 characters so ClaimTrace has enough context to analyse.');
      return;
    }

    setBusy(true);
    setError('');
    setResult(null);
    setFilter('all');

    try {
      const response = await fetch(`${API}/api/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, topic }),
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        const detail = typeof data.detail === 'string' ? data.detail : 'Analysis failed. Check that the API server is running.';
        throw new Error(detail);
      }

      setResult(data);
    } catch (err) {
      setError(err.message || 'Could not connect to the ClaimTrace API.');
    } finally {
      setBusy(false);
    }
  }

  function exportReport() {
    if (!result) return;

    const lines = [
      `# ${result.title || 'ClaimTrace AI report'}`,
      '',
      result.summary || '',
      '',
      `Mode: ${result.mode || 'Not specified'}`,
      `Elapsed: ${result.elapsed_ms ?? 'N/A'} ms`,
      '',
      ...(result.claims || []).flatMap((claim, index) => [
        `## Claim ${index + 1}: ${claim.claim}`,
        `Status: ${claim.status}`,
        `Confidence: ${claim.confidence}%`,
        claim.explanation || '',
        '',
        '### Evidence',
        ...(claim.evidence?.length
          ? claim.evidence.map((evidence) => `- [${evidence.title}](${evidence.url}) — ${evidence.snippet || ''}`)
          : ['- No sources returned']),
        '',
      ]),
      '## Important limitation',
      result.disclaimer || 'Review original sources before drawing conclusions.',
    ];

    const blob = new Blob([lines.join('\n')], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'claimtrace-report.md';
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#top" aria-label="ClaimTrace AI home">
          <span className="brand-mark"><Fingerprint size={21} /></span>
          <span className="brand-copy">
            <strong>claimtrace<span>AI</span></strong>
            <small>RESEARCH WORKSPACE</small>
          </span>
        </a>

        <div className="sidebar-label">WORKSPACE</div>
        <a className="nav-link active" href="#analyze"><Search size={17} /> Claim analysis</a>
        <button
          className="nav-link"
          type="button"
          onClick={() => document.getElementById('how-it-works')?.scrollIntoView({ behavior: 'smooth', block: 'center' })}
        ><BookOpen size={17} /> How it works</button>

        <div className="sidebar-bottom">
          <div className={`api-status ${health}`}>
            <span className="status-dot" />
            <span>{health === 'online' ? 'API connected' : health === 'checking' ? 'Checking API…' : 'API unavailable'}</span>
          </div>
          <button className="workspace-owner" type="button" onClick={() => setShowAbout(true)} aria-label="About Aryan Patel">
            <span className="owner-avatar">AP</span>
            <span className="owner-details"><strong>Aryan Patel</strong><small>Independent research</small></span>
          </button>
        </div>
      </aside>

      <main className="main-content" id="top">
        <header className="topbar">
          <div className="breadcrumb">Workspace <span>/</span> <strong>Claim analysis</strong></div>
          <div className="project-tag"><span className="status-dot online" /> Open-source project</div>
        </header>

        <div className="page-content">
          <section className="hero">
            <div className="eyebrow"><Sparkles size={14} /> EVIDENCE-AWARE RESEARCH</div>
            <h1>Look closer.<br /><span>Follow the evidence.</span></h1>
            <p>Turn long answers into checkable claims. Explore relevant sources, spot evidence gaps, and keep human judgement in the loop.</p>
            <div className="hero-points">
              <span><ShieldCheck size={15} /> Evidence-first</span>
              <span><Globe2 size={15} /> Source-linked</span>
              <span><Activity size={15} /> Human-reviewed</span>
            </div>
          </section>

          <section className="workspace-grid" id="analyze">
            <div className="surface input-card">
              <div className="card-heading">
                <div>
                  <div className="overline">START HERE</div>
                  <h2>Analyse a text</h2>
                  <p>Paste a paragraph, article excerpt, or AI-generated answer.</p>
                </div>
                <div className="heading-icon"><Search size={19} /></div>
              </div>

              <label className="field-label" htmlFor="topic">REPORT TITLE <span>OPTIONAL</span></label>
              <input
                id="topic"
                className="text-input"
                value={topic}
                onChange={(event) => setTopic(event.target.value)}
                placeholder="e.g. Renewable energy claims"
                maxLength={160}
              />

              <div className="textarea-heading">
                <label className="field-label" htmlFor="research">YOUR TEXT</label>
                <button className="sample-button" type="button" onClick={() => {
                  setText(sample);
                  setTopic('Sample research: checking factual claims');
                  setError('');
                }}>Use sample text</button>
              </div>
              <textarea
                id="research"
                className="research-input"
                value={text}
                onChange={(event) => setText(event.target.value)}
                placeholder="Paste your text here. ClaimTrace will identify factual claims and look for relevant public evidence…"
                maxLength={12000}
              />
              <div className="input-meta">
                <span>{text.length.toLocaleString()} / 12,000 characters</span>
                <span>Minimum 30 characters</span>
              </div>

              {error && <div className="error-message" role="alert"><CircleAlert size={17} /> {error}</div>}

              <button className="primary-button" type="button" onClick={analyze} disabled={busy || text.trim().length < 30}>
                {busy ? <><LoaderCircle className="spin" size={17} /> Analysing claims…</> : <><Sparkles size={17} /> Analyse evidence <ArrowUpRight size={17} /></>}
              </button>
              <div className="privacy-note"><ShieldCheck size={15} /> Your text is processed by your configured backend. Avoid submitting confidential information.</div>
            </div>

            <aside className="surface guide-card" id="how-it-works">
              <div className="overline">THE PROCESS</div>
              <h2>From text to insight</h2>
              <p className="guide-intro">A clear workflow for exploring factual statements.</p>
              <div className="process-list">
                <div className="process-item">
                  <div className="process-icon"><Fingerprint size={17} /></div>
                  <div><strong>Extract claims</strong><p>Break text into individual checkable statements.</p></div>
                </div>
                <div className="process-item">
                  <div className="process-icon"><Globe2 size={17} /></div>
                  <div><strong>Find sources</strong><p>Search for relevant public-web evidence.</p></div>
                </div>
                <div className="process-item">
                  <div className="process-icon"><Activity size={17} /></div>
                  <div><strong>Review evidence</strong><p>Surface support, conflicts, and missing context.</p></div>
                </div>
                <div className="process-item">
                  <div className="process-icon"><FileDown size={17} /></div>
                  <div><strong>Export findings</strong><p>Save a report with claim-level source links.</p></div>
                </div>
              </div>
              <div className="transparency-note">
                <ShieldCheck size={17} />
                <div><strong>Transparency matters</strong><p>Search results are evidence to review—not automatic proof that a claim is true.</p></div>
              </div>
            </aside>
          </section>

          {result && (
            <section className="results-section" id="analysis-results" aria-live="polite">
              <div className="results-header">
                <div>
                  <div className="overline">ANALYSIS COMPLETE</div>
                  <h2>{result.title || 'Analysis results'}</h2>
                  <p>{result.summary}</p>
                </div>
                <button className="secondary-button" type="button" onClick={exportReport}><FileDown size={16} /> Export report</button>
              </div>

              <div className="result-summary">
                <span className="mode-chip"><Activity size={14} /> {result.mode}</span>
                <span><Clock3 size={14} /> {result.elapsed_ms} ms</span>
                <strong>{result.overall_status}</strong>
              </div>

              <div className="filter-list" aria-label="Filter claims">
                {FILTERS.map(([value, label]) => (
                  <button key={value} type="button" className={filter === value ? 'filter-chip selected' : 'filter-chip'} onClick={() => setFilter(value)}>{label}</button>
                ))}
              </div>

              {visibleClaims.length === 0 ? (
                <div className="empty-state">No claims match this filter.</div>
              ) : (
                <div className="claim-grid">
                  {visibleClaims.map((claim, index) => (
                    <article className="claim-card" key={`${claim.claim}-${index}`}>
                      <div className="claim-card-top">
                        <span className="claim-index">CLAIM {String(index + 1).padStart(2, '0')}</span>
                        <StatusBadge status={claim.status} />
                      </div>
                      <h3>{claim.claim}</h3>
                      <p className="claim-explanation">{claim.explanation}</p>
                      <div className="claim-metadata">
                        <span>Confidence: {claim.confidence}%</span>
                        <span>{claim.evidence?.length || 0} source(s)</span>
                      </div>
                      {!!claim.evidence?.length && (
                        <div className="evidence-section">
                          <div className="evidence-heading">SOURCES <span>Review original context</span></div>
                          {claim.evidence.map((evidence, evidenceIndex) => (
                            <a className="evidence-link" href={evidence.url} target="_blank" rel="noopener noreferrer" key={`${evidence.url}-${evidenceIndex}`}>
                              <span className="evidence-icon"><Globe2 size={15} /></span>
                              <span className="evidence-copy"><strong>{evidence.title || evidence.source || 'Source'}</strong><small>{evidence.source ? `${evidence.source} · ` : ''}{evidence.snippet}</small></span>
                              <ExternalLink size={15} />
                            </a>
                          ))}
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              )}

              <div className="disclaimer"><CircleAlert size={18} /><p><strong>Human verification required.</strong> {result.disclaimer}</p></div>
            </section>
          )}

          <footer className="footer">
            <span>CLAIMTRACE AI <i>·</i> BUILT BY ARYAN PATEL</span>
            <span>Research assistance, with evidence in view.</span>
          </footer>
        </div>
      </main>

      {showAbout && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setShowAbout(false);
        }}>
          <section className="about-modal" role="dialog" aria-modal="true" aria-labelledby="about-title">
            <button className="modal-close" type="button" onClick={() => setShowAbout(false)} aria-label="Close">×</button>
            <div className="owner-avatar modal-avatar">AP</div>
            <div className="overline">PROJECT CREATOR</div>
            <h2 id="about-title">Aryan Patel</h2>
            <p>Independent AI research and development.</p>
            <div className="about-divider" />
            <strong>About ClaimTrace AI</strong>
            <p>ClaimTrace AI helps explore factual claims in text by finding relevant public-web evidence. It is a research assistant: evidence and results should be reviewed by a human.</p>
            <button className="secondary-button modal-done" type="button" onClick={() => setShowAbout(false)}>Close</button>
          </section>
        </div>
      )}
    </div>
  );
}

function StatusBadge({ status }) {
  const badges = {
    potentially_supported: ['Potentially supported', 'supported', CheckCircle2],
    contradicted: ['Contradicted', 'contradicted', XCircle],
    insufficient_evidence: ['Insufficient evidence', 'insufficient', CircleAlert],
    needs_review: ['Needs human review', 'review', CircleAlert],
  };
  const [label, className, Icon] = badges[status] || badges.needs_review;

  return <span className={`status-badge ${className}`}><Icon size={13} /> {label}</span>;
}

createRoot(document.getElementById('root')).render(<App />);
