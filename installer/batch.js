'use strict'
Object.assign(messages,{
 recoveryTitle:['意外关闭恢复','Crash recovery'],autosave:['开启自动保存','Enable autosave'],
 recoveryLink:['发现上次保存的批次，查看恢复选项','Saved batch found. View recovery options'],
 recover:['恢复上次批次','Recover batch'],forget:['删除恢复副本','Delete recovery copy'],
 saveJob:['保存任务副本','Save progress'],openJob:['打开保存的任务','Resume from file'],
 jobPrivacy:['任务副本含原文件、结果和已配对的答案，未加密。只打开可信的 .ocrjob 文件。','Unencrypted job files include inputs, results and matched answers. Only open trusted .ocrjob files.'],
 batch:['批处理','Batch'],batchIntro:['批量识别或校对，逐页核对结果，再导出到本机。','Read images or review existing text, check individual pages and export locally.'],
 batchImages:['图片识别与校对','Read and correct images'],batchText:['已有 OCR 文字校对','Review OCR exports'],
 batchDrop:['拖入多个文件，或选择整个文件夹','Drop files or select a folder'],batchFiles:['选择文件','Choose files'],batchFolder:['导入文件夹','Import folder'],
 batchRefs:['添加答案文件夹','Add reference folder'],pairing:['可选。与原文件同目录放 name.ref.txt，或用答案文件夹中的同路径 name.txt。','Optional. Use name.ref.txt beside each input or name.txt at the matching path in a reference folder.'],
 clearBatch:['清空批次','Clear batch'],batchGo:['开始批处理','Start batch'],batchPause:['处理完当前文件后暂停','Pause after active files'],batchRetry:['重试失败项','Retry failed'],
 batchExport:['导出结果','Export'],batchZip:['ZIP · 完整结果','ZIP · All results'],batchCSV:['CSV · 评估表','CSV · Metrics'],batchJSON:['JSON · 明细','JSON · Details'],batchTXT:['TXT · 合并文本','TXT · Combined'],
 batchQueue:['文件列表','Files'],batchAll:['全部','All'],batchCheck:['待复核','To check'],batchError:['失败','Failed'],batchUnscored:['未评分','Unscored'],
 batchPriority:['PP-OCRv5 优先复核','PP-OCRv5 priority checks'],
 batchEvidence:['原文与自动校对结果','Original and automatic review'],batchReading:['页面读数','Reading'],batchPreview:['自动校对','Auto preview'],batchFinal:['导出文本','Output text'],
 batchRestore:['恢复自动校对','Restore auto preview'],batchAccept:['确认并下一项','Confirm and advance'],
 batchPrivacy:['导出采用当前保存的文本。批次内修改不会写入学习记录。','Exports use the last saved text. Batch edits never update learning history.'],
 batchReplace:['批量查找与替换','Find and replace across files'],replaceHint:['在所有已处理但未确认的页面中区分大小写查找，包含编号和单词内部。替换后请复核。','Case-sensitive, including parts of words and IDs. Only processed, unconfirmed pages are affected. Check the results.'],
 findLiteral:['查找','Find'],newLiteral:['替换为','Replace with'],batchApply:['应用替换','Apply changes'],batchUndo:['撤销上次替换','Undo last replacement'],
 batchMetrics:['逐页评估','Page evaluation'],batchReference:['查看或修改标准答案','View or edit reference'],batchRescore:['更新评分','Update scores']
})
;(()=>{
 const $b=id=>document.getElementById('batch'+id)
 const el=(tag,text,cls)=>{const n=document.createElement(tag);n.textContent=text??'';if(cls)n.className=cls;return n}
 const path=f=>f.batchPath||(f.webkitRelativePath?f.webkitRelativePath.split('/').slice(1).join('/'):f.name)
 const ext=name=>name.slice(name.lastIndexOf('.')).toLowerCase()
 const kind=()=>$b('Kind').value
 const perPage=30
 let undo=[]
 let checkpoint=null,attached=false,checking=false,recoveryError=''
 let inputs=[],rows=[],current=null,settings=null,token=null,previewURL=null
 let busy=false,running=false,stop=false,dirty=false,page=0,ignored=0,unused=0
 const draft=r=>r.draft!==undefined||r.answerDraft!==undefined
 const completed=r=>r.data.status==='ok'
 const failed=r=>r.data.status==='error'
 const score=r=>r.data.evaluation?.stages.at(-1)
 const check=r=>completed(r)&&!r.data.confirmed&&(r.data.final!==r.data.preview||r.data.review_required||r.data.reference_error||score(r)?.errors>0)
 const priorities=new WeakMap()
 function priority(r){
  if(!check(r))return ''
  const d=r.data
  if(!priorities.has(d))priorities.set(d,paddlePriority(d.engines,d.raw,d.preview,d.warnings))
  return priorities.get(d)
 }
 function recoveryControls(){
  if(closed)return
  const saved=!!checkpoint?.revision
  $b('Recovery').hidden=!saved&&!rows.length&&!recoveryError
  $b('Autosave').hidden=saved||!rows.length
  $b('Recover').hidden=!saved||attached
  $b('Forget').hidden=!saved
  $b('RecoveryLink').hidden=!saved||attached||tab==='batch'
  for(const id of ['Autosave','Recover','Forget','RecoveryLink']){
   $b(id).disabled=busy||checking||active||submitting||rows.some(draft)
  }
  const message=$b('RecoveryNote')
  message.className=recoveryError?'fail':''
  const progress=saved?checkpoint.done+' / '+checkpoint.total+' · '+new Date(checkpoint.modified*1000).toLocaleString():''
  message.textContent=recoveryError||(saved?(attached?t('自动保存中 · ','Autosave on · '):t('本机有恢复副本 · ','Saved locally · '))+progress:
   t('默认关闭。开启后，原文件、答案和每页结果将以明文保存在本机，直至手动删除。','Off by default. Inputs, answers and saved results stay unencrypted on this computer until deleted.'))
 }
 async function inspect(){
  if(checking||attached)return
  checking=true
  try{checkpoint=await api('recovery/status');recoveryError=''}
  catch(e){recoveryError=e.message}
  finally{checking=false;recoveryControls()}
 }
 function bindCheckpoint(info){
  checkpoint=info;attached=true;recoveryError=''
  rows.forEach((r,i)=>{r.position=i})
 }
 function interrupted(e){
  attached=false
  recoveryError=t('自动保存已停止。请手动保存任务副本。','Autosave stopped. Save progress manually. ')+e.message
  recoveryControls()
  throw Error(recoveryError)
 }
 async function capture(){
  try{
   if(rows.reduce((n,r)=>n+r.file.size,0)>512*1024**2)throw Error(t('原文件超过 512 MiB，请拆分批次。','Inputs exceed 512 MiB. Split the batch.'))
   const file=await batchJobs.save(rows,kind(),settings,Math.max(0,rows.indexOf(current)))
   bindCheckpoint(await batchJobs.checkpoint(file,attached?checkpoint.revision:''))
  }catch(e){interrupted(e)}
 }
 async function record(changed,advance=false){
  try{
   checkpoint=await api('recovery/update',{revision:checkpoint.revision,settings,index:current?.position??0,
    done:checkpoint.done+Number(advance),items:changed.map(r=>batchJobs.change(r,r.position))})
  }catch(e){interrupted(e)}
 }
 $b('Autosave').onclick=async()=>{
  if(busy||checking||checkpoint?.revision||!rows.length||rows.some(draft))return
  if(!confirm(t('将原文件、参考答案和每页处理结果以明文保存在 local-data。清空批次或导出不会删除副本，需点击“删除恢复副本”。继续吗？','Store inputs, references and page results unencrypted in local-data? Clearing or exporting the batch keeps this copy until you delete it.')))return
  freeze(true);note()
  try{await capture()}catch(e){note(e.message,true)}finally{freeze(false)}
 }
 $b('Recover').onclick=()=>restore(null)
 $b('RecoveryLink').onclick=()=>$('batch').click()
 $b('Forget').onclick=async()=>{
  if(busy||!checkpoint?.revision||!confirm(t('删除本机恢复副本并停止自动保存？当前窗口的批次会保留。','Delete the recovery copy and stop autosaving? This window will keep its current batch.')))return
  freeze(true);note()
  try{
   await api('recovery/discard',{revision:checkpoint.revision})
   attached=false;checkpoint=null;recoveryError=''
  }catch(e){note(e.message,true)}
  finally{freeze(false)}
 }
 function note(msg='',fail=false){
  const out=$b('Feedback');out.textContent=msg;out.hidden=!msg;out.className=fail?'fail':'ok'
 }
 function freeze(value){
  busy=value
  for(const n of document.querySelectorAll('nav button,#project,#closedCatalog,#newProject,#createProject,#language'))n.disabled=value
  controls()
 }
 function controls(){
  recoveryControls()
  const ready=kind()==='text'||state?.ready?.length
  const remaining=rows.some(r=>r.data.status==='pending')
  const started=rows.some(r=>r.data.status!=='pending')
  $b('Kind').disabled=busy||!!rows.length
  for(const id of ['chooseFiles','chooseFolder','clearBatch','chooseRefs'])$(id).disabled=busy
  $('chooseRefs').disabled=busy||!rows.length||rows.some(draft)
  $('clearBatch').hidden=!rows.length
  $b('OpenJob').disabled=busy||active||submitting
  $b('SaveJob').hidden=!rows.length
  $b('SaveJob').disabled=busy||active||submitting||rows.some(draft)
  $b('Start').disabled=busy||active||submitting||!ready||!remaining||rows.some(draft)
  $b('Start').textContent=running?t('处理中…','Processing…'):started?(remaining?t('继续处理','Resume'):t('处理结束','Finished')):t('batchGo')
  $b('Pause').hidden=!running;$b('Pause').disabled=stop
  $b('Retry').hidden=!rows.some(failed);$b('Retry').disabled=busy||active||!ready||rows.some(draft)
  $b('Export').disabled=busy||!started||rows.some(draft)
  for(const id of ['Final','Accept','Restore','Answer','Rescore'])$b(id).disabled=busy
  $b('Filter').disabled=busy
  $b('Replace').hidden=busy||!rows.some(completed)
  $b('Undo').hidden=!undo.some(x=>x.r.data===x.after)
  if($b('Replace').open&&!busy)showMatches()
  const selected=settings?.engine||profile()
  const engine=selected==='auto'?t('智能自动','Automatic'):names[selected]
  const project=settings?.project||window.learnUI?.project()
  $b('Reader').textContent=[kind()==='text'?t('无需图像引擎','No image reader needed'):engine||t('请先在设置中选择 OCR','Select an OCR reader in Settings'),project==='default'?t('默认项目','Default project'):project].filter(Boolean).join(' · ')
  $b('Types').textContent=kind()==='images'?t('PNG、JPEG、BMP、WebP、TIFF · 单帧，每张不超过 20 MiB','PNG, JPEG, BMP, WebP, TIFF · One frame, up to 20 MiB each'):t('UTF-8 TXT、JSON、TSV · 每份不超过 2 MiB','UTF-8 TXT, JSON, TSV · Up to 2 MiB each')
  $b('Files').accept=kind()==='images'?'.png,.jpg,.jpeg,.bmp,.webp,.tif,.tiff,.txt':'.txt,.json,.tsv'
 }
 function status(r){
  if(draft(r))return t('未保存修改','Unsaved edits')
  if(failed(r))return t('batchError')
  if(!completed(r))return t('等待处理','Pending')
  if(r.data.confirmed)return t('已确认','Confirmed')
  if(priority(r))return t('batchPriority')
  if(check(r))return t('batchCheck')
  return t('已处理','Processed')
 }
 function visible(){
  switch($b('Filter').value){
   case 'review':return rows.filter(check)
   case 'priority':return rows.filter(priority)
   case 'error':return rows.filter(failed)
   case 'unscored':return rows.filter(r=>completed(r)&&score(r)?.errors==null)
   default:return rows
  }
 }
 function list(){
  const shown=visible(),root=$b('List')
  const total=Math.ceil(shown.length/perPage)
  page=Math.max(0,Math.min(page,total-1))
  root.replaceChildren()
  if(!total)root.append(el('p',t('没有匹配项','No matching files')))
  for(const r of shown.slice(page*perPage,(page+1)*perPage)){
   const btn=el('button')
   btn.setAttribute('aria-current',String(current===r))
   const pct=score(r)?.accuracy_pct
   const label=completed(r)&&!draft(r)?(pct==null?t('batchUnscored'):pct.toFixed(2)+'%'):null
   btn.append(el('span',r.data.name),el('small',[status(r),label].filter(Boolean).join(' · '),failed(r)||check(r)?'attention':''))
   btn.onclick=()=>{current=r;list();detail()}
   root.append(btn)
  }
  $b('Pages').hidden=total<=1
  $b('Page').textContent=(page+1)+' / '+total
  $b('Prev').disabled=page===0;$b('Next').disabled=page+1>=total
 }
 function summary(){
  controls()
  let ok=0,bad=0,paired=0,review=0,better=0,same=0,worse=0,urgent=0
  for(const r of rows){
   if(r.refFile)paired++
   if(failed(r))bad++
   if(!completed(r))continue
   ok++
   if(check(r))review++
   if(priority(r))urgent++
   if(score(r)?.errors==null)continue
   const delta=r.data.evaluation.stages[0].errors-score(r).errors
   if(delta>0)better++
   else if(delta===0)same++
   else worse++
  }
  const scored=better+same+worse
  const option=$b('Filter').querySelector('[value="priority"]')
  option.textContent=t('batchPriority')+' ('+urgent+')'
  option.hidden=!urgent&&$b('Filter').value!=='priority'
  $b('Work').hidden=!rows.length
  $b('Info').textContent=rows.length?[
   rows.length+t(' 个文件',' files'),paired+t(' 份匹配答案',' references paired'),
   ignored?ignored+t(' 个不支持的文件已跳过',' unsupported files skipped'):'',
   unused?unused+t(' 份答案未匹配',' references unmatched'):''
  ].filter(Boolean).join(' · '):''
  $b('Progress').textContent=t('处理进度 ','Progress ')+(ok+bad)+' / '+rows.length
  $b('Bar').max=rows.length||1;$b('Bar').value=ok+bad
  const counts=[[t('已处理','Processed'),ok],[t('batchCheck'),review],
   [t('已评分','Scored'),scored],[t('batchError'),bad]]
  $b('Counts').replaceChildren(...counts.map(([text,n],i)=>{
   const box=el('div');box.append(el('small',text),el('b',String(n),(i===1||i===3)&&n?'attention':''));return box
  }))
  $b('Changes').hidden=!scored
  $b('Changes').textContent=t('已评分页面 · 导出文本相对原文','Scored pages · Output vs. raw')+
   t('  ·  改善 ','  ·  Improved ')+better+
   t('  ·  持平 ','  ·  Unchanged ')+same+
   t('  ·  退步 ','  ·  Worse ')+worse
  list()
 }
 function scores(r){
  const box=$b('Scores')
  box.replaceChildren()
  if(draft(r)){box.append(el('p',t('确认修改或更新评分后再导出。','Confirm edits or update scores before exporting.')));return}
  const report=r.data.evaluation
  if(!report)return
  if(r.data.reference_error)box.append(el('p',r.data.reference_error,'fail'))
  if(!report.reference_chars)box.append(el('p',t('没有有效答案，只显示相邻阶段的改动量。','Without a reference, only edit counts are available.')))
  const table=el('table'),head=el('tr')
  const columns=[t('阶段','Stage'),t('改动','Edits')]
  if(report.reference_chars)columns.push(t('错误','Errors'),t('修复','Fixed'),t('新增错误','New errors'),t('正确率','Accuracy'))
  for(const col of columns)head.append(el('th',col))
  table.append(head)
  const labels={raw:t('原文','Raw'),reading:t('batchReading'),preview:t('batchPreview'),final:t('batchFinal')}
  for(const s of report.stages){
   const tr=el('tr'),values=[labels[s.stage],s.changes]
   if(report.reference_chars)values.push(s.errors,s.fixed,s.introduced,s.accuracy_pct.toFixed(2)+'%')
   for(const v of values)tr.append(el('td',v??'—'))
   if(s.introduced>0)tr.cells[4].className='regression'
   table.append(tr)
  }
  box.append(table)
 }
 function detail(){
  const r=current
  if(previewURL){URL.revokeObjectURL(previewURL);previewURL=null}
  const image=$b('Image');image.hidden=true;image.removeAttribute('src')
  $b('Name').textContent=r?.data.name||t('选择文件查看结果','Choose a file to review')
  $b('State').textContent=''
  $b('Fields').replaceChildren()
  $b('Editor').hidden=!r||!completed(r)
  if(!r){
   for(const id of ['Final','Answer'])$b(id).value=''
   for(const id of ['Raw','Reading','Preview','Scores'])$b(id).replaceChildren()
   return
  }
  const d=r.data
  $b('State').textContent=[status(r),d.error,...(d.engines||[]).map(k=>k==='windows'?'Windows OCR':k),...displayWarnings(d.warnings||[],priority(r)).map(warningLabel),
   d.timings_ms?Math.round(Object.values(d.timings_ms).reduce((a,b)=>a+b,0))+' ms':''].filter(Boolean).join(' · ')
  if(!completed(r))return
  if(kind()==='images'&&!['.tiff','.tif'].includes(ext(d.name))){
   previewURL=URL.createObjectURL(r.file);image.src=previewURL;image.hidden=false
  }
  $b('Raw').textContent=d.raw;$b('Reading').textContent=d.reading;$b('Preview').textContent=d.preview
  for(const id of ['Reading','Preview']){
   const node=$b(id)
   node.hidden=node.previousElementSibling.hidden=(id==='Reading'?d.raw===d.reading:d.preview===d.reading)
  }
  $b('Final').value=r.draft??d.final;$b('Answer').value=r.answerDraft??r.answer??''
  const panel=fieldPanel(d.review_evidence,image,()=>$b('Final'),async (target,state)=>{
   if(busy||current!==r)return
   Object.assign(target,state)
   if(!target.confirmed)delete target.reviewed_value
   dirty=true
   if(attached){
    freeze(true)
    try{await record([r])}finally{freeze(false)}
   }
  },()=>busy||current!==r)
  if(panel)$b('Fields').append(panel)
  showReadings($b('Views'),d.review_evidence,d.raw)
  $b('Evidence').open=d.raw!==d.preview
  $b('Reference').open=!!d.reference_error
  scores(r)
 }
 function refresh(){
  if(!running&&rows.length&&rows.every(r=>r.data.status!=='pending'))$b('Current').textContent=t('本轮处理结束','Run complete')
  summary();detail()
 }
 function discard(){
  return !(dirty||rows.some(draft))||confirm(t('替换批次会丢失尚未导出的结果。继续吗？','Discard unexported results and replace this batch?'))
 }
 function reset(){
  attached=false
  current=settings=null;inputs=[];rows=[];page=0;dirty=false
  resetReplace()
  $b('Filter').value='all';$b('Current').textContent='';note();refresh()
 }
 async function evaluate(d,reference){
  return api('batch/score',{raw:d.raw,reading:d.reading,preview:d.preview,final:d.final,reference:reference||null})
 }
 async function reference(r){
  r.answer=''
  r.data.reference_error=r.pairError
  if(r.refFile){
   try{
    if(r.refFile.size>65536)throw Error()
    const value=new TextDecoder('utf-8',{fatal:true}).decode(await batchJobs.bytes(r.refFile))
    if(!value.trim()||Array.from(value).length>12000||value.includes('\0'))throw Error()
    r.answer=value
   }catch{r.data.reference_error=t('请检查标准答案的编码、长度及内容。','Check reference encoding, length and content.')}
  }
 }
 async function measure(r){
  await reference(r)
  r.data.evaluation=await evaluate(r.data,r.answer)
 }
 async function importFiles(files,answers=false){
  if(busy||!files.length||(!answers&&!discard()))return
  freeze(true);note()
  try{
   let sources=answers?inputs:files, references=answers?files:[]
   const plan=await api('batch/plan',{kind:kind(),names:sources.map(path),references:references.map(path)})
   if(!plan.items.length)throw Error(t('没有支持的文件，请检查批处理类型。','No compatible files. Check the input type.'))
   if(answers&&rows.some(r=>r.answer)&&!confirm(t('重新匹配将替换已填写的标准答案。继续吗？','Replace existing references and recompute scores?')))return
   if(kind()==='text'){
    const selected=new Map()
    for(const entry of plan.items){
     if(!answers)selected.set(entry.index,2*1024**2)
     if(entry.answer?.[0]===(answers?'reference':'input'))selected.set(entry.answer[1],65536)
    }
    if(answers)references=await batchJobs.compact(references,selected)
    else sources=await batchJobs.compact(sources,selected)
   }
   const next=plan.items.map((entry,i)=>{
    const match=entry.answer
    const refFile=match?(match[0]==='input'?sources:references)[match[1]]:null
    const data=answers?{...rows[i].data}:{name:entry.name,status:'pending'}
    return {file:sources[entry.index],refFile,pairError:entry.reference_error,data}
   })
   if(answers){
    for(const r of next)if(completed(r))await measure(r)
   }
   const selected=answers?rows.indexOf(current):0
   inputs=sources;rows=next;current=rows[selected]||rows[0];resetReplace()
   ignored=plan.ignored;unused=plan.unused;dirty=answers&&rows.some(completed)
   if(!answers){attached=false;settings=null;page=0;$b('Filter').value='all';$b('Current').textContent=''}
   else if(attached)await capture()
  }catch(e){note(e.message,true)}finally{freeze(false);refresh()}
 }
 async function read(r,retry,lane){
  const max=kind()==='images'?20*1024**2:2*1024**2
  if(!r.file.size||r.file.size>max){
   r.data={name:r.data.name,status:'error',error:t('文件为空或超出大小限制','Empty or oversized file')}
   if(attached)await record([r],!retry)
   return
  }
  // Per-page errors are normal results. Losing the local session instead
  // leaves this page pending and stops the queue before any later files run.
  const next={...r,data:{name:r.data.name}}
  await reference(next)
  const meta={name:r.data.name,answer:next.answer,refError:next.data.reference_error||''}
  if(attached)meta.checkpoint={revision:checkpoint.revision,settings,index:current?.position??0,
   done:checkpoint.done+Number(!retry),position:r.position}
  const header=new TextEncoder().encode(JSON.stringify(meta)),input=batchJobs.body(r.file)
  let body
  if(input instanceof Uint8Array){
   body=new Uint8Array(header.length+input.length)
   body.set(header);body.set(input,header.length)
  }else body=new Blob([header,input])
  const response=await fetch('/batch/item',{method:'POST',headers:{'X-Setup':key,'X-Batch':token,'X-Batch-Lane':String(lane),
    'X-Extension':ext(r.data.name),'X-Review-Bytes':String(header.length),'Content-Type':'application/octet-stream'},body,credentials:'omit'})
  const reply=await response.json()
  if(!response.ok||!reply.page)throw Error(reply.error||t('未收到结果','Missing page result'))
  if(attached){
   if(!reply.checkpoint?.revision)throw Error(t('无法确认自动保存','Autosave was not acknowledged'))
   checkpoint=reply.checkpoint
  }
  r.data=reply.page
  r.answer=completed(r)?next.answer:''
 }
 async function process(retry=false){
  if(busy||active||submitting)return
  const items=rows.filter(r=>retry?failed(r):r.data.status==='pending')
  if(!items.length)return
  const selected={kind:kind(),project:window.learnUI.project(),closed_catalog:$('closedCatalog').checked,
    engine:kind()==='images'?profile():null,
    allowed:kind()==='images'?state.settings.engines.join(','):''}
  if(settings&&Object.keys(selected).some(k=>settings[k]!==selected[k])){
   note(t('请切回本批次原来的项目、名单模式和引擎，或另开一批。','Restore this batch’s project, list mode and reader, or start a new batch.'),true)
   return
  }
  stop=false;running=true;freeze(true);note()
  try{
   // Keep saved job settings independent of CPU count and resume position.
   const parallel=!attached&&!state.lowResource&&selected.engine==='windows'&&
      items.every(r=>r.file.size<=4*1024*1024)
   const opened=await api('batch/open',{...selected,parallel,pages:items.length})
   token=opened.token
   settings=selected
   let lastDraw=0,next=0
   async function consume(lane){
    try{
     while(!stop&&!closed&&next<items.length){
      const r=items[next++]
      $b('Current').textContent=r.data.name
      await read(r,retry,lane)
      dirty=true
      if(performance.now()-lastDraw>=(state.lowResource?400:150)){summary();lastDraw=performance.now()}
      if(current===r)detail()
     }
    }catch(e){stop=true;throw e}
   }
   // Keep response ownership on each original row. Drain active requests
   // before ending a failed/paused batch, even if one fetch rejected.
   const results=await Promise.allSettled(Array.from({length:opened.lanes||1},(_,i)=>consume(i)))
   const failedLane=results.find(x=>x.status==='rejected')
   if(failedLane){
    if(attached){
     attached=false
     await inspect()
     recoveryError=t('请先恢复最近的副本，确认最后一页是否已保存。','Recover the latest copy to check the last saved page.')
    }
    note(t('任务已暂停，未完成的文件可继续处理。','Run paused. Unfinished pages are still queued. ')+failedLane.reason.message,true)
   }
   $b('Current').textContent=stop?t('已暂停，完成的结果可以导出。','Paused. Completed results can be exported.'):t('本轮处理结束','Run complete')
   if(!current||!completed(current))current=rows.find(check)||rows.find(completed)||rows[0]
  }catch(e){note(e.message,true)}
  finally{
   if(token)try{await api('batch/end',{token})}catch(e){note(e.message,true)}
   token=null;running=false;freeze(false);refresh()
  }
 }
 async function save(action){
  if(busy||!current||!completed(current))return
  const r=current, d=r.data, shown=visible(), pos=shown.indexOf(r)
  const final=action==='restore'?d.preview:action==='score'?d.final:(r.draft??d.final)
  const answer=r.answerDraft??r.answer??''
  const next={...d,final,confirmed:action==='confirm'||(action==='score'&&d.confirmed&&d.final===final)}
  if(r.answerDraft!==undefined)next.reference_error=''
  freeze(true);note()
  try{
   next.evaluation=await evaluate(next,answer.trim()?answer:'')
   r.data=next;r.answer=answer;delete r.answerDraft;dirty=true
   if(action!=='score')delete r.draft
   if(attached)await record([r])
   if(action==='confirm'){
    const other=shown.slice(pos+1).concat(shown.slice(0,pos)).find(x=>completed(x)&&!x.data.confirmed)
    if(other){current=other;page=Math.floor(visible().indexOf(other)/perPage)}
    else{
     if(!visible().includes(r))current=visible()[0]
     note(t('已确认。请导出结果以便保留。','Confirmed. Export the results to keep them.'))
    }
   }
  }catch(e){note(e.message,true)}
  finally{freeze(false);refresh()}
 }
 function resetReplace(){
  undo=[];$b('Find').value='';$b('With').value='';$b('Matches').replaceChildren();$b('Replace').open=false
 }
 function showMatches(){
  const from=$b('Find').value,to=$b('With').value,box=$b('Matches')
  box.replaceChildren()
  const hits=[]
  let total=0
  if(from)for(const r of rows){
   if(!completed(r)||r.data.confirmed)continue
   const value=r.data.final,index=value.indexOf(from)
   if(index<0)continue
   const count=value.split(from).length-1
   hits.push(r);total+=count
   if(hits.length<=20){
    const line=el('p',r.data.name+' × '+count+' · '+value.slice(Math.max(0,index-24),index))
    line.append(el('mark',from),value.slice(index+from.length,index+from.length+24))
    box.append(line)
   }
  }
  if(from)box.prepend(el('p',hits.length+t(' 页 · ',' pages · ')+total+t(' 处匹配，最多预览 20 页',' matches, previewing up to 20 pages')))
  $b('Apply').disabled=!total||from===to||rows.some(draft)||busy
  $b('Undo').disabled=busy||rows.some(draft)
  return hits
 }
 async function replaceAll(revert){
  if(busy||rows.some(draft))return
  const from=$b('Find').value,to=$b('With').value
  const changes=revert?undo.filter(x=>x.r.data===x.after):showMatches().map(r=>({r,before:r.data}))
  if(!changes.length)return
  const label=revert?t('撤销替换','Undo replacement'):from+' → '+(to||t('（删除）','(delete)'))
  if(!confirm(label+' · '+changes.length+t(' 页，确定继续？',' pages. Continue?')))return
  freeze(true);note()
  try{
   if(!revert)for(const x of changes){
    const final=x.before.final.split(from).join(to)
    if(Array.from(final).length>12000)throw Error(t('替换后超过单页字数上限，未修改。','Replacement exceeds the page limit. Nothing changed.'))
    x.after={...x.before,final}
    x.after.evaluation=await evaluate(x.after,x.r.answer)
   }
   for(const x of changes)x.r.data=revert?x.before:x.after
   undo=revert?[]:changes
   dirty=true;current=changes[0].r;$b('Filter').value='all';page=Math.floor(rows.indexOf(current)/perPage)
   if(attached)await record(changes.map(x=>x.r))
   note(label+' · '+changes.length+t(' 页已更新',' pages updated'))
  }catch(e){note(e.message,true)}
  finally{freeze(false);refresh()}
 }
 $b('Replace').ontoggle=showMatches
 $b('Find').oninput=$b('With').oninput=showMatches
 $b('Apply').onclick=()=>replaceAll(false)
 $b('Undo').onclick=()=>replaceAll(true)
 $b('SaveJob').onclick=async()=>{
  if(busy||!rows.length||rows.some(draft))return
  if(!confirm(t('将原文件、当前结果和标准答案保存到未加密的任务文件中。请存放到可信位置。继续吗？','Save inputs, results and reference answers in an unencrypted job file? Keep the file private.')))return
  freeze(true);note()
  try{
   const blob=await batchJobs.save(rows,kind(),settings,Math.max(0,rows.indexOf(current)))
   const url=URL.createObjectURL(blob),a=el('a')
   a.href=url;a.download='Adaptive-OCR-'+Date.now()+'.ocrjob';a.click()
   setTimeout(()=>URL.revokeObjectURL(url),30000)
   note(t('请检查下载。重启后点击“打开保存的任务”，再继续处理。','Check your downloads. Use Resume from file after restarting.'))
  }catch(e){note(e.message,true)}finally{freeze(false)}
 }
 $b('OpenJob').onclick=()=>$b('JobFile').click()
 $b('JobFile').onchange=()=>{
  const file=$b('JobFile').files[0];$b('JobFile').value=''
  if(file)restore(file)
 }
 async function restore(file){
  if(busy||!discard())return
  freeze(true);note()
  try{
   const job=file?await batchJobs.read(file,evaluate):await batchJobs.recover(checkpoint.revision,evaluate)
   resetReplace()
   $b('Kind').value=job.kind;settings=job.settings;rows=job.rows;current=job.current
   if(file)attached=false
   else bindCheckpoint(checkpoint)
   inputs=rows.map(r=>r.file);ignored=unused=0;dirty=false
   $b('Filter').value='all';page=Math.floor(rows.indexOf(current)/perPage)
   $b('Current').textContent=t('已恢复任务','Job restored')
   const scope=settings?[settings.project,settings.engine==='auto'?settings.allowed:settings.engine,settings.closed_catalog?t('完整名单','Complete list'):''].filter(Boolean).join(' · '):''
   note(t('已恢复。确认项目和引擎设置后可继续。','Restored. Check the project and reader before resuming. ')+scope)
  }catch(e){note(e.message,true)}finally{freeze(false);refresh()}
 }
 async function download(){
  if(busy||rows.some(draft))return
  const format=$b('Format').value
  if(format==='txt'&&!rows.some(completed)){note(t('没有可导出的文字。','No completed pages to export.'),true);return}
  freeze(true);note()
  try{
   // Small chunks avoid constructing a single oversized UTF-16 string.
   const parts=[]
   let part=''
   for(const row of rows){
    part+=JSON.stringify(row.data)+'\n'
    if(part.length>=256*1024){parts.push(new Blob([part]));part=''}
   }
   if(part)parts.push(new Blob([part]))
   const body=new Blob(parts,{type:'application/x-ndjson'})
   if(body.size>64*1024**2)throw Error(t('导出数据超过 64 MiB，请保留任务副本并拆分批次。','Export exceeds 64 MiB. Save progress and split the batch.'))
   const response=await fetch('/batch/export',{method:'POST',headers:{'X-Setup':key,'X-Export-Format':format},
    body,credentials:'omit'})
   if(!response.ok)throw Error((await response.json()).error)
   const url=URL.createObjectURL(await response.blob()),link=el('a')
   link.href=url;link.download='Adaptive-OCR-'+state.version+'-'+Date.now()+'.'+format
   link.click();setTimeout(()=>URL.revokeObjectURL(url),30000)
   if(format==='zip'||format==='json')dirty=false
   note(t('已请求下载。请检查浏览器下载列表。','Download requested. Check your browser’s downloads.'))
  }catch(e){note(e.message,true)}finally{freeze(false)}
 }
 for(const [button,input] of [['chooseFiles','Files'],['chooseFolder','Folder'],['chooseRefs','Refs']]){
  $(button).onclick=()=>$b(input).click()
  $b(input).onchange=()=>{const files=Array.from($b(input).files);$b(input).value='';importFiles(files,input==='Refs')}
 }
 $b('Drop').ondragover=e=>{e.preventDefault();$b('Drop').classList.add('dragging')}
 $b('Drop').ondragleave=()=>$b('Drop').classList.remove('dragging')
 $b('Drop').ondrop=e=>{e.preventDefault();$b('Drop').classList.remove('dragging');importFiles([...e.dataTransfer.files])}
 $b('Kind').onchange=refresh
 $b('Start').onclick=()=>process()
 $b('Pause').onclick=()=>{stop=true;controls()}
 $b('Retry').onclick=()=>process(true)
 $b('Export').onclick=download
 $('clearBatch').onclick=()=>{if(discard())reset()}
 $b('Filter').onchange=()=>{page=0;current=visible()[0];refresh()}
 $b('Prev').onclick=()=>{page--;list()}
 $b('Next').onclick=()=>{page++;list()}
 $b('Accept').onclick=()=>save('confirm')
 $b('Rescore').onclick=()=>save('score')
 $b('Restore').onclick=()=>save('restore')
 for(const [id,field] of [['Final','draft'],['Answer','answerDraft']]){
  $b(id).oninput=()=>{
   current[field]=$b(id).value
   scores(current);controls();list()
  }
 }
 window.addEventListener('pagehide',()=>{
  if(token)fetch('/batch/end',{method:'POST',keepalive:true,headers:{'X-Setup':key,'Content-Type':'application/json'},body:JSON.stringify({token})}).catch(()=>{})
 })
 window.batchUI={refresh,recoveryControls,inspect,autosaving:()=>attached,busy:()=>busy,hasWork:()=>busy||dirty||rows.some(draft)}
})()
