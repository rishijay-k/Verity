'use strict';
const $ = id => document.getElementById(id);
let key = '', view = 'ask', epoch = 0, controller = null;
const nav = [...document.querySelectorAll('[data-view]')];
function node(tag, text, cls) { const e=document.createElement(tag); if(text!==undefined)e.textContent=String(text); if(cls)e.className=cls; return e; }
function status(text='', error=false) { $('status').textContent=text; $('status').className=error?'error':''; }
function clear() { epoch++; controller?.abort(); controller=null; $('results').replaceChildren(); $('submit').disabled=false; $('refresh').disabled=false; status(); }
function disconnect() { clear(); key=''; $('key').value=''; $('query').value=''; $('source').value=''; $('content').hidden=true; $('login').hidden=false; $('disconnect').hidden=true; }
async function api(path, body, signal) { const headers={}; if(key)headers.Authorization='Bearer '+key; if(body)headers['Content-Type']='application/json'; const res=await fetch(path,{method:body?'POST':'GET',headers,body:body?JSON.stringify(body):undefined,cache:'no-store',credentials:'omit',signal}); if(res.status===401)throw new Error('Authentication failed. Check your API key.'); if(res.status===403)throw new Error('This operation requires administrator permission.'); if(!res.ok)throw new Error('Request failed (HTTP '+res.status+').'); return res.json(); }
function panel(title) { const p=node('section',undefined,'panel'); p.append(node('h2',title)); $('results').append(p); return p; }
function metrics(parent, items) { const group=node('div',undefined,'metrics'); for(const [label,val] of items){const m=node('div',undefined,'metric');m.append(node('span',label,'muted'),node('strong',val));group.append(m);}parent.append(group); }
function ms(value) { return Number.isFinite(value)?value.toFixed(1)+' ms':'—'; }
function evidence(parent, items) { for(const item of items||[]){const d=node('details');const names=(item.sources||[]).map(s=>`${s.filename} · v${s.version}`).join(', ');d.append(node('summary',`${item.evidence_id||'Rank '+item.rank} · ${names||'Source'}`),node('p',`${item.locator||''} · offsets ${item.start_offset}–${item.end_offset}`,'muted'),node('blockquote',item.content||'')); if(item.retrieval_ranks)d.append(node('p','Retrieval ranks: '+JSON.stringify(item.retrieval_ranks),'muted'));parent.append(d);} }
function showAnswer(data) {
  const r = data.result || {}, v = data.verification || {};
  const supported = v.status === 'model_supported' && r.status === 'answered';
  const p = panel('Answer');
  const reasons = {
    contradicted: 'The cited evidence contradicts a generated claim.',
    insufficient_evidence: 'The cited evidence does not establish every claim.',
    invalid_assessment_coverage: 'The verifier did not assess every claim correctly.',
    invalid_supporting_quote: 'A supporting quotation did not exactly match its source.',
    missing_supporting_quote: 'A required supporting quotation was missing.',
    numeric_evidence_mismatch: 'A number in the answer did not match its supporting quotation.'
  };
  const label = supported ? 'Model-supported · not guaranteed factual' :
    v.status === 'withheld' ? 'Answer withheld' : 'Insufficient evidence';
  p.append(node('p', label, supported ? 'tag' : 'warn'));
  if (supported) {
    p.append(node('p', r.answer, 'answer'));
  } else {
    p.append(node('p', 'No verified answer is available.', 'answer'));
    const explanation = reasons[v.reason] || (v.status === 'not_applicable' ?
      'The answer engine did not find sufficient evidence for an answer.' :
      'The answer did not pass all verification checks.');
    p.append(node('p', explanation));
    p.append(node('p', `Verification: ${v.status || 'unknown'} · Reason: ${v.reason || 'not supplied'}`, 'muted'));
    p.append(node('p', 'Try a more specific question or select a relevant source. Use Search Lab to inspect available evidence.', 'muted'));
  }
  metrics(p, [['Retrieval', ms(r.retrieval_ms)], ['Reranking', ms(r.reranking_ms)],
    ['Generation', ms(r.generation_ms)], ['Verification', ms(v.verification_ms)]]);
  p.append(node('p', `Context passages: ${r.context_passages ?? '—'} · Claims supported: ${v.supported_claims ?? '—'}/${v.claims_checked ?? '—'}`, 'muted'));
  if (supported) {
    const q = panel('Claim assessments');
    for (const a of v.assessments || []) {
      q.append(node('h3', `Claim ${a.claim_index + 1}: ${a.verdict}`));
      for (const quote of a.quotes || []) q.append(node('blockquote', `${quote.evidence_id}: ${quote.text}`));
    }
    evidence(panel('Supporting sources'), r.citations);
  }
}
function showSearch(data) {const p=panel('Ranked evidence');p.append(node('p',`${data.result_count} results · ${data.mode} · RRF rank score`,'muted'));evidence(p,data.results);}
function selectView(next) {clear();view=next;for(const b of nav){if(b.dataset.view===view)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');}const titles={ask:['Knowledge, verified.','Ask a question and inspect the evidence behind each claim.'],search:['Search Lab','Compare semantic, keyword and hybrid search by changing the mode.'],sources:['Sources','Inspect tenant-owned sources. Administrator access required.'],health:['System Health','Check API liveness and database readiness.']};$('heading').textContent=titles[view][0];$('intro').textContent=titles[view][1];$('query-form').hidden=!['ask','search'].includes(view);$('refresh').hidden=!['sources','health'].includes(view);if(key&&['sources','health'].includes(view))run();}
async function run() {clear();const current=epoch;controller=new AbortController();const signal=controller.signal;const activeView=view;$('submit').disabled=true;$('refresh').disabled=true;status('Processing request…');try{if(activeView==='ask'||activeView==='search'){const body={query:$('query').value.trim(),mode:$('mode').value,limit:5};const source=$('source').value.trim();if(source)body.source_key=source;const result=await api(activeView==='ask'?'/v1/ask/verified':'/v1/search',body,signal);if(current!==epoch)return;if(activeView==='ask')showAnswer(result);else showSearch(result);}else if(activeView==='sources'){const result=await api('/v1/governance/sources',null,signal);if(current!==epoch)return;const p=panel('Tenant-owned sources');const list=node('ul');for(const s of result.sources||[])list.append(node('li',s));p.append(list);}else{const result=await api('/health',null,signal);let readiness;try{readiness=await api('/ready',null,signal);}catch{readiness={status:'not ready or unavailable'};}if(current!==epoch)return;metrics(panel('Service status'),[['API',result.status],['Readiness',readiness.status],...Object.entries(readiness.services||{}).map(([n,v])=>[n,v?'Online':'Offline'])]);}status('Request complete.');}catch(e){if(current===epoch)status(e.message,true);}finally{if(current===epoch){$('submit').disabled=false;$('refresh').disabled=false;}} }
$('login-form').addEventListener('submit',async e=>{e.preventDefault();clear();const current=epoch;key=$('key').value.trim();$('key').value='';controller=new AbortController();try{await api('/v1/search',{query:'workspace connection',source_key:'__verity_connection_probe__',limit:1},controller.signal);if(current!==epoch)return;$('login').hidden=true;$('content').hidden=false;$('disconnect').hidden=false;selectView('ask');status('Authenticated workspace connected.');}catch(e){if(current===epoch){key='';status(e.message,true);}}});
$('disconnect').addEventListener('click',disconnect);$('query-form').addEventListener('submit',e=>{e.preventDefault();run();});$('refresh').addEventListener('click',run);for(const b of nav)b.addEventListener('click',()=>{if(key&&!$('content').hidden)selectView(b.dataset.view);});window.addEventListener('pagehide',disconnect);

$('demo-question').addEventListener('click', () => {
  clear();
  $('query').value = 'Within how many calendar days are international suppliers paid after approval under this agreement?';
  $('source').value = 'demo/retrieval/supplier-agreement';
  $('mode').value = 'hybrid';
  status('Example loaded. Select Run query.');
});
