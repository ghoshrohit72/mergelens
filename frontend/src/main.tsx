import React, {useEffect,useState,useRef} from 'react';
import {createRoot} from 'react-dom/client';
import {Activity,ArrowDownToLine,ArrowLeft,ArrowRight,ArrowUpRight,CheckCircle2,ChevronDown,ChevronRight,Clock3,Code2,FileLock2,GitBranch,GitCommitHorizontal,GitMerge,History as HistoryIcon,Info,LayoutDashboard,Link2,Menu,RefreshCw,Settings2,Shield,ShieldAlert,ShieldCheck,TriangleAlert,X,XCircle} from 'lucide-react';
import type {Bundle,Passport,Check,History,Rule,Status} from './types';
import './style.css';

const labels:Record<Status,string>={verified:'Verified',stale:'Stale',missing:'Missing',failed:'Failed',pending:'Pending',invalid:'Invalid'};
const icons={verified:CheckCircle2,stale:Clock3,missing:TriangleAlert,failed:XCircle,pending:Clock3,invalid:TriangleAlert};
const short=(s:string)=>s.slice(0,7);
const time=(s:string)=>new Date(s).toLocaleString(undefined,{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'});
const scenarios=[{id:'drift',name:'Evidence drift',hint:'Stale scan + missing migration'},{id:'ready',name:'Release ready',hint:'All required checks verified'},{id:'failed',name:'Failed integration',hint:'Newest job attempt failed'}];
async function api<T>(path:string,body?:unknown):Promise<T>{
  const r=await fetch('/api'+path,body===undefined?undefined:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  if(!r.ok){const e=await r.json().catch(()=>({detail:r.statusText}));throw new Error(typeof e.detail==='string'?e.detail:JSON.stringify(e.detail));}
  return r.json();
}
function StatusBadge({status}:{status:Status}){const Icon=icons[status];return <span className={'status '+status}><Icon size={15}/>{labels[status]}</span>}
function safeLink(s:string|null|undefined){try{const u=new URL(s||''); return u.protocol==='https:'&&!u.username&&!u.password&&!u.port&&['github.com','gitlab.com'].includes(u.hostname)?u.href:null}catch{return null}}
function saveFile(p:Passport){const b=new Blob([JSON.stringify(p,null,2)+'\n'],{type:'application/json'});const url=URL.createObjectURL(b);const a=document.createElement('a');a.href=url;a.download='mergelens-passport-'+short(p.input.target_commit)+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function App(){
  const [page,setPage]=useState<'overview'|'policies'|'history'|'integration'>('overview');
  const [selected,setSelected]=useState('drift');
  const [bundle,setBundle]=useState<Bundle|null>(null);
  const [passport,setPassport]=useState<Passport|null>(null);
  const [history,setHistory]=useState<History[]>([]);
  const [detail,setDetail]=useState<Check|null>(null);
  const [filter,setFilter]=useState<'all'|'blocking'|'verified'>('all');
  const [busy,setBusy]=useState(true);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [saved,setSaved]=useState(false);
  const [provider,setProvider]=useState<'github'|'gitlab'>('github');
  const [importAvailability,setImportAvailability]=useState({github:false,gitlab:false});
  const importEnabled=importAvailability[provider];
  const [project,setProject]=useState('');
  const [branch,setBranch]=useState('main');
  const [workflow,setWorkflow]=useState('ci.yml');
  const [mobile,setMobile]=useState(false);
  const detailClose=useRef<HTMLButtonElement>(null);
  const previousFocus=useRef<HTMLElement|null>(null);
  function closeDetail(){setDetail(null);previousFocus.current?.focus()}
  useEffect(()=>{if(detail){detailClose.current?.focus();const onKey=(e:KeyboardEvent)=>{if(e.key==='Escape')closeDetail();if(e.key==='Tab'){const items=Array.from(document.querySelectorAll<HTMLElement>('.drawer button:not(:disabled),.drawer a[href]'));const first=items[0],last=items.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();last?.focus()}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first?.focus()}}};window.addEventListener('keydown',onKey);return()=>window.removeEventListener('keydown',onKey)}},[detail]);
  function showDetail(check:Check){previousFocus.current=document.activeElement as HTMLElement;setDetail(check)}
  async function loadScenario(id:string){setBusy(true);setError('');setNotice('');setDetail(null);try{const result=await api<{bundle:Bundle;passport:Passport}>('/scenarios/'+id);setSelected(id);setBundle(result.bundle);setPassport(result.passport);setSaved(false);setFilter('all')}catch(e){setError(String(e))}finally{setBusy(false)}}
  async function loadHistory(){try{setHistory(await api<History[]>('/history'))}catch(e){setError(String(e))}}
  useEffect(()=>{void loadScenario('drift');void api<{gitlab_import_enabled:boolean;github_import_enabled:boolean}>('/meta').then(x=>setImportAvailability({github:!!x.github_import_enabled,gitlab:!!x.gitlab_import_enabled})).catch(()=>{});void loadHistory()},[]);
  async function runEvaluation(){if(!bundle)return false;setBusy(true);setError('');setNotice('');try{const result=await api<{id:string;passport:Passport}>('/evaluate',bundle);setPassport(result.passport);setSaved(true);setNotice('Evaluation complete. Passport saved to history.');await loadHistory();return true}catch(e){setError(String(e));return false}finally{setBusy(false)}}
  async function openHistory(id:string){setBusy(true);setError('');setNotice('');try{const p=await api<Passport>('/history/'+id);setPassport(p);setBundle(p.input);setSelected('history');setSaved(true);setFilter('all');setPage('overview')}catch(e){setError(String(e))}finally{setBusy(false)}}
  async function importRepo(e:React.FormEvent){
    e.preventDefault();setBusy(true);setError('');setNotice('');setDetail(null);
    try{
      const data=await api<{bundle:Bundle;passport:Passport}>('/import/'+provider,provider==='github'?{project,branch,workflow}:{project,branch});
      setBundle(data.bundle);setPassport(data.passport);setSelected(provider);setSaved(false);setFilter('all');setPage('overview');
      setNotice('Repository imported. Review the starter policy against your required job names before evaluating.');
    }catch(e){setError(String(e))}finally{setBusy(false)}
  }
  function chooseProvider(value:'github'|'gitlab'){
    if(value!==provider){setProvider(value);setProject('');setBranch('main');setWorkflow('ci.yml');setError('');setNotice('')}
  }
  function reopenImport(){
    if(bundle?.source==='github'||bundle?.source==='gitlab'){
      setProvider(bundle.source);setProject(bundle.project);setBranch(bundle.ref);setWorkflow(bundle.workflow||'ci.yml');nav('integration');
    }
  }
  function updateRule(index:number,part:Partial<Rule>){if(bundle){setBundle({...bundle,rules:bundle.rules.map((r,i)=>i===index?{...r,...part}:r)});setSaved(false)}}
  const dirty=!!bundle&&!!passport&&JSON.stringify(bundle.rules)!==JSON.stringify(passport.input.rules);
  const nav=(key:typeof page)=>{setPage(key);setMobile(false);setError('');setNotice('');if(key==='history')void loadHistory()};
  const navs=[{key:'overview',title:'Release overview',icon:LayoutDashboard},{key:'policies',title:'Release policy',icon:Settings2},{key:'history',title:'Evaluation history',icon:HistoryIcon},{key:'integration',title:'Repository integration',icon:Link2}] as const;
  const visibleChecks=passport?.checks.filter(c=>filter==='all'||(filter==='blocking'&&c.required&&c.status!=='verified')||(filter==='verified'&&c.status==='verified'))||[];
  return <div className="app">
    <aside className={'sidebar '+(mobile?'open':'')}>
      <div className="brand"><div className="logo"><ShieldCheck size={25}/></div><div><strong>MergeLens</strong><span>Release intelligence</span></div></div>
      <div className="workspace"><div className="workspace-avatar"><GitBranch size={19}/></div><div><strong>Release workspace</strong><span>Local instance</span></div></div>
      <nav aria-label="Main navigation">{navs.map(n=><button key={n.key} className={page===n.key?'nav active':'nav'} onClick={()=>nav(n.key)}><n.icon size={18}/><span>{n.title}</span>{page===n.key&&<ChevronRight size={16}/>}</button>)}</nav>
      <div className="side-bottom"><span className="online-dot"/>{bundle?"Policy engine available":"Local policy engine"} <small>v0.1.0</small></div>
    </aside>
    <div className="main">
      <header><div className="breadcrumbs"><button aria-label="Toggle navigation" className="mobile-menu" onClick={()=>setMobile(!mobile)}><Menu/></button><span>Workspace</span><ChevronRight size={14}/><strong>{navs.find(n=>n.key===page)?.title}</strong></div><div className="head-right"><span className="pill"><span className="online-dot"/>{bundle?.source==='github'?'GitHub data':bundle?.source==='gitlab'?'GitLab data':bundle?.source==='manual'?'Manual evidence':'Synthetic demo'}</span><div className="avatar" title="Local workspace">ML</div></div></header>
      <main>
        {error&&<div role="alert" className="alert error"><XCircle size={18}/>{error}<button onClick={()=>setError('')} aria-label="Dismiss error"><X size={16}/></button></div>}
        {notice&&<div role="status" className="alert success"><CheckCircle2 size={18}/>{notice}<button onClick={()=>setNotice('')} aria-label="Dismiss notification"><X size={16}/></button></div>}
        {page==='overview'&&<>
          <div className="page-title"><div><div className="eyebrow"><GitMerge size={15}/> PRE-RELEASE REVIEW</div><h1>Release overview</h1><p>Verify that every required check supports the exact release candidate.</p></div><div className="actions"><button className="button secondary" disabled={!passport||dirty} onClick={()=>passport&&saveFile(passport)}><ArrowDownToLine size={17}/> Export passport</button><button className="button primary" disabled={busy||!bundle} onClick={()=>void runEvaluation()}><RefreshCw size={17} className={busy?'spin':''}/> Evaluate release</button></div></div>
          <div className="scenario-bar"><div><span className="muted small">DEMO SCENARIO</span><div className="scenario-group">{scenarios.map(s=><button title={s.hint} className={selected===s.id?'seg selected':'seg'} key={s.id} disabled={busy} onClick={()=>void loadScenario(s.id)}>{s.name}</button>)}</div></div><div className="target"><span className="muted small">RELEASE CANDIDATE</span><div><GitBranch size={16}/><strong>{bundle?.ref||'—'}</strong><span className="sep"/> <GitCommitHorizontal size={18}/><code>{bundle?short(bundle.target_commit):'—'}</code></div></div></div>
          {(bundle?.source==='github'||bundle?.source==='gitlab')&&<div className="import-context"><div><strong>{bundle.source==='github'?'GitHub Actions':'GitLab CI'}</strong> · {bundle.project}{bundle.workflow&&<span> · {bundle.workflow}</span>}<p>Point-in-time evidence. Re-import to check the latest state; this resets the starter policy.</p></div><button className="button secondary" onClick={reopenImport} disabled={busy}><RefreshCw size={16}/> Re-import</button></div>}
          {dirty&&<div className="alert warning"><TriangleAlert size={18}/> Policy changed. Evaluate again to refresh the decision.</div>}
          {!passport?<div className="card loading">{busy?'Loading release evidence…':'No evidence loaded'}</div>:<>
            <section className={'verdict '+(passport.verdict==='ready'?'pass':'block')}><div className="verdict-content"><div className="verdict-icon">{passport.verdict==='ready'?<ShieldCheck size={32}/>:<ShieldAlert size={32}/>}</div><div><div className="eyebrow">POLICY DECISION</div><h2>{passport.verdict==='ready'?'Ready for release':'Release blocked'}</h2><p>{passport.verdict==='ready'?'All mandatory checks are verified against this commit.':passport.blockers+' required '+(passport.blockers===1?'check needs':'checks need')+' attention before deployment.'}</p></div></div><div className="verdict-meta"><span>{bundle?.project}</span><strong>{saved?'Saved evaluation':'Preview · not saved'}</strong><small>{time(passport.evaluated_at)}</small></div></section>
            <div className="metrics">
              <Metric title="Verified checks" count={passport.counts.verified} total={passport.checks.length} icon={CheckCircle2} tone="green" note="Fresh and commit-matched"/>
              <Metric title="Stale evidence" count={passport.counts.stale} icon={Clock3} tone="amber" note="Commit or freshness mismatch"/>
              <Metric title="Missing / incomplete" count={passport.counts.missing+passport.counts.pending+passport.counts.invalid} icon={TriangleAlert} tone="blue" note="Needs new evidence"/>
              <Metric title="Blocking checks" count={passport.blockers} icon={ShieldAlert} tone="red" note="Required checks not verified"/>
            </div>
            <section className="card evidence-card"><div className="section-heading"><div><h2>Release evidence</h2><p>Each check is evaluated against the target commit and policy.</p></div><div className="tabs" aria-label="Filter evidence">{(['all','blocking','verified'] as const).map(f=><button className={filter===f?'tab active':'tab'} onClick={()=>setFilter(f)} key={f}>{f==='all'?'All checks':f==='blocking'?'Blocking':'Verified'}</button>)}</div></div>
            <div className="table-wrap"><table><thead><tr><th>Check</th><th>Evidence commit</th><th>{bundle?.source==='github'?'Workflow run':'Pipeline'}</th><th>Decision</th><th aria-label="Details"></th></tr></thead><tbody>{visibleChecks.map(c=><tr key={c.job}><td><div className="check-name"><div className="check-icon"><FileLock2 size={18}/></div><div><strong>{c.label}</strong><span>{c.required?'Required':'Optional'} · {c.max_age_hours}h freshness</span></div></div></td><td>{c.evidence?<code className={c.evidence.commit===passport.input.target_commit?'commit':'commit stale-commit'}>{short(c.evidence.commit)}</code>:<span className="muted">No evidence</span>}</td><td data-run-label={bundle?.source==='github'?'Run':'Pipeline'}>{c.evidence?<span className="mono">#{c.evidence.pipeline_id}</span>:<span className="muted">—</span>}</td><td><StatusBadge status={c.status}/></td><td><button className="icon-button" aria-label={'Inspect '+c.label} onClick={()=>showDetail(c)}><ChevronRight size={19}/></button></td></tr>)}</tbody></table>{visibleChecks.length===0&&<div className="empty">No checks match this filter.</div>}</div></section>
            <div className="bottom-grid"><section className="card next"><div className="section-heading"><div><h2>{passport.blockers?'What needs attention':'Release passport'}</h2><p>{passport.blockers?'Resolve these checks and evaluate again.':'A portable snapshot of policy and evidence.'}</p></div></div>{passport.checks.filter(c=>c.required&&c.status!=='verified').map(c=><button className="issue-row" key={c.job} onClick={()=>showDetail(c)}><TriangleAlert size={18}/><div><strong>{c.label}</strong><span>{c.reason}</span></div><ChevronRight size={17}/></button>)}{passport.blockers===0&&<div className="verified-callout"><CheckCircle2 size={22}/><span>All required checks satisfied. Export and independently verify the passport digest.</span></div>}</section>
            <section className="card integrity"><div className="section-heading"><div><h2>Evidence integrity</h2><p>SHA-256 of the evaluation snapshot</p></div><Shield size={22}/></div><code className="hash">{passport.integrity_sha256}</code><p className="note"><Info size={16}/> A digest detects edits when compared with a trusted copy; it is not a digital signature or proof of authenticity.</p></section></div>
          </>}
        </>}
        {page==='policies'&&<>
          <div className="page-title"><div><div className="eyebrow"><Settings2 size={15}/> POLICY CONFIGURATION</div><h1>Release policy</h1><p>Choose which CI jobs must succeed on the target commit, and how recent their evidence must be.</p></div><button className="button primary" disabled={!bundle||busy} onClick={async()=>{if(await runEvaluation())setPage('overview')}}><RefreshCw size={17}/> Apply & evaluate</button></div>
          <section className="card policy-card"><div className="section-heading"><div><h2>Required evidence rules</h2><p>Job names must match the selected CI workflow exactly. The starter policy is not automatically inferred from successful jobs.</p></div><button className="button secondary" onClick={()=>bundle&&setBundle({...bundle,rules:[...bundle.rules,{job:'new-check-'+bundle.rules.length,label:'New check',required:true,max_age_hours:24}]})} disabled={!bundle}>Add rule</button></div>
          {bundle?.rules.map((r,i)=><div className="rule-row" key={i}><label>Label<input value={r.label} maxLength={100} onChange={e=>updateRule(i,{label:e.target.value})}/></label><label>CI job name<input list="evidence-job-names" value={r.job} maxLength={100} onChange={e=>updateRule(i,{job:e.target.value})}/></label><label>Freshness (hours)<input type="number" min={1} max={720} value={r.max_age_hours} onChange={e=>updateRule(i,{max_age_hours:Number(e.target.value)})}/></label><label className="required"><input type="checkbox" checked={r.required} onChange={e=>updateRule(i,{required:e.target.checked})}/> Required</label><button className="icon-button" aria-label={'Remove '+r.label} onClick={()=>bundle&&setBundle({...bundle,rules:bundle.rules.filter((_,j)=>i!==j)})}><X size={19}/></button></div>)}
          <datalist id="evidence-job-names">{Array.from(new Set(bundle?.evidence.map(e=>e.job)||[])).sort().map(name=><option key={name} value={name}/>)}</datalist>
          <div className="policy-footer"><Info size={17}/> Required rules block the release whenever evidence is not verified. Optional rules remain visible without blocking.</div></section>
          <section className="card json"><div className="section-heading"><div><h2>Policy preview</h2><p>Explicit, auditable configuration used in the evaluation.</p></div><Code2 size={21}/></div><pre>{JSON.stringify(bundle?.rules||[],null,2)}</pre></section>
        </>}
        {page==='history'&&<>
          <div className="page-title"><div><div className="eyebrow"><HistoryIcon size={15}/> AUDIT TRAIL</div><h1>Evaluation history</h1><p>Review stored evidence snapshots and past release decisions.</p></div><button className="button secondary" onClick={()=>void loadHistory()}><RefreshCw size={17}/> Refresh</button></div>
          <section className="card"><div className="section-heading"><div><h2>Recent evaluations</h2><p>{history.length} saved evaluation{history.length===1?'':'s'}</p></div></div>{history.length===0?<div className="empty-state"><HistoryIcon size={35}/><h3>No saved evaluations yet</h3><p>Run a release evaluation to create the first passport.</p><button className="button primary" onClick={()=>setPage('overview')}>Open release overview <ArrowRight size={16}/></button></div>:<div className="table-wrap"><table><thead><tr><th>Project</th><th>Commit</th><th>Evaluated</th><th>Decision</th><th>Blockers</th><th></th></tr></thead><tbody>{history.map(h=><tr key={h.id}><td>{h.project}<span className="subline">{h.source}</span></td><td><code className="commit">{short(h.target_commit)}</code></td><td>{time(h.evaluated_at)}</td><td><span className={'status '+(h.verdict==='ready'?'verified':'failed')}>{h.verdict==='ready'?'Ready':'Blocked'}</span></td><td>{h.blockers}</td><td><button disabled={busy} className="icon-button" aria-label={'Open evaluation '+h.id} onClick={()=>void openHistory(h.id)}><ChevronRight size={18}/></button></td></tr>)}</tbody></table></div>}</section>
        </>}
        {page==='integration'&&<>
          <div className="page-title"><div><div className="eyebrow"><GitBranch size={15}/> DATA SOURCE</div><h1>Repository integration</h1><p>Import CI evidence from a GitHub or GitLab repository.</p></div></div>
          <section className="card integration-card">
            <div className="section-heading"><div><h2>Connect a repository</h2><p>Read-only import of the branch head and recent CI jobs.</p></div><span className={'status '+(importEnabled?'verified':'pending')}>{importEnabled?'Enabled':'Disabled'}</span></div>
            <div className="provider-picker" role="group" aria-label="Repository provider">
              <button className={provider==='github'?'tab active':'tab'} type="button" aria-pressed={provider==='github'} disabled={busy} onClick={()=>chooseProvider('github')}>GitHub Actions</button>
              <button className={provider==='gitlab'?'tab active':'tab'} type="button" aria-pressed={provider==='gitlab'} disabled={busy} onClick={()=>chooseProvider('gitlab')}>GitLab CI</button>
            </div>
            {!importEnabled&&<div className="alert warning"><Info size={18}/> Live import is disabled by default. Set {provider==='github'?'ENABLE_GITHUB_IMPORT=true':'ENABLE_GITLAB_IMPORT=true'} on a trusted local instance and restart the backend.</div>}
            <form onSubmit={importRepo}>
              <label>{provider==='github'?'GitHub repository URL or owner/repo':'Project ID or namespace/project'}<input required maxLength={255} placeholder={provider==='github'?'https://github.com/ghoshrohit72/mergelens':'example/orbit-api'} value={project} onChange={e=>setProject(e.target.value)} disabled={busy}/></label>
              <label>Branch<input required maxLength={255} placeholder="main" value={branch} onChange={e=>setBranch(e.target.value)} disabled={busy}/></label>
              {provider==='github'&&<label>Workflow filename or ID<input required maxLength={100} placeholder="ci.yml" value={workflow} onChange={e=>setWorkflow(e.target.value)} disabled={busy}/><span className="field-hint">Choose a workflow file from .github/workflows. Imports the latest attempt of up to five recent push runs.</span></label>}
              <button className="button primary" disabled={!importEnabled||busy}><GitBranch size={17}/> {busy?'Importing…':'Import evidence'}</button>
            </form>
            <p className="note"><Shield size={18}/> {provider==='github'?'Public GitHub repositories need no token. For private repositories, use a server-side read-only token restricted to one repository.':'For private GitLab projects, configure a read-only token in the server environment.'} Never put tokens in the browser or commit them to Git.</p>
          </section>
          <section className="card"><div className="section-heading"><div><h2>Try with synthetic evidence</h2><p>No credentials or external connectivity required.</p></div><button className="button secondary" onClick={()=>{setPage('overview');void loadScenario('drift')}}>Open demo <ArrowRight size={16}/></button></div></section>
        </>}
        <footer><span>MergeLens · Open-source MVP</span><span>Decisions are policy-based, not deployment authorizations.</span></footer>
      </main>
    </div>
    {detail&&<div className="overlay" onClick={closeDetail}><aside role="dialog" aria-modal="true" aria-label={'Evidence details: '+detail.label} className="drawer" onClick={e=>e.stopPropagation()}><div className="drawer-top"><div><div className="eyebrow">EVIDENCE DETAILS</div><h2>{detail.label}</h2></div><button className="icon-button" ref={detailClose} onClick={closeDetail} aria-label="Close details"><X size={24}/></button></div><StatusBadge status={detail.status}/><div className="explanation"><h3>Why this decision?</h3><p>{detail.reason}</p></div><dl><dt>Target commit</dt><dd><code>{passport?.input.target_commit}</code></dd><dt>Evidence commit</dt><dd><code>{detail.evidence?.commit||'Not available'}</code></dd><dt>Job status</dt><dd>{detail.evidence?.status||'Not available'}</dd><dt>{bundle?.source==='github'?'Workflow run / job':'Pipeline / job'}</dt><dd>{detail.evidence?'#'+detail.evidence.pipeline_id+' / #'+detail.evidence.job_id:'Not available'}</dd>{detail.evidence?.run_attempt&&<><dt>Run attempt</dt><dd>#{detail.evidence.run_attempt}</dd></>}<dt>Collected</dt><dd>{detail.evidence?time(detail.evidence.collected_at):'Not available'}</dd><dt>Freshness policy</dt><dd>{detail.max_age_hours} hours · {detail.required?'Required':'Optional'}</dd></dl>{safeLink(detail.evidence?.url)&&<a className="button secondary" href={safeLink(detail.evidence?.url)!} target="_blank" rel="noreferrer">Open {bundle?.source==='github'?'GitHub':'GitLab'} job <ArrowUpRight size={17}/></a>}<div className="explanation"><h3>Suggested next step</h3><p>{detail.status==='verified'?'No immediate action needed. Re-evaluate if the candidate commit changes.':detail.status==='failed'?'Investigate the failing job and re-run it for the current commit.':detail.status==='missing'?'Run the required CI job using the release candidate and collect its result.': 'Collect a successful, fresh job result for the exact candidate commit.'}</p></div></aside></div>}
  </div>
}
function Metric({title,count,total,icon:Icon,tone,note}:{title:string;count:number;total?:number;icon:typeof Shield;tone:string;note:string}){return <article className="metric"><div className="metric-top"><span>{title}</span><div className={'metric-icon '+tone}><Icon size={19}/></div></div><div className="metric-number">{count}{total!==undefined&&<span>/{total}</span>}</div><p>{note}</p></article>}
createRoot(document.getElementById('root')!).render(<App/>);
