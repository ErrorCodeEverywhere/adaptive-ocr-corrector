'use strict'
// A portable snapshot has an 80-byte header, UTF-8 manifest and the selected
// input blobs in manifest order. No paths are opened on the local server.
const batchJobs=(()=>{
 const magic='OCRJOB1\n',maxHeader=64*1024**2
 const ensure=value=>{if(!value)throw Error(t('任务文件无效或已损坏，当前批次未被替换。','Invalid or damaged job. The current batch was kept.'))}
 const text=(v,n=12000)=>typeof v==='string'&&v.length<=n*2&&Array.from(v).length<=n&&!v.includes('\0')
 async function digest(blob){
  const hash=await crypto.subtle.digest('SHA-256',await blob.arrayBuffer())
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
  const items=[],parts=[]
  for(const row of rows){
   if(row.file.size>(kind==='images'?20:2)*1024**2)throw Error(t('有文件超出大小上限，请移出后再保存。','Remove oversized files before saving.'))
   const saved=result(row.data)
   const data={saved,bytes:row.file.size,hash:await digest(row.file),refError:row.data.reference_error||row.pairError||''}
   if(row.data.status==='ok')data.answer=row.answer||''
   else if(row.refFile){
    if(row.refFile.size>65536)throw Error(t('答案文件超过 64 KiB','Reference exceeds 64 KiB'))
    data.answerBytes=row.refFile.size;data.answerHash=await digest(row.refFile)
   }
   items.push(data);parts.push(row.file)
   if(data.answerBytes!==undefined)parts.push(row.refFile)
  }
  const manifest=new Blob([JSON.stringify({kind,settings,index,items})])
  if(manifest.size>maxHeader)throw Error(t('任务清单过大，请拆分批次。','Manifest too large. Split the batch.'))
  return new Blob([magic,String(manifest.size).padStart(8,'0'),await digest(manifest),manifest,...parts],{type:'application/octet-stream'})
 }
 async function read(file,evaluate){
  const header=await file.slice(0,80).text()
  ensure(header.length===80&&header.startsWith(magic)&&/^\d{8}[0-9a-f]{64}$/.test(header.slice(8)))
  const size=Number(header.slice(8,16))
  ensure(size>0&&size<=maxHeader&&file.size>=80+size)
  const manifest=file.slice(80,80+size)
  ensure(await digest(manifest)===header.slice(16))
  const {kind,settings,index,items}=JSON.parse(await manifest.text())
  ensure(['text','images'].includes(kind)&&Array.isArray(items)&&items.length)
  ensure(Number.isInteger(index)&&index>=0&&index<items.length)
  if(settings)ensure(settings.kind===kind&&text(settings.project,80)&&text(settings.allowed,256)&&typeof settings.closed_catalog==='boolean'&&
   (kind==='text'?settings.engine===null:settings.engine==='auto'||Object.hasOwn(names,settings.engine)))
  const plan=await api('batch/plan',{kind,names:items.map(x=>x.saved.name)})
  ensure(plan.items.length===items.length)
  let cursor=80+size
  async function take(length,hash,limit){
   ensure(Number.isSafeInteger(length)&&length>=0&&length<=limit&&cursor+length<=file.size)
   const blob=file.slice(cursor,cursor+length)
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
   const input=new File([src],data.name,{type})
   input.batchPath=data.name
   ensure(text(item.refError))
   const row={data,file:input,pairError:item.refError,answer:''}
   if(data.status==='ok'){
    ensure(text(item.answer))
    row.answer=item.answer
    data.reference_error=item.refError
    data.evaluation=await evaluate(data,row.answer)
    if(row.answer)row.refFile=new Blob([row.answer])
   }else if(item.answerBytes!==undefined)row.refFile=await take(item.answerBytes,item.answerHash,65536)
   rows.push(row)
  }
  ensure(cursor===file.size)
  // Use the same natural order when references are attached later.
  const ordered=plan.items.map(x=>rows[x.index])
  return {kind,settings,rows:ordered,current:rows[index]}
 }
 return {save,read}
})()
