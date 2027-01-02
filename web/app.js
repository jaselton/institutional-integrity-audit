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
