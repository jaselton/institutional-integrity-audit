// The file route never enables the network adapter. Inputs stay in the worker's memory.
importScripts('./pyodide.js')
let allowPublic=false, observations={}
const origins=new Set(['api.crossref.org','api.openalex.org','www.ebi.ac.uk','api.nsf.gov','api.reporter.nih.gov'])
self.publicRequest=(url,method,payload)=>{
  const dest=new URL(url)
  if(!allowPublic || dest.protocol!=='https:' || !origins.has(dest.host)) throw Error('No network access')
  postMessage({progress:'Checking '+dest.hostname+'…'})
  const request=new XMLHttpRequest()
  request.open(method,url,false)
  if(method==='POST')request.setRequestHeader('Content-Type','application/json')
  request.send(method==='POST'?payload:null)
  if(dest.host==='api.crossref.org'&&dest.pathname.startsWith('/works/')&&[200,404,410].includes(request.status)){
    observations[dest.href]={[new Date().toISOString().slice(0,10)]:request.status}
  }
  if(request.status!==200)throw Error('Index unavailable')
  return request.responseText
}
async function boot(){
  const [py,archive]=await Promise.all([loadPyodide({indexURL:new URL('.',location.href).href}),fetch('./engine.zip').then(r=>r.arrayBuffer())])
  py.unpackArchive(archive,'zip')
  py.runPython('from bridge import run')
  const run=py.globals.get('run')
  self.onmessage=({data:{params,bytes}})=>{
    observations={}
    allowPublic=!params.ext && !!params.query
    try{
      const report=JSON.parse(run(JSON.stringify(params),bytes||null))
      if(allowPublic&&report.kind==='DOI'&&report.history?.papers?.length){
        report.history.papers[0].resources=observations
      }
      postMessage({report})
    }catch(error){
      postMessage({error:allowPublic?'Check the DOI or name and retry. Public indexes may be unavailable.':'Could not read this file. Check the file type and size.'})
    }finally{allowPublic=false;observations={}}
  }
  postMessage({ready:true})
}
boot().catch(e=>{console.error(e);postMessage({error:'Could not start the browser engine. Reload and try again.'})})
