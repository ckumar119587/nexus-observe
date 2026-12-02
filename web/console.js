"use strict";

const $ = id => document.getElementById(id);
const escapeHtml = value => String(value ?? "").replace(/[&<>"']/g, c =>
  ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const money = value => new Intl.NumberFormat("en-US", {style:"currency", currency:"USD", maximumFractionDigits:0}).format(value);
const text = (id, value) => { $(id).textContent = value; };
let session, run, selected, busy = false;
let sampleOutcome = 'clear';
const scenarioName = key => session.scenarios[key];
const option = (value, label) => '<option value="' + escapeHtml(value) + '">' + escapeHtml(label) + '</option>';
const smallButton = (id, label, disabled = false) => '<button id="' + id + '"' + (disabled ? ' disabled' : '') + '>' + label + '</button>';
const table = (headers, rows) => '<div class="scroll"><table><thead><tr>' +
  headers.map(h => '<th>' + escapeHtml(h) + '</th>').join('') + '</tr></thead><tbody>' +
  rows.map(row => '<tr>' + row.map(v => '<td>' + escapeHtml(v ?? 'Unknown') + '</td>').join('') + '</tr>').join('') + '</tbody></table></div>';
const numbers = entries => '<div class="numbers">' + entries.map(([k,v]) =>
  '<div><strong>' + escapeHtml(v) + '</strong><span>' + escapeHtml(k) + '</span></div>').join('') + '</div>';
const pretty = v => '<pre>' + escapeHtml(JSON.stringify(v, null, 2)) + '</pre>';
const empty = msg => '<p class="empty">' + escapeHtml(msg) + '</p>';
const list = values => '<ul>' + values.map(v => '<li>' + escapeHtml(v) + '</li>').join('') + '</ul>';
const currentCase = () => run?.incidents.find(c => c.case_id === selected);
const download = () => '<a class="link" download href="/api/runs/' + run.run_id + '/download">Download synthetic evidence</a>';

function route() {
  const id = location.hash.slice(1);
  const view = document.querySelector('.view[id="' + (['challenge','value','architecture','command','simulation','operations','drio','proposal'].includes(id) ? id : 'challenge') + '"]');
  document.querySelectorAll('.view').forEach(v => { v.hidden = v !== view; });
  $('current-lineage').hidden = view.id !== 'drio';
  document.querySelectorAll('nav a').forEach(a => {
    if (a.hash === '#' + view.id) { a.setAttribute('aria-current','page'); text('page-name', a.textContent); }
    else a.removeAttribute('aria-current');
  });
  document.title = $('page-name').textContent + ' · Nexus Observe';
}
window.addEventListener('hashchange', route);
async function api(path, data, mutation = false) {
  const options = {cache:'no-store'};
  if (data !== undefined) {
    options.method = 'POST';
    options.headers = {'Content-Type':'application/json', 'X-Nexus-CSRF':session.csrf};
    if (mutation) options.headers['X-Nexus-Sequence'] = String(session.sequence);
    options.body = JSON.stringify(data);
  }
  const response = await fetch(path, options);
  const result = await response.json();
  if (session && result.sequence !== undefined) session.sequence = result.sequence;
  if (!response.ok && !result.decision) throw new Error(result.error || 'Local request failed.');
  return result;
}
async function perform(work) {
  if (busy) return;
  busy = true;
  $('content').setAttribute('aria-busy','true');
  text('notice','');
  try { await work(); } catch (error) {
    text('notice', error.message);
    try { session = await api('/api/session'); } catch { /* Leave the local connection error visible. */ }
  } finally { busy = false; $('content').removeAttribute('aria-busy'); }
}

const architecture = {
  'as-is': {title:'Fragmented monitoring', caption:'Each estate exposes a different alert stream. Operators reconstruct the customer-service path during triage.',
    lanes:[['Hybrid infrastructure','Cloud consoles','AWS · Azure · GCP','Oracle infrastructure','Database & host tools','Medical edge','Gateway checks'],
           ['Business applications','Salesforce','Account workflow','Workday','Workforce workflow','Jira','Issue tracking'],
           ['Incident response','Separate alert queues','Domain ownership','Manual reconciliation','Timestamps and tickets','Service owner','Impact reviewed by hand']]},
  target: {title:'Proposed enterprise target', caption:'Target architecture only. Independent authorization sits between a grounded recommendation and any production executor.',
    lanes:[['Collection','OTel collectors','Vendor adapters','MELT signals','Metrics · events · logs · traces','Secure ingestion','Identity, policy & isolation'],
           ['Data platform','Streaming backbone','Buffer, partition, replay','Telemetry storage','Retention & indexing','Service topology','Ownership & dependencies'],
           ['Intelligence','Correlation & anomalies','Rules and statistical models','Evidence retrieval','Grounded investigation','Proposed LLM agents','Scoped tool orchestration'],
           ['Governance','Independent approval','Execution authorization','Business dashboards','Service and SLO impact','Security & FinOps','Audit, access & budgets']]},
  local:{title:'Implemented local prototype', caption:'Python produces synthetic observations and applies deterministic rules. Browser actions reach the same DRIO investigation, approval and verification interfaces as the CLI.',
    lanes:[['Evidence','Scenario fixtures','Synthetic MELT','Canonical records','Identity, UTC & provenance','DRIO correlation','Bounded strong-key groups'],
           ['Investigation','Configured topology','Owners & possible impact','Seven bounded tools','Cited evidence and gaps','Runbook recommendation','Deterministic selection'],
           ['Recovery','Explicit approval','Run + incident + action','Isolated simulation','New synthetic sample','Independent verification','Phase 1 detector & journal']]}
};
function showArchitecture(key) {
  const data = architecture[key], width = 820, height = 54 + data.lanes.length * 95;
  let svg = '<svg viewBox="0 0 820 ' + height + '" role="img" aria-label="' + data.title + '"><defs><marker id="flowtip" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="m0 0 10 5-10 5" fill="#75d7ba"/></marker></defs>';
  svg += '<text x="4" y="25" fill="#e6f5ef" font-size="20">' + data.title + '</text>';
  data.lanes.forEach((lane,i) => {
    const y = 44 + i*95;
    svg += '<text x="4" y="' + (y+12) + '" fill="#85cfba" font-size="13">' + lane[0].toUpperCase() + '</text>';
    for (let col=0; col<3; col++) {
      const x=4+col*277;
      if(col<2) svg += '<path d="M' + (x+242) + ' ' + (y+50) + 'h32" stroke="#75d7ba" marker-end="url(#flowtip)"/>';
      svg += '<rect x="' + x + '" y="' + (y+22) + '" width="242" height="58" rx="6" fill="#173443" stroke="#477369"/>' +
        '<text x="' + (x+12) + '" y="' + (y+46) + '" fill="#edf9f5" font-size="16">' + escapeHtml(lane[1+col*2]) + '</text>' +
        '<text x="' + (x+12) + '" y="' + (y+67) + '" fill="#abc4c7" font-size="13">' + escapeHtml(lane[2+col*2]) + '</text>';
    }
  });
  $('arch-diagram').innerHTML = svg + '</svg>';
  text('arch-caption', data.caption);
  document.querySelectorAll('[data-arch]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.arch === key)));
}
$('arch-tabs').addEventListener('click', e => { if(e.target.dataset.arch) showArchitecture(e.target.dataset.arch); });

function topologyView(topology, observed = []) {
  const {services,dependencies} = topology;
  // Layout reads configured edges. Incident classification and impact come from Python.
  const edgeCells = Object.entries(services).map(([id,s]) => {
    const deps = dependencies[id];
    return [s.name, s.platform, s.owner ?? 'Unknown', deps ? deps.map(dep => services[dep]?.name ?? dep + ' (unknown)').join(' · ') || 'Modeled leaf' : 'Unknown dependencies', observed.includes(id) ? 'Direct symptom' : '—'];
  });
  const ids=Object.keys(services), rank=new Map(ids.map(id=>[id,0]));
  const links=Object.entries(dependencies).flatMap(([from,deps])=>deps.filter(to=>rank.has(to)).map(to=>[from,to]));
  // A bounded layout pass also handles incomplete inventories.
  for(let pass=0;pass<ids.length;pass++) {
    let changed=false;
    for(const [from,to] of links) {
      if(rank.has(from) && rank.get(to)<=rank.get(from) && rank.get(from)<ids.length-1) {
        rank.set(to,rank.get(from)+1);changed=true;
      }
    }
    if(!changed) break;
  }
  const columns=Array.from({length:Math.max(...rank.values())+1},()=>[]);
  for(const id of ids) columns[rank.get(id)].push(id);
  const points=new Map(), height=35+Math.max(...columns.map(col=>col.length))*48;
  columns.forEach((col,i)=>col.forEach((id,j)=>points.set(id,[8+i*139,12+j*48])));
  let drawing='<svg viewBox="0 0 '+(columns.length*139)+' '+height+'" role="img" aria-label="Configured service graph, consumer to dependency">';
  for(const [from,to] of links) {
    if(!points.has(from)) continue;
    const [x,y]=points.get(from), [a,b]=points.get(to);
    drawing+='<path d="M'+(x+98)+' '+(y+14)+' C'+(x+119)+' '+(y+14)+' '+(a-16)+' '+(b+14)+' '+a+' '+(b+14)+'" fill="none" stroke="#67b6a1"/>';
    drawing+='<path d="m'+(a-5)+' '+(b+10)+' 5 4-5 4" fill="none" stroke="#87e6c9"/>';
  }
  for(const [id,[x,y]] of points) {
    drawing+='<rect x="'+x+'" y="'+y+'" width="98" height="28" rx="5" fill="#173441" stroke="'+(observed.includes(id)?'#f4c986':'#537484')+'"/><text x="'+(x+8)+'" y="'+(y+19)+'" fill="#e0eeef" font-size="13">'+escapeHtml(id)+'</text>';
  }
  return '<div class="diagram">'+drawing+'</svg></div>'+table(['Service','Environment','Owner','Depends on','Observation'], edgeCells);
}

const customer = {downtime:'Annual downtime impact ($)',incidents:'Major incidents / month',baseline:'Baseline MTTR (hours)',target:'Target MTTR (hours)',tools:'Annual tool cost ($)',tool_cut:'Tool cost reduction (%)',engineering:'Engineering reference ($)',capacity:'Capacity release (%)',operating:'Incremental annual cost ($)',investment:'Expanded investment ($)',discount:'Discount rate (%)',years:'Analysis period (years)'};
const growth = {land:'Land ($)',expand:'Expand ($)',cross_sell:'Cross-sell ($)',retain:'Retain annually ($)',margin:'Blended gross margin (%)'};
function fields(id, labels) {
  $(id).innerHTML = Object.entries(labels).map(([key,label]) => '<label>' + label +
    '<input required type="number" min="0" step="' + (key === 'years' ? '1' : 'any') + '" id="f-' + key + '" value="' + session.defaults[key] + '"></label>').join('');
}
function values(result) {
  $('customer-results').innerHTML = numbers([['MTTR reduction',result.mttr_pct.toFixed(1)+'%'],['Annual hours avoided',result.hours_avoided.toLocaleString()],
    ['Modeled downtime reduction',money(result.downtime_benefit)],['Tool savings',money(result.tool_benefit)],['Gross economic benefit',money(result.gross_benefit)],
    ['Net steady-state benefit',money(result.net_benefit)],['Separate capacity release',money(result.capacity_value)],
    ['Steady-state payback',result.payback_months === null ? 'No payback' : result.payback_months.toFixed(1)+' months'],['Modeled NPV',money(result.npv)]]);
  $('growth-results').innerHTML = numbers([['Total opportunity',money(result.opportunity)],['Annual recurring opportunity',money(result.recurring)],['Estimated delivery cost',money(result.delivery_cost)],['Gross profit',money(result.gross_profit)]]);
}
$('models').addEventListener('submit', e => {
  e.preventDefault();
  perform(async () => {
    const input = Object.fromEntries(Object.keys(session.defaults).map(k => [k, $('f-'+k).valueAsNumber]));
    const result = await api('/api/calculate',input);
    values(result); text('calc-status','Updated using the entered assumptions.');
  });
});
$('models').addEventListener('input', () => text('calc-status','Assumptions changed. Recalculate to update the results.'));

function caseLedger(cases) {
  return table(['Incident','Service','Detected symptom','UTC timestamp','Request ID'], cases.flatMap(c =>
    c.ledger.map(e => [c.case_id.slice(0,8),e.service,e.rule,e.timestamp,e.correlation_id])));
}
function evidenceTable(rows) {
  return '<div class="evidence-list">' + table(['Signal','Service','Evidence reference','Observation','Provenance'],rows.map(e =>
    [e.signal_type,e.component,e.evidence_ref,e.event_type + ' · ' + JSON.stringify(Object.fromEntries(e.attributes)),e.provenance])) + '</div>';
}
function drawFilters() {
  const q = $('find-evidence').value.toLowerCase(), signal = $('signal').value;
  const rows = run.evidence.filter(e => (!signal || e.signal_type===signal) && JSON.stringify(e).toLowerCase().includes(q));
  $('evidence-table').innerHTML = evidenceTable(rows);
  const term = $('find-case').value.toLowerCase(), state = $('case-state').value;
  const results = run.incidents.filter(c => (!state || c.state===state) && JSON.stringify(c).toLowerCase().includes(term));
  $('case-table').innerHTML = results.length ? caseLedger(results) : empty('No matching incidents.');
}
function drawCommand() {
  if(!run) { $('command-body').innerHTML = empty('Select a recorded run or execute a scenario.'); return; }
  const k=run.kpis;
  $('command-body').innerHTML = numbers([['Monitored services',k.services],['Environments',k.environments],['Metrics',k.metric],['Events',k.event],['Logs',k.log],['Spans',k.trace],['Detected symptoms',k.detections],['Correlated incidents',k.incidents],['Execution time',k.execution_ms.toFixed(2)+' ms']]) +
    '<div class="panel"><h2>Incident lifecycle</h2><p>' + escapeHtml(Object.entries(k.states).map(([s,n])=>s+' · '+n).join(' / ') || 'No detected incidents') +
    '</p><div class="controls"><label>Search incidents<input id="find-case" type="search"></label><label>Lifecycle state<select id="case-state">' + option('','All states') +
    Object.keys(k.states).map(s => option(s,s)).join('') + '</select></label></div><div id="case-table"></div></div>' +
    '<div class="panel"><h2>Original MELT evidence</h2><div class="controls"><label>Search observations<input type="search" id="find-evidence"></label><label>Signal type<select id="signal">' +
    ['','metric','event','log','trace'].map(s=>option(s,s||'All signals')).join('')+'</select></label></div><div id="evidence-table"></div></div>' +
    '<details class="panel"><summary>Configured business-service dependencies</summary>' + topologyView(run.topology,run.incidents.flatMap(c=>c.impact.evidenced)) + '</details>' +
    run.incidents.map(c=>'<div class="panel"><h3>Impact · '+escapeHtml(c.case_id.slice(0,8))+'</h3><p>Directly observed: '+escapeHtml(c.impact.evidenced.join(', ') || 'None')+
      '. Potential consumers: '+escapeHtml(c.impact.potential_consumers.join(', ') || 'None')+'. Unknown dependency lists: '+escapeHtml(c.impact.unknown_dependency_lists.join(', ') || 'None')+
      '. Synthetic verification: '+escapeHtml(c.verification?.state || 'Pending or outside recovery scope')+'.</p></div>').join('') + download();
  for(const id of ['find-case','find-evidence','signal','case-state']) $(id).addEventListener('input',drawFilters);
  drawFilters();
}
function drawSimulation() {
  if(!run) { $('sim-result').innerHTML=empty('Execute a fixture to see its measurements and request identifiers.');return; }
  $('sim-result').innerHTML='<div class="panel"><h2>'+escapeHtml(run.scenario+' · '+scenarioName(run.scenario))+'</h2><small>Run '+run.run_id+'</small>'+
    numbers([['Original observations',run.evidence.length],['Detected symptoms',run.kpis.detections],['Correlated incidents',run.incidents.length]])+
    (run.incidents.length ? caseLedger(run.incidents) : '<p>The detector returned an empty incident ledger.</p>')+'</div>';
}
function drawOps() {
  const c=currentCase();
  if(!c) { $('ops-body').innerHTML=empty(run ? 'This run contains no incidents.' : 'Execute a scenario or load a recorded run first.'); return; }
  const f=c.finding, book=f?.runbook, action=book?.action_id, state=c.state;
  const rows=run.audit.filter(e=>e.incident===selected);
  const tools=rows.filter(r=>['metrics','events','logs','traces','dependencies','ownership','runbooks'].includes(r.operation));
  $('ops-body').innerHTML='<div class="panel controls"><label>Incident<select id="incident">'+run.incidents.map(i=>option(i.case_id,i.ledger[0].service+' · '+i.case_id.slice(0,8))).join('')+
    '</select></label><span class="state">'+escapeHtml(state)+'</span>'+smallButton('investigate','Investigate',state!=='CORRELATED')+smallButton('replay','Replay journal')+download()+'</div>'+
    '<div class="panel"><h2>Observed symptoms</h2>'+caseLedger([c])+'<details><summary>Review dependency graph and service ownership</summary>'+topologyView(run.topology,c.impact.evidenced)+'</details></div>'+
    (f ? '<div class="panel"><h2>Investigation finding</h2><p><b>'+escapeHtml(f.cause_status)+'</b> · '+escapeHtml(f.hypothesis)+'</p><h3>Supporting references</h3>'+list(f.references.length?f.references:['Insufficient corroboration'])+
      '<h3>Missing evidence</h3>'+list(f.missing)+'<h3>Conflicting evidence</h3>'+list(f.conflicts.length?f.conflicts:['None recorded'])+
      '<h3>Runbook '+escapeHtml(book.id)+' · '+escapeHtml(book.owner)+'</h3><p>'+escapeHtml(book.proposed_action)+'</p><details><summary>Runbook criteria and rollback</summary>'+list([...book.preconditions,...book.steps,book.verification,book.rollback])+'</details>'+
      smallButton('retrieve','Retrieve scoped evidence')+'<div id="scoped"></div></div>' : '')+
    (action ? '<div class="panel"><h2>Governed recovery</h2><p>Action <code>'+escapeHtml(action)+'</code> · isolated synthetic fixture</p><div class="controls"><label>Post-action fixture<select id="outcome">'+option('clear','Healthy sample')+option('persist','Persistent failure')+'</select></label>'+
      smallButton('attempt','Attempt without approval',state!=='APPROVAL_REQUIRED')+smallButton('approve','Grant synthetic approval',state!=='APPROVAL_REQUIRED')+
      smallButton('decline','Reject action',state!=='APPROVAL_REQUIRED')+smallButton('simulate','Execute approved simulation',state!=='APPROVED')+
      smallButton('verify','Verify post-action batch',state!=='SIMULATED_RECOVERY')+'</div></div>' : '')+
    (c.verification ? '<div class="panel"><h2>'+escapeHtml(c.verification.state)+' · synthetic recovery</h2><p>'+c.verification.detections+' post-action detections. Original observations: '+run.evidence.length+'.</p>'+evidenceTable(c.verification.evidence)+'</div>' : '')+
    '<div class="panel"><h2>Tool execution records</h2>'+ (tools.length ? tools.map(r=>'<details><summary>'+escapeHtml(r.operation)+' · '+escapeHtml(r.outcome)+'</summary>'+pretty({scope:r.scope,returned:r.returned,next:r.next})+'</details>').join('') : '<p>Investigate to execute the seven bounded tools.</p>')+
    '<h2>Execution audit</h2>'+table(['UTC','Operation','Lifecycle state','Decision','Elapsed ms'],rows.map(r=>[r.at,r.operation,r.state,r.outcome,(r.elapsed_ns/1e6).toFixed(3)]))+'</div>';
  $('incident').value=selected;
  $('incident').onchange=()=>{selected=$('incident').value;sampleOutcome='clear';drawOps();};
  if($('outcome')) {
    $('outcome').value=sampleOutcome;
    $('outcome').onchange=()=>{sampleOutcome=$('outcome').value;};
  }
  $('replay').onclick=()=>perform(async()=>{await loadRun(run.run_id);text('notice','Replayed the recorded journal.');});
  if($('retrieve')) $('retrieve').onclick=()=>perform(async()=>{
    const rows=await api('/api/runs/'+run.run_id+'/incidents/'+selected+'/evidence');
    $('scoped').innerHTML=evidenceTable(rows);
  });
  for(const op of ['investigate','attempt','approve','decline','simulate','verify']) {
    const btn=$(op);
    if(btn) btn.onclick=()=>perform(async()=>{
      const name=op==='attempt'?'simulate':op;
      const data={run:run.run_id,incident:selected};
      if(name!=='investigate') data.action=action;
      if(name==='simulate') data.outcome=$('outcome').value;
      const result=await api('/api/'+name,data,true);
      await loadRun(result.run_id);
      text('notice',result.decision.reason || (result.decision.decision==='declined' ? 'Operator declined the action.' : 'Recorded '+name+' · '+result.decision.state));
    });
  }
}
async function loadRun(id) {
  if(run?.run_id!==id) sampleOutcome='clear';
  run=await api('/api/runs/'+id);
  if(!currentCase()) selected=run.incidents[0]?.case_id;
  $('history').value=id;
  drawCommand(); drawSimulation(); drawOps();
}
async function historyList() {
  const all=await api('/api/runs');
  $('history').innerHTML=all.length ? all.map(r=>option(r.run_id,r.scenario+' · '+scenarioName(r.scenario)+' · '+r.at.slice(0,19)+' UTC')).join('') : option('','No recorded runs');
  return all;
}
$('load-run').onclick=()=>perform(async()=>{if($('history').value) await loadRun($('history').value);});
$('run').onclick=()=>perform(async()=>{
  const result=await api('/api/run',{scenario:$('scenario').value},true);
  await historyList(); await loadRun(result.run_id);
  text('notice','Recorded scenario '+run.scenario+' · '+run.evidence.length+' synthetic observations.');
});
async function init() {
  route(); showArchitecture('as-is');
  session=await api('/api/session');
  $('scenario').innerHTML=Object.entries(session.scenarios).map(([k,v])=>option(k,k+' · '+v)).join('');
  $('scenario').value='B';
  fields('customer-fields',customer);fields('growth-fields',growth);values(session.models);
  const p=session.proposal;
  $('proposal-metrics').innerHTML=numbers([['Delivery effort',p.hours.toLocaleString()+' hrs'],['Delivery cost',money(p.cost)],['Target gross margin','30%'],['Indicative client price',money(p.price)]]);
  const records=await historyList();
  if(records.length) await loadRun(records[0].run_id);
  else {drawCommand();drawSimulation();drawOps();}
}
init().catch(error=>text('notice',error.message));
