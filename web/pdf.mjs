import {getDocument, OPS, ImageKind} from './pdf.min.mjs'
import {WorkerMessageHandler} from './pdf.worker.min.mjs'
// Use the bundled parser inside this dedicated worker, with no URL or network resources.
globalThis.pdfjsWorker={WorkerMessageHandler}

function readRows(items) {
  const lines=[]
  for(const item of items.filter(i=>i.str?.trim()).sort((a,b)=>b.transform[5]-a.transform[5])){
    const [x,y]=item.transform.slice(4)
    if(!lines.length || Math.abs(lines.at(-1).y-y)>2)lines.push({y,cells:[]})
    lines.at(-1).cells.push({x,text:item.str.trim(),end:x+item.width})
  }
  const rows=lines.map(line=>{
    const cells=[]
    for(const cell of line.cells.sort((a,b)=>a.x-b.x)){
      const last=cells.at(-1)
      if(last && cell.x-last.end<6){last.text+=' '+cell.text;last.end=cell.end}
      else cells.push(cell)
    }
    return cells
  })
  const text=rows.map(row=>row.map(c=>c.text).join(' ')).join('\n')
  const tables=[]
  for(let i=0;i<rows.length-1;i++){
    const h=rows[i]
    if(h.length<2 || !h.some(c=>/[a-z]/i.test(c.text)))continue
    const grid=[h.map(c=>c.text)]
    let j=i+1
    while(j<rows.length && rows[j].length===h.length &&
          rows[j].every((c,k)=>Math.min(Math.abs(c.x-h[k].x),Math.abs(c.end-h[k].end))<=16) &&
          rows[j].some(c=>/^[+−-]?[\d.]/.test(c.text))){
      grid.push(rows[j++].map(c=>c.text))
    }
    if(grid.length>1){tables.push(grid);i=j-1}
  }
  return {text,tables}
}

async function compare(im,label,seen,result){
  const {width:w,height:h}=im
  if(Math.min(w,h)<32||w*h>8000000){result.skipped++;return}
  const gray=new Uint8Array(w*h)
  if(im.data && im.data.length===gray.length)gray.set(im.data)
  else{
    let pixels=im.data, stride=im.kind===ImageKind.RGB_24BPP?3:4
    if(im.bitmap){
      const ctx=new OffscreenCanvas(w,h).getContext('2d')
      ctx.drawImage(im.bitmap,0,0)
      pixels=ctx.getImageData(0,0,w,h).data
      stride=4
    }
    if(pixels?.length!==gray.length*stride){result.skipped++;return}
    for(let i=0,j=0;i<gray.length;i++,j+=stride)gray[i]=Math.round(.299*pixels[j]+.587*pixels[j+1]+.114*pixels[j+2])
  }
  if(gray.every(v=>v===gray[0])){result.skipped++;return}
  result.compared++
  for(let turn=0;turn<4;turn++)for(const flip of [false,true]){
    const out=new Uint8Array(gray.length), width=turn%2?h:w
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
      const a=turn===0?x:turn===1?h-1-y:turn===2?w-1-x:y
      const b=turn===0?y:turn===1?x:turn===2?h-1-y:w-1-x
      out[b*width+(flip?width-1-a:a)]=gray[y*w+x]
    }
    const hash=width+'-'+Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',out))).join('.')
    if(turn===0&&!flip&&seen.has(hash)){result.pairs.push([...seen.get(hash),label]);return}
    if(!seen.has(hash))seen.set(hash,[label,turn*90,flip])
  }
}

async function parse(bytes,images){
  const result={pages:[],compared:0,skipped:0,pairs:[]}, seen=new Map()
  const task=getDocument({data:bytes,useWorkerFetch:false,useWasm:false,isEvalSupported:false,
    disableFontFace:true,stopAtErrors:false,maxImageSize:8000000})
  const doc=await task.promise
  try{
    for(let n=1;n<=doc.numPages;n++){
      postMessage({progress:'Reading page '+n+' of '+doc.numPages+'…'})
      const page=await doc.getPage(n)
      const text=await page.getTextContent()
      result.pages.push(readRows(text.items))
      if(images){
        const ops=await page.getOperatorList()
        let count=0
        for(let i=0;i<ops.fnArray.length;i++){
          const fn=ops.fnArray[i]
          if(fn!==OPS.paintImageXObject && fn!==OPS.paintInlineImageXObject)continue
          const key=ops.argsArray[i][0]
          try{
            const im=typeof key==='string'?(key.startsWith('g_')?page.commonObjs:page.objs).get(key):key
            await compare(im,'Page '+n+', image '+(++count),seen,result)
          }catch{result.skipped++}
        }
      }
      page.cleanup()
    }
    return result
  }finally{await task.destroy()}
}
self.onmessage=async({data})=>{
  try{postMessage({pdf:JSON.stringify(await parse(data.bytes,data.images))})}
  catch{postMessage({error:'Could not read this PDF. Check that it is valid and unlocked.'})}
}
postMessage({ready:true})
