const $ = id => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};

// Render a small Markdown subset with DOM text nodes only; HTML stays literal.
function safeMarkdown(value) {
  const root=el('div',undefined,'markdown-answer');
  function inline(node,text) {
    for(const part of text.split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/g)) {
      if(part.startsWith('**')&&part.endsWith('**')&&part.length>4) node.append(el('strong',part.slice(2,-2)));
      else if(part.startsWith('`')&&part.endsWith('`')&&part.length>2) node.append(el('code',part.slice(1,-1)));
      else node.append(document.createTextNode(part));
    }
  }
  let list=null;
  for(const raw of String(value??'').split(/\r?\n/)) {
    const line=raw.trim(); if(!line){list=null;continue;}
    const bullet=line.match(/^(?:[-*]\s+|\d+\.\s+)(.*)$/);
    if(bullet){const kind=/^\d/.test(line)?'ol':'ul';if(!list||list.tagName.toLowerCase()!==kind){list=el(kind);root.append(list);}const li=el('li');inline(li,bullet[1]);list.append(li);continue;}
    list=null;const heading=line.match(/^#{1,6}\s+(.+)$/);const node=el(heading?'h3':'p');inline(node,heading?heading[1]:line);root.append(node);
  }
  return root;
}

async function api(path, opts) {
  const response = await fetch('/api/' + path, {...opts,headers:{...opts?.headers,'X-RivalIQ-Request':'1'}});
  if(response.status===401 && !path.startsWith('auth/')) lockWorkspace();
  const data = await response.json();
  if (!response.ok) {
    throw Error(typeof data.detail === 'string' ? data.detail : 'Request failed. Check your input.');
  }
  return data;
}

function actionButton(text, fn) {
  const button = el('button', text, 'secondary');
  button.onclick = fn;
  return button;
}

function showError(target, error) {
  target.replaceChildren(el('p', error.message, 'error'));
}

let status;

async function refreshStatus() {
  try {
    status = await api('status');
    const liveConfigured = status.ai_configured && status.search_configured;
    const noticeText = liveConfigured
      ? 'API credentials configured. Live research is available, subject to provider access and quota.'
      : 'Setup required: add Gemini and an evidence provider on the backend. No fake or demo research is shown.';

    $('notice').textContent = noticeText;
    $('miniStatus').textContent = liveConfigured ? 'Live research ready' : 'API setup required';

    const statusList = $('statusList');
    statusList.replaceChildren();

    const items = {
      'Backend': 'Connected',
      'Database': status.database,
      'Gemini credentials': status.ai_configured ? 'Configured' : 'Missing',
      'Tavily credentials': status.tavily_configured ? 'Configured' : 'Missing',
      'Brave credentials': status.brave_configured ? 'Configured' : 'Missing',
      'SEC contact': status.sec_configured ? 'Configured' : 'Missing',
      'Version': status.version,
      'Mode': status.mode
    };

    for (const [label, value] of Object.entries(items)) {
      const row = el('div', undefined, 'entry');
      const left = el('div');
      left.append(el('strong', label), el('small', 'Configuration snapshot'));
      row.append(left, el('span', value));
      statusList.append(row);
    }
  } catch (error) {
    showError($('notice'), error);
    showError($('statusList'), error);
    $('miniStatus').textContent = 'Connection issue';
  }
}

function renderResult(target, report) {
  const card = el('article', undefined, 'panel glass result-card');
  card.append(
    el('div', 'Research Report', 'eyebrow')
  );

  const title = el('h2', report.company + ' · ' + report.region);
  const meta = el('div', undefined, 'meta-line');
  meta.append(
    el('span', new Date(report.created).toLocaleString()),
    el('span', '•'),
    el('span', (report.workflow || []).join(' → ') || 'Research workflow')
  );

  const grid = el('div', undefined, 'summary-grid');
  const summaryBox = el('section', undefined, 'summary-box');
  summaryBox.append(el('h3', 'Summary'), el('p', report.summary));

  const competitorBox = el('section', undefined, 'detail-box');
  competitorBox.append(el('h3', 'Competitors identified'));
  if (!report.competitors.length) {
    competitorBox.append(el('p', 'No supported competitors identified from the available sources.', 'muted'));
  } else {
    for (const competitor of report.competitors) {
      const block = el('div', undefined, 'competitor-card');
      block.append(
        el('strong', competitor.name),
        el('p', competitor.reason + ' — sources ' + competitor.source_ids.map(id => '[' + id + ']').join(' '))
      );
      competitorBox.append(block);
    }
  }

  grid.append(summaryBox, competitorBox);

  const sources = el('section', undefined, 'panel glass');
  sources.append(el('h3', 'Sources'));
  for (const source of report.sources) {
    const block = el('div', undefined, 'source');
    const link = el('a', `[${source.id}] ${source.title || source.url}`);
    safeLink(link,source.url);
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    block.append(link, el('p', source.excerpt, 'small muted'));
    sources.append(block);
  }

  const limitations = el('section', undefined, 'panel glass');
  limitations.append(el('h3', 'Limitations'));
  limitations.append(el('p', 'AI synthesis is not independently fact-checked. Always review original sources before making business decisions.'));
  for (const limitation of report.limitations) {
    limitations.append(el('p', '• ' + limitation));
  }

  const exportRow = el('div', undefined, 'actions');
  exportRow.append(
    actionButton('Export JSON', () => {
      const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' }));
      const download = el('a');
      download.href = url;
      download.download = 'rivaliq-' + report.id + '.json';
      download.click();
      URL.revokeObjectURL(url);
    })
  );

  card.append(title, meta, grid, exportRow, exportLinks("research",report.id));
  const verification = el('section', undefined, 'panel verification-panel');
  const output = el('div');
  const run = actionButton('Run independent verification', async () => {
    run.disabled = true; output.replaceChildren(el('p','Checking claims against fresh sources…','muted'));
    try { renderVerification(output, await api('reports/'+report.id+'/verify',{method:'POST'})); }
    catch(e) { showError(output,e); } finally { run.disabled=false; }
  });
  verification.append(el('div','TRUST LAYER / 03.1','kicker'),el('h2','Claim verification'),el('p','Fresh source searches and snippet-level corroboration. Up to six claims per run.','muted'),run,output);
  target.replaceChildren(card);
  if(report.competitive_analysis) target.append(renderAdvanced(report));
  target.append(verification, sources, limitations);
  api('reports/'+report.id+'/verification').then(r=>{if(r && !run.disabled && !output.hasChildNodes())renderVerification(output,r);}).catch(e=>{if(!run.disabled && !output.hasChildNodes())showError(output,e);});
}

async function loadHistory() {
  const target = $('historyList');
  target.replaceChildren(el('p', 'Loading reports…', 'muted'));
  try {
    const rows = await api('reports');
    target.replaceChildren();
    if (!rows.length) {
      target.append(el('p', 'No reports saved yet. Run a research request to create your first report.', 'muted'));
      return;
    }

    for (const rowData of rows) {
      const row = el('div', undefined, 'entry');
      const label = el('div');
      label.append(
        el('strong', rowData.company),
        el('small', rowData.region + ' · ' + new Date(rowData.created).toLocaleString())
      );

      const actions = el('div', undefined, 'actions');
      actions.append(
        actionButton('Open', async () => {
          try {
            renderResult($('savedResult'), await api('reports/' + rowData.id));
          } catch (error) {
            showError($('savedResult'), error);
          }
        }),
        actionButton('Delete', async () => {
          if (!confirm('Delete this saved report?')) return;
          try {
            await api('reports/' + rowData.id, { method: 'DELETE' });
            $('savedResult').replaceChildren();
            await loadHistory();
          } catch (error) {
            showError($('savedResult'), error);
          }
        })
      );

      row.append(label, actions);
      target.append(row);
    }
  } catch (error) {
    showError(target, error);
  }
}

function navigate() {
  const page = ['research', 'history', 'system', 'discovery', 'evidence', 'analytics', 'agents', 'knowledge', 'executive', 'strategy', 'watch'].includes(location.hash.slice(1)) ? location.hash.slice(1) : 'research';
  document.querySelectorAll('.page').forEach(section => section.hidden = section.id !== page);
  document.querySelectorAll('nav button').forEach(button => button.classList.toggle('active', button.dataset.page === page));
  $('crumb').textContent = {
    research: 'Research desk',
    history: 'Research library',
    discovery: 'Company explorer',
    evidence: 'Evidence desk',
    analytics: 'Competitor analytics',
    agents: 'Agent control room', knowledge: 'Knowledge library', executive: 'Executive intelligence', strategy: 'Strategy studio', watch: 'Watchlists & alerts',
    system: 'System status'
  }[page];

  if (page === 'history') loadHistory();
  if (page === 'analytics') loadAnalyticsHistory();
  if (page === 'agents') loadAgentHistory();
  if (page === 'knowledge') loadKnowledge();
  if (page === 'executive') loadExecutive();
  if (page === 'strategy') loadStrategy();
  if (page === 'watch') loadWatch();
  if (page === 'research') loadRecent();
  if (page === 'system') refreshStatus();
  if (page === 'evidence') loadEvidenceHistory();
}

document.querySelectorAll('nav button').forEach(button => {
  button.onclick = () => location.hash = button.dataset.page;
});

window.addEventListener('hashchange', navigate);

$('theme').onclick = () => {
  document.body.classList.toggle('light');
  document.body.classList.toggle('dark');
  localStorage.setItem('rivaliq-theme', document.body.classList.contains('light') ? 'light' : 'dark');
};

const savedTheme = localStorage.getItem('rivaliq-theme');
if (savedTheme === 'light') {
  document.body.classList.remove('dark');
  document.body.classList.add('light');
}

$('researchForm').onsubmit = async event => {
  event.preventDefault();
  $('run').disabled = true;
  $('run').textContent = 'Researching…';
  document.querySelector('.pipeline').classList.add('busy');
  $('workflowState').textContent = 'Research request in progress';
  $('result').replaceChildren(el('p', 'Collecting public evidence and synthesizing results…', 'notice'));

  try {
    const report = await api('research', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ company: $('company').value, region: $('region').value })
    });
    renderResult($('result'), report);
    $('workflowState').textContent = 'Research complete';
    loadRecent();
  } catch (error) {
    showError($('result'), error);
    $('workflowState').textContent = 'Research could not complete';
  } finally {
    $('run').disabled = false;
    $('run').innerHTML = 'Run research <svg><use href="#i-arrow"/></svg>';
    document.querySelector('.pipeline').classList.remove('busy');
  }
};

async function loadRecent(){
 const target=$('recentList');
 try {const reports=await api('reports');target.replaceChildren();
 if(!reports.length){const empty=el('div',undefined,'empty');const text=el('div');text.append(el('b','Your research starts here'),el('p','Run your first company search to build your library.'));empty.innerHTML='<svg><use href="#i-file"/></svg>';empty.append(text);target.append(empty);return;}
 for(const r of reports.slice(0,3)){const row=el('div',undefined,'entry');const label=el('div');label.append(el('strong',r.company),el('small',r.region+' · '+new Date(r.created).toLocaleDateString()));row.append(label,actionButton('Open',async()=>{try{renderResult($('result'),await api('reports/'+r.id));$('result').scrollIntoView({behavior:'smooth'});}catch(e){showError($('result'),e);}}));target.append(row);}
 }catch(e){showError(target,e);}
}
document.querySelectorAll('[data-example]').forEach(b=>b.onclick=()=>{$('company').value=b.dataset.example;$('company').focus();});
$('viewHistory').onclick=()=>location.hash='history';


// Country codes are generated from ISO territory codes, with names localized by the browser.
const codes = 'AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW'.split(' ');
const countryNames = new Intl.DisplayNames(['en'], {type:'region'});
for (const code of codes.sort((a,b)=>countryNames.of(a).localeCompare(countryNames.of(b)))) {const option=el('option',countryNames.of(code));option.value=code;$('discoverCountry').append(option);}
let activeSearch=null, searchPage=1, busyDiscovery=false;
function companyCards(records){
 const target=$('discoverResults');target.replaceChildren();
 if(!records.length){target.append(el('p','No matching LEI records found. Try another legal name or use web research.','panel muted'));return;}
 for(const r of records){const card=el('article',undefined,'panel company-card');const head=el('div',undefined,'company-heading');const mark=el('span',r.name.slice(0,1).toUpperCase(),'square-icon');const name=el('div');name.append(el('h3',r.name),el('p',[r.city,r.country?countryNames.of(r.country):null].filter(Boolean).join(' · ')||'Location unavailable','muted'));head.append(mark,name);card.append(head);
 const details=el('dl',undefined,'company-details');for(const [label,value] of [['Legal entity status',r.entity_status],['LEI registration',r.registration_status],['Jurisdiction',r.jurisdiction],['LEI',r.lei]]){details.append(el('dt',label),el('dd',value||'Unavailable'));}card.append(details);
 const link=el('a','Registry source ↗');safeLink(link,r.source_url);link.target='_blank';link.rel='noopener noreferrer';const actions=el('div',undefined,'actions');actions.append(link,actionButton('Research company',()=>{$('company').value=r.name;$('region').value=r.country?countryNames.of(r.country):'Worldwide';location.hash='research';}));card.append(actions,el('p','GLEIF · Retrieved '+new Date(r.retrieved_at).toLocaleString(),'muted small'));target.append(card);}
}
async function runDiscovery(page){if(busyDiscovery||!activeSearch)return;busyDiscovery=true;$('discoverRun').disabled=true;$('savedCompanies').disabled=true;$('discoverPaging').hidden=true;$('discoverStatus').textContent='Contacting GLEIF registry…';$('discoverResults').replaceChildren();try{const params=new URLSearchParams({...activeSearch,page:String(page)});const data=await api('companies?'+params);searchPage=page;companyCards(data.records);$('discoverStatus').textContent=`${data.records.length} records on this page${data.total!=null?' · '+data.total+' registry matches':''}`;$('discoverPage').textContent='Page '+page;$('prevCompanies').disabled=page===1;$('nextCompanies').disabled=!data.has_next||page>=1000;$('discoverPaging').hidden=false;}catch(e){showError($('discoverResults'),e);$('discoverStatus').textContent='Registry lookup failed';}finally{busyDiscovery=false;$('discoverRun').disabled=false;$('savedCompanies').disabled=false;}}
$('discoverForm').onsubmit=e=>{e.preventDefault();if(busyDiscovery)return;activeSearch={q:$('discoverQuery').value.trim(),country:$('discoverCountry').value};runDiscovery(1);};
$('prevCompanies').onclick=()=>runDiscovery(searchPage-1);$('nextCompanies').onclick=()=>runDiscovery(searchPage+1);
$('savedCompanies').onclick=async()=>{if(busyDiscovery)return;busyDiscovery=true;$('discoverRun').disabled=true;$('savedCompanies').disabled=true;$('discoverPaging').hidden=true;try{const rows=await api('companies/saved');companyCards(rows);$('discoverStatus').textContent=rows.length+' saved registry records · not a live refresh';}catch(e){showError($('discoverResults'),e);$('discoverStatus').textContent='Could not load saved records';}finally{busyDiscovery=false;$('discoverRun').disabled=false;$('savedCompanies').disabled=false;}};

function renderEvidence(r){
 const target=$('evidenceOutput'); const panel=el('article',undefined,'panel');
 panel.append(el('div','EVIDENCE RUN','kicker'),el('h2',r.company+' · '+r.region),el('p',`${r.sources.length} unique sources · ${new Date(r.retrieved_at).toLocaleString()}`,'muted'));
 const filters=el('div',undefined,'actions'); const results=el('div');
 function filter(category){results.replaceChildren();for(const s of r.sources.filter(s=>category==='all'||s.categories.includes(category))){const card=el('div',undefined,'source');const a=el('a',s.title);safeLink(a,s.url);a.target='_blank';a.rel='noopener noreferrer';card.append(a,el('p',s.domain+' · '+s.providers.join(', ')+' · '+s.provenance,'muted'),el('p',s.excerpt),el('small',s.published_at?'Provider date: '+s.published_at:'Publication date unavailable','muted'));results.append(card);}if(!results.children.length)results.append(el('p','No sources returned for this category.','muted'));}
 for(const c of ['all','company','competitors','news','finance'])filters.append(actionButton(c,()=>filter(c)));panel.append(filters,results);filter('all');
 panel.append(el('h3','Collection diagnostics'));for(const [topic,attempts] of Object.entries(r.attempts))panel.append(el('p',topic+': '+(attempts.map(a=>a.provider+' — '+a.status).join(' / ')||'Not configured'),'muted'));
 if(r.missing_categories.length)panel.append(el('p','Missing categories: '+r.missing_categories.join(', '),'notice'));
 for(const l of r.limitations)panel.append(el('p',l,'muted'));
 panel.append(actionButton('Export evidence JSON',()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:'application/json'}));const a=el('a');a.href=url;a.download='evidence-'+r.id+'.json';a.click();URL.revokeObjectURL(url);}));target.replaceChildren(panel);
}
async function loadEvidenceHistory(){const t=$('evidenceHistory');try{const rows=await api('evidence');t.replaceChildren();if(!rows.length)t.append(el('p','No saved evidence runs.','muted'));for(const r of rows){const row=el('div',undefined,'entry');row.append(el('span',r.company+' · '+new Date(r.created).toLocaleString()),actionButton('Open',async()=>{try{renderEvidence(await api('evidence/'+r.id));}catch(e){showError($('evidenceOutput'),e);}}));t.append(row);}}catch(e){showError(t,e);}}
$('refreshEvidence').onclick=loadEvidenceHistory;
$('evidenceForm').onsubmit=async e=>{e.preventDefault();const b=$('evidenceRun');b.disabled=true;b.textContent='Collecting…';$('evidenceOutput').replaceChildren(el('p','Searching configured public sources…','notice'));try{renderEvidence(await api('evidence',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({company:$('evidenceCompany').value,region:$('evidenceRegion').value})}));await loadEvidenceHistory();}catch(err){showError($('evidenceOutput'),err);}finally{b.disabled=false;b.textContent='Collect evidence';}};

function renderVerification(target,r){
  target.replaceChildren(el('p',`${r.claims.length} checked · ${r.unchecked_count} not checked · ${new Date(r.created).toLocaleString()}`,'muted'));
  for(const c of r.claims){
    const block=el('article',undefined,'verification-claim');
    block.append(el('strong',c.text),el('span',c.status,'verdict'),el('p','Original citations: '+c.citation_status+(c.invalid_citation_ids.length?' · Invalid IDs: '+c.invalid_citation_ids.join(', '):''),'muted'));
    if(c.error)block.append(el('p',c.error,'muted'));
    for(const s of c.sources){const a=el('a',s.title);safeLink(a,s.url);a.target='_blank';a.rel='noopener noreferrer';const line=el('div',undefined,'source');const assessment=c.assessments.find(x=>x.id===s.id);line.append(a,el('p',assessment?assessment.stance+' — '+assessment.quote:'Retrieved; no validated assessment.','muted'));block.append(line);}
    if(!c.sources.length)block.append(el('p','No fresh independent-domain evidence returned.','muted'));
    target.append(block);
  }
  for(const l of r.limitations)target.append(el('p',l,'muted'));
}

function renderAdvanced(report){
  const panel=el('section',undefined,'panel analysis-panel');
  panel.append(el('div','COMPETITIVE INTELLIGENCE / 04','kicker'),el('h2','Competitive landscape'),el('p','Evidence coverage scores count supported overlap dimensions out of four. They are not confidence scores or market shares.','muted'));
  const lookup=new Map(report.sources.map(s=>[s.id,s]));
  function evidence(parent,rows){
    if(!rows?.length)return;
    const d=el('details');d.append(el('summary','View cited evidence'));
    for(const item of rows){const src=lookup.get(item.source_id);if(!src)continue;const a=el('a',`[${src.id}] ${src.title}`);safeLink(a,src.url);a.target='_blank';a.rel='noopener noreferrer';d.append(a,el('blockquote',item.quote));}parent.append(d);
  }
  function selectFilter(values,label){const s=el('select');s.setAttribute('aria-label',label);for(const [value,name] of values){const o=el('option',name);o.value=value;s.append(o);}return s;}
  const kind=selectFilter([['all','All competitor types'],['direct','Direct'],['indirect','Indirect'],['unknown','Unknown type']],'Competitor type');
  const scope=selectFilter([['all','All geographic scopes'],['global','Global'],['regional','Regional'],['local','Local'],['unknown','Unknown scope']],'Geographic scope');
  const list=el('div');panel.append(kind,scope,list);
  function render(){list.replaceChildren();for(const c of report.competitors.filter(c=>(kind.value==='all'||c.type===kind.value)&&(scope.value==='all'||c.scope===scope.value))){
    const row=el('article',undefined,'competitor-card');row.append(el('h3',c.name),el('div',`${c.type} · ${c.scope}`,'analysis-meta'),el('p',c.reason),el('strong',`${c.relevance_score}/4 overlap dimensions supported`));
    const bar=el('div',undefined,'analysis-score');bar.setAttribute('aria-hidden','true');for(let i=0;i<4;i++)bar.append(el('span',undefined,i<c.relevance_score?'filled':''));row.append(bar);evidence(row,c.evidence);if(c.classification_basis){row.append(el('p',c.classification_basis.text,'muted'));evidence(row,c.classification_basis.evidence);}
    for(const [k,v] of Object.entries(c.dimensions||{})){const d=el('div',undefined,'analysis-finding');d.append(el('strong',k),el('p',v?v.text:'Insufficient evidence','muted'));if(v)evidence(d,v.evidence);row.append(d);}list.append(row);
  }if(!list.children.length)list.append(el('p','No evidence-linked competitors match these filters.','muted'));}kind.onchange=scope.onchange=render;render();
  const grid=el('div',undefined,'analysis-grid');for(const [key,label] of Object.entries({strengths:'Strengths',weaknesses:'Weaknesses',opportunities:'Opportunities',threats:'Threats',business_model:'Business model',positioning:'Market positioning'})){const tile=el('section',undefined,'analysis-tile');tile.append(el('h3',label));const rows=report.competitive_analysis[key]||[];if(!rows.length)tile.append(el('p','Insufficient evidence','muted'));for(const f of rows){const block=el('div',undefined,'analysis-finding');block.append(el('p',f.text));evidence(block,f.evidence);tile.append(block);}grid.append(tile);}panel.append(el('h2','SWOT & market intelligence'),el('p','AI interpretations based on cited snippets; independently check before use.','muted'),grid);return panel;
}

function analyticsLink(url,label){const a=el('a',label);if(/^https?:\/\//i.test(url||'')){a.href=url;a.target='_blank';a.rel='noopener noreferrer';}return a;}
function renderAnalytics(report){
 const target=$('analyticsResult'), panel=el('section',undefined,'panel analytics-panel');
 panel.append(el('h2','Comparison results'),el('p',report.region+' · '+report.currency+' · '+new Date(report.created).toLocaleString(),'muted'));
 const controls=el('div',undefined,'analytics-controls');const metric=el('select');for(const k of ['revenue','profit']){const o=el('option',k==='revenue'?'Revenue':'Net income / profit');o.value=k;metric.append(o);}const period=el('select'); controls.append(metric,period);panel.append(controls);
 const chart=el('div',undefined,'analytics-chart');panel.append(chart);
 function redrawPeriods(){const keys=new Set();for(const c of report.companies)for(const r of c.finance.metrics[metric.value]||[])keys.add(r.start+' / '+r.end);period.replaceChildren();for(const k of [...keys].sort().reverse()){const o=el('option',k);o.value=k;period.append(o);}draw();}
 function draw(){chart.replaceChildren();const rows=report.companies.map(c=>({name:c.company,row:(c.finance.metrics[metric.value]||[]).find(r=>r.start+' / '+r.end===period.value)}));const max=Math.max(1,...rows.map(x=>Math.abs(x.row?.normalized_value||0)));chart.append(el('p','Same exact reporting period only · '+report.currency+' · period-end FX','muted'));for(const x of rows){const line=el('div',undefined,'analytics-bar-row');const v=x.row?.normalized_value;line.append(el('strong',x.name));const track=el('div',undefined,'analytics-track');if(v!=null){const bar=el('div',undefined,'analytics-bar');bar.style.width=Math.abs(v)/max*50+'%';bar.style.left=v<0?50-Math.abs(v)/max*50+'%':'50%';if(v<0)bar.classList.add('negative');track.append(bar);}line.append(track,el('span',v==null?'Unavailable':Intl.NumberFormat(undefined,{notation:'compact',maximumFractionDigits:2}).format(v)));chart.append(line);}}
 metric.onchange=redrawPeriods;period.onchange=draw;redrawPeriods();
 const grid=el('div',undefined,'analytics-grid');for(const c of report.companies){const box=el('article',undefined,'analysis-tile');box.append(el('h3',c.company),el('p',c.finance.issuer||c.finance.status,'muted'));for(const k of ['revenue','profit']){box.append(el('h4',k==='revenue'?'Annual revenue':'Annual net income / profit'));const rows=c.finance.metrics[k]||[];if(!rows.length)box.append(el('p','Unavailable','muted'));for(const r of rows){const d=el('div',undefined,'analysis-finding');d.append(el('strong',new Intl.NumberFormat().format(r.value)+' '+r.currency),el('p',r.start+' → '+r.end+' · Growth: '+(r.growth_pct==null?'Unavailable':r.growth_pct+'%'),'muted'),analyticsLink(r.source,'SEC filing · '+r.tag));if(r.fx_source)d.append(el('p','Converted: '+new Intl.NumberFormat(undefined,{maximumFractionDigits:2}).format(r.normalized_value)+' '+r.normalized_currency+' · Rate '+r.fx_rate+' on '+r.fx_date),analyticsLink(r.fx_source,'FX source'));else if(r.normalized_value==null)d.append(el('p','Currency conversion unavailable','muted'));box.append(d);}}
 for(const [k,label] of [['pricing','Product & pricing evidence'],['reviews','Customer sentiment signals']]){box.append(el('h4',label));if(!c[k].length)box.append(el('p','No extracted findings available','muted'));for(const f of c[k]){const d=el('div',undefined,'analysis-finding');d.append(el('strong',f.label),el('p',f.price_text||f.sentiment||'Price unavailable'),el('blockquote',f.quote),analyticsLink(f.source,f.source_title));box.append(d);}const raw=c[k==='pricing'?'pricing_sources':'review_sources'];if(raw?.length){const details=el('details');details.append(el('summary','Retrieved snippets ('+raw.length+')'));for(const s of raw)details.append(analyticsLink(s.url,s.title),el('p',s.excerpt,'muted'));box.append(details);}}grid.append(box);}panel.append(grid);for(const l of report.limitations)panel.append(el('p',l,'muted small'));panel.append(actionButton('Export comparison JSON',()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));const a=el('a');a.href=url;a.download='rivaliq-comparison.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}));target.replaceChildren(panel);
}
async function loadAnalyticsHistory(){const t=$('analyticsHistory');try{const rows=await api('analytics');t.replaceChildren();if(!rows.length)t.append(el('p','No saved comparisons.','muted'));for(const r of rows){const d=el('div',undefined,'entry');d.append(el('span',r.companies.map(c=>c.company).join(' vs ')+' · '+new Date(r.created).toLocaleString()),actionButton('Open',()=>renderAnalytics(r)));t.append(d);}}catch(e){showError(t,e);}}
$('analyticsForm').onsubmit=async e=>{e.preventDefault();const b=$('analyticsRun');b.disabled=true;b.textContent='Collecting reported facts and evidence…';try{renderAnalytics(await api('analytics',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({companies:$('analyticsNames').value.split(',').map(x=>x.trim()).filter(Boolean),region:$('analyticsRegion').value,currency:$('analyticsCurrency').value.toUpperCase()})}));loadAnalyticsHistory();}catch(e){showError($('analyticsResult'),e);}finally{b.disabled=false;b.textContent='Compare companies';}};

let agentPoll;
function renderAgentRun(r){
 const panel=el('section',undefined,'panel');panel.append(el('span','EXECUTION / '+r.status.toUpperCase(),'kicker'),el('h2',r.company+' · '+r.region));
 const grid=el('div',undefined,'agent-grid');
 for(const [name,a] of Object.entries(r.agents)){
  const card=el('article',undefined,'analysis-tile agent-tile');card.append(el('h3',name[0].toUpperCase()+name.slice(1)),el('strong',a.status,'agent-state '+a.status),el('p','Inputs: '+(a.dependencies.join(', ')||'Research request'),'muted small'),el('p','Attempts: '+a.attempts+(a.duration_ms==null?'':' · '+a.duration_ms+' ms'),'muted small'));
  if(a.error)card.append(el('p',a.error,'muted'));
  if(r.outputs[name]){const d=el('details');d.append(el('summary','Inspect output'),el('pre',JSON.stringify(r.outputs[name],null,2)));card.append(d);}
  grid.append(card);
 }
 panel.append(grid,el('h3','Observed provider usage'));
 if(['interrupted','failed','partial'].includes(r.status))panel.append(actionButton(Object.entries(r.agents).every(([name,a])=>name==='verification'||a.status==='completed')?'Retry verification (reuse evidence)':'Retry unfinished agents',async()=>{if(!confirm('Reuse completed checkpoints? Additional provider requests may be used.'))return;try{const n=await api('agents/'+r.id+'/retry',{method:'POST'});watchAgent(n.id);}catch(e){showError($('agentResult'),e);}}));
 for(const [model,count] of Object.entries(r.model_attempts||{}))panel.append(el('p',model+' · '+count+' generation attempts','muted small'));
 for(const [name,u] of Object.entries(r.usage))panel.append(el('p',name+' · '+u.requests+' HTTP attempts · '+u.responses+' responses · '+u.http_errors+' HTTP errors'+(u.token_reports?' · '+u.reported_tokens+' reported tokens':' · token count unavailable')));
 if(!Object.keys(r.usage).length)panel.append(el('p','No provider requests recorded yet.','muted'));
 const logs=el('details');logs.append(el('summary','Execution log ('+r.events.length+')'));for(const event of r.events)logs.append(el('p',event.at+' · '+event.agent+' · '+event.event+(event.reason?' · '+event.reason:''),'small'));panel.append(logs);
 panel.append(actionButton('Export run JSON',()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:'application/json'}));const a=el('a');a.href=url;a.download='rivaliq-agents-'+r.id+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}));
 $('agentResult').replaceChildren(panel);
}
async function watchAgent(id){clearTimeout(agentPoll);try{const r=await api('agents/'+id);renderAgentRun(r);if(['queued','running'].includes(r.status))agentPoll=setTimeout(()=>watchAgent(id),2500);else loadAgentHistory();}catch(e){showError($('agentResult'),e);}}
async function loadAgentHistory(){const t=$('agentHistory');try{const rows=await api('agents');t.replaceChildren();if(!rows.length)t.append(el('p','No agent runs yet.','muted'));for(const r of rows){const d=el('div',undefined,'entry');d.append(el('span',r.company+' · '+r.status+' · '+new Date(r.created).toLocaleString()),actionButton('Inspect',()=>watchAgent(r.id)));if(['interrupted','failed','partial'].includes(r.status))d.append(actionButton('Retry unfinished',async()=>{if(!confirm('Reuse completed checkpoints and retry unfinished agents? This uses provider quota.'))return;try{const n=await api('agents/'+r.id+'/retry',{method:'POST'});watchAgent(n.id);}catch(e){showError($('agentResult'),e);}}));t.append(d);}}catch(e){showError(t,e);}}
$('agentForm').onsubmit=async e=>{e.preventDefault();const b=$('agentStart');b.disabled=true;try{const r=await api('agents',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({company:$('agentCompany').value,region:$('agentRegion').value,language:$('agentLanguage').value})});watchAgent(r.id);}catch(e){showError($('agentResult'),e);}finally{b.disabled=false;}};

async function loadKnowledge(){try{const [s,rows]=await Promise.all([api('knowledge/status'),api('reports')]);$('knowledgeStatus').replaceChildren(el('h2','Library status'),el('p',s.documents+' indexed documents · '+s.vector_backend),el('p',s.reserved_requests+' / '+s.limit+' reserved provider requests today (UTC)'),el('p','Redis configured: '+(s.redis_configured?'yes':'no')));const select=$('knowledgeReport');select.replaceChildren();for(const r of rows){const o=el('option',r.company+' · '+r.region);o.value=r.id;select.append(o);}if(!rows.length){const o=el('option','No saved reports');o.value='';select.append(o);}}catch(e){showError($('knowledgeStatus'),e);}}
$('indexForm').onsubmit=async e=>{e.preventDefault();const b=e.target.querySelector('button');b.disabled=true;try{const r=await api('knowledge/index/'+encodeURIComponent($('knowledgeReport').value),{method:'POST'});$('knowledgeResult').replaceChildren(el('p',r.indexed+' new documents indexed','notice'));await loadKnowledge();}catch(err){showError($('knowledgeResult'),err);}finally{b.disabled=false;}};
$('knowledgeForm').onsubmit=async e=>{e.preventDefault();const b=e.target.querySelector('button');b.disabled=true;try{const r=await api('knowledge/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:$('knowledgeQuestion').value,language:$('knowledgeLanguage').value})});const p=el('article',undefined,'panel');p.append(el('h2','Answer'),safeMarkdown(r.answer||'No indexed evidence available.'));for(const s of r.sources){const a=el('a','['+s.id+'] '+(s.title||s.url));safeLink(a,s.url);a.target='_blank';a.rel='noopener noreferrer';const d=el('div',undefined,'source');d.append(a,el('p',s.excerpt,'muted'));p.append(d);}for(const l of r.limitations)p.append(el('p',l,'muted small'));$('knowledgeResult').replaceChildren(p);await loadKnowledge();}catch(err){showError($('knowledgeResult'),err);}finally{b.disabled=false;}};

function exportLinks(kind,id){const row=el('div',undefined,'actions');for(const fmt of ['pdf','xlsx','csv']){const a=el('a','Download '+fmt.toUpperCase(),'secondary');a.href='/api/export/'+kind+'/'+encodeURIComponent(id)+'/'+fmt;row.append(a);}return row;}
function renderAlerts(target,alerts){target.replaceChildren();if(!alerts.length)target.append(el('p','No monitoring signals recorded.','muted'));for(const a of alerts){const p=el('article',undefined,'source');const link=el('a',a.source.title||a.source.url);safeLink(link,a.source.url);link.target='_blank';link.rel='noopener noreferrer';p.append(el('h3',a.company+' · '+a.kind.replaceAll('_',' ')),el('p',a.created,'muted small'),link,el('p',a.source.excerpt));target.append(p);}}
async function loadExecutive(){try{const r=await api('executive');$('execCounts').replaceChildren();for(const [k,v] of Object.entries(r.counts)){const p=el('article',undefined,'panel');p.append(el('p',k.replaceAll('_',' '),'muted'),el('h2',String(v)));$('execCounts').append(p);}$('execAlerts').replaceChildren(el('h2','Recent signals'),el('p','Automatic monitoring: '+(r.monitoring_enabled?'enabled':'disabled')+' · Reserved API requests today: '+r.usage.reserved_requests+' / '+r.usage.limit));const d=el('div');renderAlerts(d,r.alerts);$('execAlerts').append(d);}catch(e){showError($('execAlerts'),e);}}
function renderStrategy(r){const p=el('article',undefined,'panel');p.append(el('h2',r.company+' · '+r.region),exportLinks('strategy',r.id));if(!r.findings.length)p.append(el('p','No supported strategic hypotheses returned.','muted'));for(const f of r.findings){const d=el('div',undefined,'source');d.append(el('h3',f.kind.replaceAll('_',' ')),el('p',f.hypothesis),el('p','Action: '+f.action),el('p','Validate: '+f.validation));for(const e of f.evidence){const s=r.sources.find(x=>x.id===e.source_id);if(!s)continue;const a=el('a','['+s.id+'] '+s.title);safeLink(a,s.url);a.target='_blank';a.rel='noopener noreferrer';d.append(a,el('p',e.quote,'muted small'));}p.append(d);}for(const l of r.limitations)p.append(el('p',l,'muted small'));$('strategyResult').replaceChildren(p);}
async function loadStrategy(){try{const [reports,rows]=await Promise.all([api('reports'),api('strategy')]);$('strategyReport').replaceChildren();for(const r of reports){const o=el('option',r.company+' · '+r.region);o.value=r.id;$('strategyReport').append(o);}if(!reports.length){const o=el('option','Create a research report first');o.value='';$('strategyReport').append(o);}$('strategyHistory').replaceChildren();for(const r of rows){const p=el('div',undefined,'entry');p.append(el('span',r.company+' · '+r.created),actionButton('Open',()=>renderStrategy(r)));$('strategyHistory').append(p);}if(!rows.length)$('strategyHistory').append(el('p','No saved strategies.','muted'));}catch(e){showError($('strategyHistory'),e);}}
$('strategyForm').onsubmit=async e=>{e.preventDefault();const b=e.target.querySelector('button');b.disabled=true;try{renderStrategy(await api('strategy/'+encodeURIComponent($('strategyReport').value),{method:'POST'}));await loadStrategy();}catch(err){showError($('strategyResult'),err);}finally{b.disabled=false;}};
async function loadWatch(){try{const [rows,alerts,status]=await Promise.all([api('watchlist'),api('alerts'),api('executive')]);$('watchStatus').textContent=status.monitoring_enabled?'Automatic checks enabled while server is running.':'Automatic checks disabled. Manual checks available; set ENABLE_MONITORING=1 on server to enable.';$('watchList').replaceChildren();for(const r of rows){const p=el('div',undefined,'entry');const d=el('div');d.append(el('strong',r.company+' · '+r.region),el('p',r.state+' · next: '+r.next_check,'muted small'));if(r.error)d.append(el('p',r.error,'muted'));const check=actionButton('Check now',async()=>{check.disabled=true;try{await api('watchlist/'+r.id+'/check',{method:'POST'});await loadWatch();}catch(e){showError($('watchStatus'),e);}finally{check.disabled=false;}});p.append(d,check,actionButton('Remove',async()=>{try{await api('watchlist/'+r.id,{method:'DELETE'});await loadWatch();}catch(e){showError($('watchStatus'),e);}}));$('watchList').append(p);}if(!rows.length)$('watchList').append(el('p','No watched companies.','muted'));renderAlerts($('watchAlerts'),alerts);}catch(e){showError($('watchStatus'),e);}}
$('watchForm').onsubmit=async e=>{e.preventDefault();try{await api('watchlist',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({company:$('watchCompany').value,region:$('watchRegion').value,interval_hours:Number($('watchInterval').value)})});await loadWatch();}catch(err){showError($('watchStatus'),err);}};

function safeLink(a,url){try{const parsed=new URL(url);if(['https:','http:'].includes(parsed.protocol))a.href=parsed.href;}catch{}}
function lockWorkspace(){document.body.classList.add('auth-locked');$('authGate').hidden=false;$('logoutButton').hidden=true;}
function unlockWorkspace(){document.body.classList.remove('auth-locked');$('authGate').hidden=true;$('logoutButton').hidden=false;navigate();refreshStatus();}
async function authenticate(mode){try{await api('auth/'+mode,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:$('authEmail').value,password:$('authPassword').value})});$('authPassword').value='';location.reload();}catch(e){$('authError').textContent=e.message;}}
$('authForm').onsubmit=e=>{e.preventDefault();authenticate('login');};$('signupButton').onclick=()=>{if($('authForm').reportValidity())authenticate('signup');};$('logoutButton').onclick=async()=>{try{await api('auth/logout',{method:'POST'});location.reload();}catch(e){alert(e.message);}};
lockWorkspace();api('auth/me').then(unlockWorkspace).catch(lockWorkspace);
