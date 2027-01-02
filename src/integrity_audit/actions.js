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
