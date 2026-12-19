'use strict'
Object.assign(messages,{
 saveJob:['保存任务副本','Save progress'],openJob:['打开保存的任务','Resume from file'],
 jobPrivacy:['任务副本含原文件、结果和已配对的答案，未加密。只打开可信的 .ocrjob 文件。','Unencrypted job files include inputs, results and matched answers. Only open trusted .ocrjob files.'],
 batch:['批处理','Batch'],batchIntro:['批量识别或校对，逐页核对结果，再导出到本机。','Read images or review existing text, check individual pages and export locally.'],
 batchImages:['图片识别与校对','Read and correct images'],batchText:['已有 OCR 文字校对','Review OCR exports'],
 batchDrop:['拖入多个文件，或选择整个文件夹','Drop files or select a folder'],batchFiles:['选择文件','Choose files'],batchFolder:['导入文件夹','Import folder'],
 batchRefs:['添加答案文件夹','Add reference folder'],pairing:['可选。与原文件同目录放 name.ref.txt，或用答案文件夹中的同路径 name.txt。','Optional. Use name.ref.txt beside each input or name.txt at the matching path in a reference folder.'],
 clearBatch:['清空批次','Clear batch'],batchGo:['开始批处理','Start batch'],batchPause:['当前文件后暂停','Pause after this file'],batchRetry:['重试失败项','Retry failed'],
 batchExport:['导出结果','Export'],batchZip:['ZIP · 完整结果','ZIP · All results'],batchCSV:['CSV · 评估表','CSV · Metrics'],batchJSON:['JSON · 明细','JSON · Details'],batchTXT:['TXT · 合并文本','TXT · Combined'],
 batchQueue:['文件列表','Files'],batchAll:['全部','All'],batchCheck:['待复核','To check'],batchError:['失败','Failed'],batchUnscored:['未评分','Unscored'],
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
 let inputs=[],rows=[],current=null,settings=null,token=null,previewURL=null
 let busy=false,running=false,stop=false,dirty=false,page=0,ignored=0,unused=0
 const draft=r=>r.draft!==undefined||r.answerDraft!==undefined
 const completed=r=>r.data.status==='ok'
 const failed=r=>r.data.status==='error'
 const score=r=>r.data.evaluation?.stages.at(-1)
 const check=r=>completed(r)&&!r.data.confirmed&&(r.data.final!==r.data.preview||r.data.review_required||r.data.reference_error||score(r)?.errors>0)
 function note(msg='',fail=false){
  const out=$b('Feedback');out.textContent=msg;out.hidden=!msg;out.className=fail?'fail':'ok'
 }
 function freeze(value){
  busy=value
  for(const n of document.querySelectorAll('nav button,#project,#closedCatalog,#newProject,#createProject,#language'))n.disabled=value
  controls()
 }
 function controls(){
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
  if(check(r))return t('batchCheck')
  return t('已处理','Processed')
 }
 function visible(){
  return rows.filter(r=>({all:true,review:check(r),error:failed(r),unscored:completed(r)&&score(r)?.errors==null})[$b('Filter').value])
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
  const ok=rows.filter(completed).length,bad=rows.filter(failed).length
  $b('Work').hidden=!rows.length
  $b('Info').textContent=rows.length?[
   rows.length+t(' 个文件',' files'),rows.filter(r=>r.refFile).length+t(' 份匹配答案',' references paired'),
   ignored?ignored+t(' 个不支持的文件已跳过',' unsupported files skipped'):'',
   unused?unused+t(' 份答案未匹配',' references unmatched'):''
  ].filter(Boolean).join(' · '):''
  $b('Progress').textContent=t('处理进度 ','Progress ')+(ok+bad)+' / '+rows.length
  $b('Bar').max=rows.length||1;$b('Bar').value=ok+bad
  const counts=[[t('成功','Processed'),ok],[t('batchCheck'),rows.filter(check).length],
   [t('已评分','Scored'),rows.filter(r=>score(r)?.errors!=null).length],[t('batchError'),bad]]
  $b('Counts').replaceChildren(...counts.map(([text,n],i)=>{
   const box=el('div');box.append(el('small',text),el('b',String(n),(i===1||i===3)&&n?'attention':''));return box
  }))
  const scored=rows.filter(r=>score(r)?.errors!=null)
  const delta=scored.map(r=>r.data.evaluation.stages[0].errors-score(r).errors)
  $b('Changes').hidden=!scored.length
  $b('Changes').textContent=t('已评分页面 · 导出文本相对原文','Scored pages · Output vs. raw')+
   t('  ·  改善 ','  ·  Improved ')+delta.filter(x=>x>0).length+
   t('  ·  持平 ','  ·  Unchanged ')+delta.filter(x=>x===0).length+
   t('  ·  退步 ','  ·  Worse ')+delta.filter(x=>x<0).length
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
  $b('Editor').hidden=!r||!completed(r)
  if(!r){
   for(const id of ['Final','Answer'])$b(id).value=''
   for(const id of ['Raw','Reading','Preview','Scores'])$b(id).replaceChildren()
   return
  }
  const d=r.data
  $b('State').textContent=[status(r),d.error,...(d.engines||[]).map(k=>k==='windows'?'Windows OCR':k),...(d.warnings||[]),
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
  current=settings=null;inputs=[];rows=[];page=0;dirty=false
  resetReplace()
  $b('Filter').value='all';$b('Current').textContent='';note();refresh()
 }
 async function evaluate(d,reference){
  return api('batch/score',{raw:d.raw,reading:d.reading,preview:d.preview,final:d.final,reference:reference||null})
 }
 async function measure(r){
  r.answer=''
  r.data.reference_error=r.pairError
  if(r.refFile){
   try{
    if(r.refFile.size>65536)throw Error()
    const value=new TextDecoder('utf-8',{fatal:true}).decode(await r.refFile.arrayBuffer())
    if(!value.trim()||Array.from(value).length>12000||value.includes('\0'))throw Error()
    r.answer=value
   }catch{r.data.reference_error=t('请检查标准答案的编码、长度及内容。','Check reference encoding, length and content.')}
  }
  r.data.evaluation=await evaluate(r.data,r.answer)
 }
 async function importFiles(files,answers=false){
  if(busy||!files.length||(!answers&&!discard()))return
  freeze(true);note()
  try{
   const sources=answers?inputs:files, references=answers?files:[]
   const plan=await api('batch/plan',{kind:kind(),names:sources.map(path),references:references.map(path)})
   if(!plan.items.length)throw Error(t('没有支持的文件，请检查批处理类型。','No compatible files. Check the input type.'))
   if(answers&&rows.some(r=>r.answer)&&!confirm(t('重新匹配将替换已填写的标准答案。继续吗？','Replace existing references and recompute scores?')))return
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
   if(!answers){settings=null;page=0;$b('Filter').value='all';$b('Current').textContent=''}
  }catch(e){note(e.message,true)}finally{freeze(false);refresh()}
 }
 async function read(r){
  const max=kind()==='images'?20*1024**2:2*1024**2
  if(!r.file.size||r.file.size>max)throw Error(t('文件为空或超出大小限制','Empty or oversized file'))
  // Per-page errors are normal results. Losing the local session instead
  // leaves this page pending and stops the queue before any later files run.
  let data
  try{
   const response=await fetch('/batch/item',{method:'POST',headers:{'X-Setup':key,'X-Batch':token,
     'X-Extension':ext(r.data.name),'Content-Type':'application/octet-stream'},body:r.file,credentials:'omit'})
   data=await response.json()
   if(!response.ok)throw Error(data.error)
  }catch(e){
   throw Object.assign(Error(e.message),{disconnected:true})
  }
  if(data.status==='error')throw Error(data.error)
  const next={...r,data:{...data,name:r.data.name}}
  try{await measure(next)}catch(e){
   if(e instanceof TypeError)throw Object.assign(Error(e.message),{disconnected:true})
   throw e
  }
  Object.assign(r,next)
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
   token=(await api('batch/open',selected)).token
   settings=selected
   let lastDraw=0
   for(const r of items){
    if(stop||closed)break
    $b('Current').textContent=r.data.name
    try{await read(r)}
    catch(e){
     if(e.disconnected||closed){
      stop=true
      note(t('任务已暂停，未完成的文件可继续处理。','Run paused. Unfinished pages are still queued. ')+e.message,true)
      break
     }
     r.data={name:r.data.name,status:'error',error:e.message||String(e)}
    }
    dirty=true
    // Bound full-list rescans when thousands of tiny text files finish.
    if(performance.now()-lastDraw>=150){summary();lastDraw=performance.now()}
    if(current===r)detail()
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
 $b('JobFile').onchange=async()=>{
  const file=$b('JobFile').files[0];$b('JobFile').value=''
  if(!file||busy||!discard())return
  freeze(true);note()
  try{
   const job=await batchJobs.read(file,evaluate)
   resetReplace()
   $b('Kind').value=job.kind;settings=job.settings;rows=job.rows;current=job.current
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
 window.batchUI={refresh,busy:()=>busy,hasWork:()=>busy||dirty||rows.some(draft)}
})()
