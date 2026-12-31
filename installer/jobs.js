'use strict'
// A portable snapshot has an 80-byte header, UTF-8 manifest and the selected
// input blobs in manifest order. No paths are opened on the local server.
const batchJobs=(()=>{
 const magic='OCRJOB1\n',maxHeader=64*1024**2
 const ensure=value=>{if(!value)throw Error(t('任务文件无效或已损坏，当前批次未被替换。','Invalid or damaged job. The current batch was kept.'))}
 const text=(v,n=12000)=>typeof v==='string'&&v.length<=n*2&&Array.from(v).length<=n&&!v.includes('\0')
 // A small text job can reference ranges in one buffer instead of holding
 // separate browser File and Blob objects for every input and reference.
 const compactLimit=()=>(state?.lowResource?4:16)*1024**2
 function packed(name,bytes){
  return {batchPath:name,size:bytes.byteLength,bytes}
 }
 const body=file=>file.bytes instanceof Uint8Array?file.bytes:file
 const bytes=async file=>body(file)===file?new Uint8Array(await file.arrayBuffer()):file.bytes
 async function compact(files,selected){
  if(files.length<256)return files
  const size=files.reduce((s,f)=>s+f.size,0)
  if(size>compactLimit())return files
  const buffer=new Uint8Array(size),out=[]
  let offset=0
  for(let i=0;i<files.length;i+=32){
   const block=files.slice(i,i+32)
   const values=await Promise.all(block.map((f,j)=>selected.has(i+j)&&f.size<=selected.get(i+j)?bytes(f).catch(()=>null):null))
   for(const [j,f] of block.entries()){
    const view=buffer.subarray(offset,offset+f.size)
    offset+=f.size
    if(!values[j]||values[j].length!==f.size){out.push(f);continue}
    view.set(values[j])
    out.push(packed(f.batchPath||(f.webkitRelativePath?f.webkitRelativePath.split('/').slice(1).join('/'):f.name),view))
   }
  }
  return out
 }
 async function digest(blob){
  const hash=await crypto.subtle.digest('SHA-256',await bytes(blob))
  return Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('')
 }
 function result(data){
  ensure(data&&text(data.name,2048)&&['ok','pending','error'].includes(data.status))
  const row={name:data.name,status:data.status}
  if(data.status==='error'){
   ensure(text(data.error));row.error=data.error
  }
  if(data.status==='ok'){
   for(const key of ['raw','reading','preview','final','project']){
    ensure(text(data[key]));row[key]=data[key]
   }
   for(const key of ['engines','warnings']){
    ensure(Array.isArray(data[key])&&data[key].every(v=>text(v)))
    row[key]=data[key]
   }
   if(data.review_evidence!==undefined){
    const {policy,regions,views}=data.review_evidence
    ensure(policy==='shared'&&Array.isArray(regions)&&regions.length<=128&&
           Array.isArray(views)&&views.length>0&&views.length<=3)
    for(const box of regions)ensure(Array.isArray(box)&&box.length===4&&
      box.every(v=>Number.isInteger(v)&&v>=0&&v<=16000000))
    for(const v of views)ensure(['page','zoom3','zoom4'].includes(v.source)&&text(v.text))
    row.review_evidence={policy,regions,views:views.map(v=>({source:v.source,text:v.text}))}
    const fields=data.review_evidence.fields
    if(fields!==undefined){
     ensure(Array.isArray(fields)&&fields.length<=256)
     row.review_evidence.fields=fields.map(f=>{
      ensure(f&&['identifier','label','unit','number'].includes(f.kind)&&text(f.text,256)&&text(f.label,64))
      ensure(Number.isInteger(f.row)&&f.row>0&&f.row<=36&&Number.isInteger(f.column)&&f.column>=0&&f.column<=64)
      ensure(Array.isArray(f.box)&&f.box.length===4&&f.box.every(n=>Number.isInteger(n)&&n>=0&&n<=16000000))
      ensure(f.box[0]<f.box[2]&&f.box[1]<f.box[3]&&typeof f.review_required==='boolean'&&typeof f.confirmed==='boolean')
      const field={kind:f.kind,text:f.text,label:f.label,row:f.row,column:f.column,box:f.box,review_required:f.review_required,confirmed:f.confirmed}
      for(const [key,n] of [['observations',4],['alternatives',8],['reasons',16]]){
       ensure(Array.isArray(f[key])&&f[key].length<=n&&f[key].every(v=>text(v,256)))
       field[key]=f[key]
      }
      if(f.confirmed){
       ensure(text(f.reviewed_value,256)&&f.reviewed_value.trim()&&!/[\r\n]/.test(f.reviewed_value))
       field.reviewed_value=f.reviewed_value
      }
      return field
     })
    }
   }
   for(const key of ['confirmed','review_required']){
    ensure(typeof data[key]==='boolean');row[key]=data[key]
   }
   row.timings_ms={}
   for(const [key,ms] of Object.entries(data.timings_ms)){
    ensure(['ocr','import','review'].includes(key)&&Number.isFinite(ms)&&ms>=0)
    row.timings_ms[key]=ms
   }
   if(data.processing===null)row.processing=null
   else if(data.processing){
    const {method,reason,examples,wins,saved_errors}=data.processing
    ensure(text(method,40)&&text(reason,100)&&[examples,wins,saved_errors].every(Number.isSafeInteger))
    row.processing={method,reason,examples,wins,saved_errors}
   }
  }
  return row
 }
 async function save(rows,kind,settings,index){
  const parts=[],chunks=[]
  let json=JSON.stringify({kind,settings,index}).slice(0,-1)+',"items":['
  let block=[],blockSize=0
  function flush(){
   if(block.length)parts.push(new Blob(block))
   block=[];blockSize=0
  }
  function append(file){
   if(file.size>65536){flush();parts.push(body(file));return}
   block.push(body(file));blockSize+=file.size
   if(blockSize>=1024**2||block.length>=512)flush()
  }
  for(const [position,row] of rows.entries()){
   if(row.file.size>(kind==='images'?20:2)*1024**2)throw Error(t('有文件超出大小上限，请移出后再保存。','Remove oversized files before saving.'))
   const saved=result(row.data)
   const data={saved,bytes:row.file.size,hash:await digest(row.file),refError:row.data.reference_error??row.pairError??''}
   if(row.data.status==='ok')data.answer=row.answer||''
   else if(row.refFile){
    if(row.refFile.size>65536)throw Error(t('答案文件超过 64 KiB','Reference exceeds 64 KiB'))
    data.answerBytes=row.refFile.size;data.answerHash=await digest(row.refFile)
   }
   json+=(position?',':'')+JSON.stringify(data)
   if(json.length>=256*1024){chunks.push(new Blob([json]));json=''}
   append(row.file)
   if(data.answerBytes!==undefined)append(row.refFile)
  }
  flush()
  const manifest=new Blob([...chunks,json+']}'])
  if(manifest.size>maxHeader)throw Error(t('任务清单过大，请拆分批次。','Manifest too large. Split the batch.'))
  return new Blob([magic,String(manifest.size).padStart(8,'0'),await digest(manifest),manifest,...parts],{type:'application/octet-stream'})
 }
 async function read(file,evaluate,delta=null){
  const header=await file.slice(0,80).text()
  ensure(header.length===80&&header.startsWith(magic)&&/^\d{8}[0-9a-f]{64}$/.test(header.slice(8)))
  const size=Number(header.slice(8,16))
  ensure(size>0&&size<=maxHeader&&file.size>=80+size)
  const manifest=file.slice(80,80+size)
  ensure(await digest(manifest)===header.slice(16))
  let {kind,settings,index,items}=JSON.parse(await manifest.text())
  ensure(['text','images'].includes(kind)&&Array.isArray(items)&&items.length)
  if(delta){
   ensure(delta.info.total===items.length)
   index=delta.info.index;settings=delta.settings
   for(const change of delta.changes){
    const i=change.position
    ensure(Number.isInteger(i)&&i>=0&&i<items.length&&items[i].saved.name===change.saved.name)
    items[i].saved=change.saved
    items[i].answer=change.answer
    items[i].refError=change.refError
   }
   ensure(items.filter(item=>item.saved.status!=='pending').length===delta.info.done)
  }
  ensure(Number.isInteger(index)&&index>=0&&index<items.length)
  if(settings)ensure(settings.kind===kind&&text(settings.project,80)&&text(settings.allowed,256)&&typeof settings.closed_catalog==='boolean'&&
   (kind==='text'?settings.engine===null:settings.engine==='auto'||Object.hasOwn(names,settings.engine)))
  const plan=await api('batch/plan',{kind,names:items.map(x=>x.saved.name)})
  ensure(plan.items.length===items.length)
  let cursor=80+size
  const pool=kind==='text'&&file.size-cursor<=compactLimit()?await bytes(file.slice(cursor)):null
  async function take(length,hash,limit){
   ensure(Number.isSafeInteger(length)&&length>=0&&length<=limit&&cursor+length<=file.size)
   const offset=cursor-80-size
   const blob=pool?packed('',pool.subarray(offset,offset+length)):file.slice(cursor,cursor+length)
   cursor+=length
   ensure(await digest(blob)===hash)
   return blob
  }
  const rows=[]
  const types={jpg:'jpeg',jpeg:'jpeg',png:'png',bmp:'bmp',webp:'webp'}
  for(const item of items){
   const data=result(item.saved)
   ensure(data.status==='pending'||settings)
   const src=await take(item.bytes,item.hash,(kind==='images'?20:2)*1024**2)
   const ext=data.name.split('.').pop().toLowerCase()
   const type=types[ext]?'image/'+types[ext]:'application/octet-stream'
   const input=pool?src:new File([src],data.name,{type})
   input.batchPath=data.name
   ensure(text(item.refError))
   const row={data,file:input,pairError:item.refError,answer:''}
   // Always consume the original reference, even if a newer answer supersedes it.
   if(item.answerBytes!==undefined)row.refFile=await take(item.answerBytes,item.answerHash,65536)
   if(data.status==='ok'){
    ensure(text(item.answer))
    row.answer=item.answer
    data.reference_error=item.refError
    data.evaluation=await evaluate(data,row.answer)
    row.refFile=row.answer?packed('',new TextEncoder().encode(row.answer)):null
   }
   rows.push(row)
  }
  ensure(cursor===file.size)
  // Use the same natural order when references are attached later.
  const ordered=plan.items.map(x=>rows[x.index])
  return {kind,settings,rows:ordered,current:rows[index]}
 }
 async function checkpoint(file,revision=''){
  if(file.size>512*1024**2)throw Error(t('自动保存上限为 512 MiB，请拆分批次或手动保存。','Autosave supports jobs up to 512 MiB. Split the batch or save manually.'))
  const res=await fetch('/recovery/save',{method:'POST',credentials:'omit',body:file,
    headers:{'X-Setup':key,'X-Revision':revision,'Content-Type':'application/octet-stream'}})
  const data=await res.json()
  if(!res.ok)throw Error(data.error)
  return data
 }
 async function recover(revision,evaluate){
  const res=await fetch('/recovery/open',{method:'POST',credentials:'omit',headers:{'X-Setup':key,'X-Revision':revision}})
  if(!res.ok)throw Error((await res.json()).error)
  const blob=await res.blob(),size=Number(await blob.slice(0,8).text())
  ensure(Number.isSafeInteger(size)&&size>0&&8+size<blob.size)
  const lines=(await blob.slice(8,8+size).text()).trimEnd().split('\n')
  const delta=JSON.parse(lines.shift())
  ensure(delta.info.revision===revision)
  delta.changes=lines.map(line=>JSON.parse(line))
  return read(blob.slice(8+size),evaluate,delta)
 }
 function change(row,position){
  return {position,saved:result(row.data),answer:row.answer||'',refError:row.data.reference_error??row.pairError??''}
 }
 return {save,read,body,bytes,compact,checkpoint,recover,change}
})()
