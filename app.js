const $=id=>document.getElementById(id), output=$('report'), status=$('status')
const add=(el,tag,text,cls='')=>{const x=document.createElement(tag);x.textContent=text;x.className=cls;el.append(x);return x}
const chart=$('chart')
for(let i=0;i<22;i++)for(let j=0;j<11;j++){
 const dot=document.createElementNS(chart.namespaceURI,'circle')
 const dist=Math.abs(j-5-3*Math.sin(i/4))
 for(const [k,v] of Object.entries({cx:6+i*12,cy:7+j*12,r:dist<1?4:dist<2?3:1.6,fill:dist<1?'#14594c':dist<2?'#c9953d':'#aebeb2'}))dot.setAttribute(k,v)
 chart.append(dot)
}
let fileMode=false,busy=false,ready=false,current,watchdog
const engine=new Worker('./worker.js')
const pdf=new Worker('./pdf.mjs',{type:'module'})
const sample=fetch('./exercise.pdf').then(r=>r.blob())
function controls(){
 for(const control of $('form').elements)control.disabled=busy
 $('tryHistory').disabled=$('submit').disabled=$('example').disabled=!ready||busy
 $('reset').disabled=false
 $('reset').textContent=busy?'Cancel':'Clear'
}
function mode(files){
 fileMode=files
 $('publicBox').hidden=files;$('fileBox').hidden=!files
 $('fileTab').setAttribute('aria-pressed',String(files));$('publicTab').setAttribute('aria-pressed',String(!files))
 $('images').checked=false
 clearResult()
}
function clearResult(){
 clearActions()
 output.replaceChildren();current=null
 if(ready)status.textContent=''
}
$('fileTab').onclick=()=>mode(true);$('publicTab').onclick=()=>mode(false)
$('upload').onchange=()=>{$('images').checked=false;clearResult()}
$('query').oninput=clearResult
$('reset').onclick=()=>{$('form').reset();output.replaceChildren();engine.terminate();pdf.terminate();location.reload()}
function end(message){
 clearTimeout(watchdog);busy=false;current=null;controls();status.textContent=message
}
let loaded=0
function workerMessage({data}){
 if(data.ready){
  if(++loaded===2){ready=true;controls();status.textContent='Ready · No installation needed'}
 }else if(data.error)end(data.error)
 else if(data.progress)status.textContent=data.progress
 else if(data.pdf){
  status.textContent='Checking the extracted text and tables…'
  engine.postMessage({params:{...current.params,pdf:data.pdf},bytes:current.bytes},[current.bytes.buffer])
 }else if(data.report){
  const d=data.report
  const privateInput=Boolean(current.name)
  if(privateInput)d.subject=current.name
  end(d.candidates?.length?'Confirm the correct profile':'Report ready · '+new Date(d.created).toLocaleString())
  show(d,privateInput)
  output.focus({preventScroll:true})
  output.scrollIntoView({block:'start'})
 }
}
for(const worker of [engine,pdf]){
 worker.onmessage=workerMessage
 worker.onerror=()=>{ready=false;end('The engine could not load. Use Clear to reload the app.')}
}
async function run(author,example=false){
 if(busy||!ready)return
 const query=$('query').value.trim()
 const file=example?new File([await sample],'practice-paper.pdf'):fileMode?$('upload').files[0]:null
 if((fileMode||example)&&!file)return end('Select a file first.')
 if(!file&&!query)return end('Enter a DOI or researcher name.')
 if(file&&(!file.size||file.size>25*1024*1024))return end('Choose a nonempty file up to 25 MB.')
 const ext=file?.name.match(/\.(pdf|csv|xlsx|xlsm|tsv|json)$/i)?.[0].toLowerCase()
 if(file&&!example&&$('upload').files.length>1&&ext!=='.json')return end('Choose one document or multiple JSON reports.')
 if(file&&!ext)return end('Choose a PDF, Excel workbook, CSV or TSV.')
 if(!file&&(/\.(pdf|csv|xlsx|xlsm|tsv)$/i.test(query)||query.includes('@')))return end('Use Private file for documents. Search by published name or DOI.')
 clearResult();busy=true;controls()
 status.textContent='Running checks…'
 watchdog=setTimeout(()=>{engine.terminate();pdf.terminate();ready=false;end('Time limit reached. Use Clear to start over.')},600000)
 try{
  if(!file){
   current={}
   engine.postMessage({params:{query,author,grants:$('grants').checked}})
   return
  }
  if(ext==='.json'){
   const files=[...$('upload').files]
   if(files.some(f=>!f.name.toLowerCase().endsWith('.json'))||files.reduce((n,f)=>n+f.size,0)>25*1024*1024)return end('Select JSON reports only, up to 25 MB total.')
   current={name:'Publication history · '+files.length+' file(s)'}
   engine.postMessage({params:{ext,records:await Promise.all(files.map(f=>f.text()))}})
   return
  }
  const bytes=new Uint8Array(await file.arrayBuffer())
  const params={ext,images:example||$('images').checked}
  current={params,bytes,name:file.name}
  if(ext==='.pdf')pdf.postMessage({bytes:bytes.slice(),images:params.images})
  else engine.postMessage({params,bytes},[bytes.buffer])
 }catch{end('Unable to read that input. Try a different file.')}
}
$('form').onsubmit=e=>{e.preventDefault();run(null)}
$('example').onclick=()=>run(null,true)
$('tryHistory').onclick=async()=>{
 if(!ready||busy)return
 mode(true)
 busy=true;controls()
 status.textContent='Loading public example…'
 try{
  const response=await fetch('./history.json')
  if(!response.ok)throw Error()
  current={name:'Publication history · Eight public papers'}
  engine.postMessage({params:{ext:'.json',records:[await response.text()]}})
 }catch{end('Could not load the example. Try again online.')}
}
function evidence(box,e){
 const d=e.details,wrap=add(box,'div','','evidence'),list=add(wrap,'ul','')
 function line(text,doi){
  const li=add(list,'li',text)
  if(!fileMode&&doi&&/^10\.\d{4,9}\//.test(doi)){
   const a=add(li,'a',' '+doi+' ↗');a.href='https://doi.org/'+encodeURI(doi);a.target='_blank';a.rel='noreferrer'
  }
 }
 if(d.interpretation){
  if(d.requires && e.state!=='gap')add(wrap,'small',e.check)

  add(wrap,'p',d.interpretation)
  for(const match of d.matches.slice(0,10)){
   const fields=Object.entries(match).filter(([k])=>k!=='doi').map(([k,v])=>k.replaceAll('_',' ')+' · '+(typeof v==='object'?JSON.stringify(v):v))
   line([match.doi,...fields].filter(Boolean).join('  /  ').slice(0,550))
  }
  if(d.linked_usd!=null)add(wrap,'p','Linked award years (USD) · '+d.linked_usd.toLocaleString())
 }else if(e.check==='Spreadsheet checks'){
  for(const f of d.flags.slice(0,30))line([f.sheet,String(f.check).replaceAll('_',' '),f.location,f.message||f.detail].filter(Boolean).join(' · '))
  if(d.flags.length>30)line('See the full data for remaining flags.')
 }else if(e.check==='Public notices'){
  for(const p of d)line([p.title,p.is_retracted?'Retraction flag':'',...p.updates.map(x=>x.type)].filter(Boolean).join(' · '),p.doi)
 }else if(e.check==='Reference comparison'){
  for(const p of d.filter(x=>x.differences.length).slice(0,30))line('Reference '+p.cited.id+' · '+p.differences.map(k=>k.replaceAll('_',' ')+': '+p.cited[k]+' vs '+p.candidate[k]).join(' · '),p.cited.doi)
 }else if(e.check==='Sample counts'){
  line(d.wording+' · '+d.stated+' stated and '+d.plotted+' plotted')
 }else if(e.check==='Probability range')line('Verify '+d.join(', ')+' against the original text.')
 else if(e.check==='Binary summary')line(d.reason||d.status)
 else if(e.check==='Embedded images')line(d.limits)
 else if(e.check==='Open full text')line(d.scope)
 else if(e.check==='Index coverage'){
  for(const p of d.filter(x=>!x.openalex_found||!x.crossref_found).slice(0,30))line('OpenAlex '+p.openalex_status+' · Crossref '+p.crossref_status,p.doi)
 }
 if(!list.children.length)list.remove()
 const raw=add(wrap,'details','');add(raw,'summary','View full check data')
 const pre=add(raw,'pre','')
 raw.ontoggle=()=>{if(raw.open&&!pre.textContent)pre.textContent=JSON.stringify(d,null,2)}
}
function show(d,privateInput){
 add(output,'h2',d.subject)
 if(d.candidates?.length){
  add(output,'p','Select a matching profile to screen the listed works. If none match, refine your search.')
  for(const c of d.candidates){
   let org=c.last_known_institutions.map(i=>i.display_name).join(', ')
   const b=add(output,'button',[c.display_name,org,c.orcid||c.id,c.works_count+' listed works'].filter(Boolean).join(' · '),'person')
   b.onclick=()=>run(c.id)
  }
  return
 }
 add(output,'p',d.limits)
 const tools=add(output,'div','','tools')
 const entries=[]
 if(d.history){
  const b=add(tools,'button','Publication history')
  b.onclick=()=>{
   for(const t of tools.children)t.setAttribute('aria-pressed',String(t===b))
   entries.forEach(x=>x.hidden=!x.dataset.history)
  }
  add(output,'p','Publication history · Save JSON to compare later. Gaps show which records are still needed.')
 }
 for(const state of ['review','gap','checked','off']){
  if(!d.counts[state])continue
  const b=add(tools,'button',d.counts[state]+' '+state)
  b.onclick=()=>{
    for(const t of tools.children)t.setAttribute('aria-pressed',String(t===b))
    entries.forEach(x=>x.hidden=x.dataset.state!==state)
  }
 }
 add(tools,'button','Show all').onclick=()=>{for(const t of tools.children)t.removeAttribute('aria-pressed');entries.forEach(x=>x.hidden=false)}
 add(tools,'button','Save JSON').onclick=()=>{
  const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([JSON.stringify(d,null,2)],{type:'application/json'}))
  link.download='audit-report.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)
 }
 add(tools,'button','Print').onclick=()=>window.print()
 for(const state of ['review','gap','checked','off'])for(const e of d.checks.filter(c=>c.state===state)){
  const box=add(output,'details','');entries.push(box);box.dataset.state=state;if(e.details?.interpretation)box.dataset.history='yes'
  const row=add(box,'summary','');add(row,'span',state,'tag '+state);add(row,'b',e.check);add(row,'span',e.summary)
  if(e.details!=null)evidence(box,e);else add(box,'div',e.state==='off'?'Optional check disabled.':'No further details available.','evidence')
 }
 reportActions(d,entries,tools,privateInput)
}

// Only fixed destinations and a fixed introductory message leave the workspace.
const routes=[
 ['Check the institution’s research integrity policy for its designated officer and submission method.'],
 ['Use the journal’s official editorial contact or corrections policy for a published record.'],
 ['For PHS-supported research, check the institution’s policy and the Office of Research Integrity guidance.','https://ori.hhs.gov/handling-allegations','ORI guidance'],
 ['For concerns involving an HHS program or grant, check the Inspector General’s reporting criteria.','https://oig.hhs.gov/fraud/report-fraud/','HHS OIG'],
 ['For NSF-related concerns, check the Inspector General’s hotline instructions.','https://oig.nsf.gov/','NSF OIG']
]
function external(parent,url,label){
 const a=add(parent,'a',label+' ↗')
 a.href=url
 a.target='_blank'
 a.rel='noopener noreferrer'
}
function saveNote(name,text){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}))
 a.download=name+'.txt'
 a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
const workspace=$('review')
const blankActions=workspace.cloneNode(true)
function clearActions(){
 workspace.hidden=true
 workspace.replaceChildren(...blankActions.cloneNode(true).childNodes)
}
function reportActions(d,entries,tools,privateInput){
 workspace.hidden=false
 for(const field of workspace.querySelectorAll('input,textarea,select')){
  field.autocomplete='off'
  field.spellcheck=false
 }
 const panels=workspace.querySelectorAll('details')
 const next=add(tools,'button','Next steps ↓','nextAction')
 next.onclick=()=>{
  panels[0].open=true
  workspace.querySelector('summary').focus()
  workspace.scrollIntoView({block:'start'})
 }
 const finding=$('finding')
 const checks=['review','gap','checked','off'].flatMap(state=>d.checks.filter(c=>c.state===state))
 checks.forEach((c,i)=>add(finding,'option',(i+1)+' · '+c.check+' · '+c.state))
 const statIndex=checks.findIndex(c=>c.check==='Statistical reporting')
 if(statIndex>=0){
  const box=entries[statIndex], data=checks[statIndex].details
  const panel=document.createElement('div')
  panel.className='evidence'
  box.querySelector('summary').after(panel)
  const jump=add(tools,'button','Check p-values')
  jump.onclick=()=>{finding.selectedIndex=statIndex;finding.onchange();$('inspect').click()}
  add(panel,'b','What needs a closer look?')
  add(panel,'p','A flag is a question about reporting. It cannot establish p-hacking. Verify the source, rounding, test direction, corrections and planned threshold.')
  add(panel,'p',data.scope)
  if(data.limited)add(panel,'p','Partial scan. The text or evidence limit was reached. Potential mismatches are withheld.')
  if(data.held)add(panel,'p',data.held+' comparisons withheld. Check the methods before interpreting unadjusted calculations.')
  for(const [term,where] of Object.entries(data.methods))add(panel,'p','Method cue · '+term+' · '+where)
  if(!data.recalculated)add(panel,'p','No supported test and p-value pairs could be recalculated from the available text. A full paper or structured spreadsheet may help.')
  const sections=[
   ['Crossing the .05 cutoff','Check the reported result against the original analysis. These pairs fall on opposite sides of .05 even allowing for printed precision.',x=>x.result==='Opposite sides of .05'],
   ['Other discrepancies','The printed numbers differ beyond ordinary rounding under the stated assumptions.',x=>x.result==='Check arithmetic'],
   ['Near .05','Exact values from .040 up to but excluding .050. Counts reflect mentions, including possible repeats. This band is a review aid, not a test for selective reporting.',x=>x.near],
   ['Review the study plan','Check the registration, exclusions and planned subgroups. Even a prespecified analysis or a discussion of another study can trigger these words.',x=>x.calculated===undefined && !['Check test assumptions','Near .05'].includes(x.result)],
   ['Check the methods','Some results need additional context. Where shown, the calculation assumes an unadjusted test.',x=>['Check methods before comparing','Check test assumptions'].includes(x.result)],
   ['Compatible with rounding','The reported and recomputed ranges overlap under the default assumptions.',x=>x.result==='Compatible with rounding']
  ]
  for(const [title,help,filter] of sections){
   const rows=data.items.filter(filter)
   if(!rows.length)continue
   const group=add(panel,'details','')
   add(group,'summary',title+' · '+rows.length)
   group.open=title==='Crossing the .05 cutoff'
   const content=add(group,'div','','evidence')
   add(content,'p',help)
   const list=add(content,'ol','')
   for(const row of rows){
    const li=add(list,'li','')
    add(li,'b',row.result+' · '+row.location)
    add(li,'div',row.evidence)
    if(row.interval)add(li,'div','Calculated p ≈ '+row.calculated.toPrecision(4)+' · Rounding range '+row.interval.map(x=>x.toPrecision(4)).join(' to '))
   }
  }
  add(panel,'p','Two-sided t, Pearson r and z. Upper-tail F and chi-square. Exact counts exclude inequalities. Check extraction against the original document.')
 }
 const index=checks.findIndex(c=>c.check==='Country flags')
 if(index>=0 && checks[index].details?.groups){
  const box=entries[index], data=checks[index].details
  const section=document.createElement('div')
  section.className='evidence'
  box.querySelector('summary').after(section)
  add(section,'p','OpenAlex institutions on each paper. Each work counts once per country and may appear in several. Check retractions against publisher notices. Country labels describe institutions only.')
  const names=new Intl.DisplayNames(['en'],{type:'region'})
  const groups=Object.entries(data.groups).sort(([a,x],[b,y])=>y.retractions-x.retractions||a.localeCompare(b))
  for(const [code,g] of groups){
   const row=add(section,'details','')
   const summary=add(row,'summary','')
   const flag=String.fromCodePoint(...Array.from(code,c=>127397+c.charCodeAt(0)))
   add(summary,'b',flag+' '+names.of(code)+' ('+code+')')
   add(summary,'span','Works '+g.papers.length+' · Retraction flags '+g.retractions,'tag '+(g.retractions?'review':'checked'))
   const list=add(row,'ul','')
   for(const paper of g.papers){
    const li=add(list,'li',(paper.retracted?'Verify retraction · ':'')+(paper.doi||paper.id)+' · '+paper.institutions.join(', ')+' ')
    const id=paper.id.split('/').pop()
    if(/^W[0-9]+$/.test(id))external(li,'https://openalex.org/'+id,'Source')
   }
  }
  if(data.incomplete.length)add(section,'p','Missing or potentially truncated affiliation records · '+data.incomplete.length+' works. See full check data for IDs.')
  const jump=add(tools,'button','Country flags')
  jump.onclick=()=>{finding.selectedIndex=index;finding.onchange();$('inspect').click()}
 }
 const selected=()=>checks[finding.selectedIndex]
 const update=()=>{$('findingText').textContent=selected()?.summary||'No completed checks available.'}
 update()
 const notes=new Map()
 let previous=finding.selectedIndex
 finding.onchange=()=>{
  const fields=['observation','alternative','reference'].map($)
  notes.set(previous,fields.map(field=>field.value))
  previous=finding.selectedIndex
  fields.forEach((field,i)=>field.value=notes.get(previous)?.[i]||'')
  update()
 }
 $('inspect').disabled=!entries.length
 $('inspect').onclick=()=>{
  const box=entries[finding.selectedIndex]
  for(const row of entries)row.hidden=false
  for(const button of tools.children)button.removeAttribute('aria-pressed')
  box.open=true
  box.querySelector('summary').focus()
  box.scrollIntoView({block:'center'})
 }
 const hint=()=>{
  const [message,url,label]=routes[$('route').selectedIndex]
  $('guidance').textContent=message+' '
  if(url)external($('guidance'),url,label)
 }
 $('route').onchange=hint
 hint()
 const value=(id,fallback)=>$(id).value.trim()||fallback
 const note=()=>[
  'Source — '+value('reference',privateInput?'[Add a shareable source and location]':d.subject),
  'Screening check — '+(selected()?.check||'Unavailable'),
  'Observation — '+value('observation','[Verify against the original and describe the specific observation]'),
  'Uncertainties — '+value('alternative','[List other explanations and gaps]')
 ].join('\n')
 const drafts={
  question:()=>`Dear ${$('recipient').value},\n\nCould you help me understand the following point?\n\n${note()}\n\nIs there a correction, method or source record that would clarify this? I would welcome a short conversation or a referral to the right person.\n\nThank you,\n[Name]`,
  concern:()=>`Request for review — ${$('route').value}\n\n${note()}\n\nSupporting records — [List public records and dates checked]\n\nI am requesting verification of this observation. I have drawn no conclusion about intent. Please advise whether this falls within your scope and how to provide any supporting material safely.`
 }
 for(const button of workspace.querySelectorAll('[data-generate]')){
  const key=button.dataset.generate
  const container=button.parentElement
  const label=add(container,'label','Editable draft · Regenerating replaces your edits')
  const area=add(label,'textarea','','letter')
  area.autocomplete='off'
  area.spellcheck=false
  const save=add(container,'button','Save draft')
  save.hidden=label.hidden=true
  button.onclick=()=>{
   area.value=drafts[key]()
   label.hidden=save.hidden=false
   area.focus()
  }
  save.onclick=()=>saveNote(key,area.value)
 }
 const leads=$('leads')
 for(const c of checks){
  if(c.check==='Publication'&&Array.isArray(c.details?.funder)){
   for(const f of c.details.funder){
    if(f?.name)add(leads,'li',[f.name,...(Array.isArray(f.award)?f.award:[])].join(' · '))
   }
  }
  if(['NIH','NSF'].includes(c.check)){
   if(c.state==='gap')add(leads,'li',c.check+' lookup incomplete')
   for(const a of c.details?.awards||[])add(leads,'li',[c.check,a.award_id,a.organization,a.title,a.start_date,a.end_date,a.weak_link?'Weak match':''].filter(Boolean).join(' · '))
  }
 }
 if(!leads.children.length)add(leads,'li','No structured award leads here. Check funding statements and acknowledgments separately.')
 for(const [url,name] of [['https://reporter.nih.gov/','NIH RePORTER'],['https://www.nsf.gov/awardsearch/','NSF Award Search'],['https://www.usaspending.gov/search','USAspending']])external($('sources'),url,name)
 workspace.querySelector('[data-save=evidence]').onclick=()=>saveNote('evidence',note()+'\nAutomated summary — '+$('findingText').textContent)
 workspace.querySelector('[data-save=funding]').onclick=()=>saveNote('funding','Unverified leads\n'+Array.from(leads.children,l=>l.textContent).join('\n')+'\n\nReview notes\n'+$('funding').value)
 $('introEmail').href='mailto:info@marqueanalytics.com?subject=Integrity%20Audit%20-%20funding%20review&body='+encodeURIComponent($('draft').textContent)
}
