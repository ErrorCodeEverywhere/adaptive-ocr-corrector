'use strict'
Object.assign(messages,{
 archiveTitle:['项目备份与恢复','Project backup and restore'],saveProject:['备份当前项目','Back up project'],openProject:['打开备份','Open backup'],
 archiveHint:['备份包含当前项目的词库、有效确认、处理方式记录和暂停设置。文件为明文，请妥善保管。恢复只会创建新项目。','Includes terms, active confirmations, processing records and pause settings. Keep this plain-text file private. Restore creates a separate project.'],
 restoreName:['新项目名称','New project name'],restoreProject:['恢复为新项目','Restore as new project'],
 allFeedback:['全部确认','All confirmations'],onlyCorrections:['只看改词','Corrections'],onlyKeeps:['只看保留','Kept words'],
 catalogMode:['完整名单模式','Complete list mode'],
 catalogHint:['仅在全部目标词都在项目词库时开启。名单外的新名称可能被误改。切换项目后自动关闭。','Only use this when all target words are listed. Unlisted names may be changed. Switching projects turns it off.'],
 learn:['项目学习','Learning'],project:['当前项目','Project'],newProject:['新建项目','New project'],create:['创建','Create'],
 textIntro:['点选原文中的单词，核对建议或输入你自己的拼写。','Pick a word in the original to review a suggestion or enter your spelling.'],
 imageIntro:['图片只在本机处理。识别后可逐词确认，并保留原始读数。','Images stay local. Review individual words alongside the original reading.'],
 learnIntro:['每个项目单独保存词条和确认记录。换项目不会改变其他项目的建议。','Each project keeps its own dictionary and confirmed examples.'],
 textnote:['仅查看不会保存。需要学习时，请核对将保存的关键词。','Reading text does not save it. Check the context cues before teaching a word.'],
 learnExample:['学习示例','Learning example'],dictionary:['项目词库','Project dictionary'],addTerm:['添加词条','Add term'],
 dictionaryInfo:['管理手动维护的词条。学习记录在下方单独管理。','Manage your own terms here. Confirmed examples appear separately below.'],
 word:['正确拼写','Intended spelling'],variants:['可能误读','OCR variants'],cues:['上下文关键词（必填）','Context cues (required)'],exclude:['排除词','Exclude'],aliases:['关联词','Aliases'],separator:['单词不含数字和路径。关键词每条 2–64 个字符，多个用逗号分隔。','Use a single word without IDs or paths. Separate cues of 2–64 characters with commas.'],
 save:['保存词条','Save term'],export:['导出词库','Export terms'],import:['导入词库','Import terms'],
 transferNote:['JSON 只包含手动词条，导入时合并。同名冲突会取消整次导入。','JSON contains only manual terms. Import merges entries and stops on any conflict.'],
 history:['学习记录','Learning history'],reload:['刷新','Refresh'],more:['更多记录','More records'],
 historyNote:['撤回后，该确认不再参与建议，原词保留为待核记录。其他词条也可能支持同一建议。','Undo withdraws this example. The original word stays pending. Other rules may still support the same suggestion.'],
 privacy:['保存在哪里？','Local storage'],privacyNote:['词库与确认记录保存在本机明文数据库中。处理方式对照另存到 processing.sqlite3，含项目、图片指纹、字高分组、错误统计和时间，不保存图片或原文。','Local databases are unencrypted. processing.sqlite3 stores project and reader IDs, image fingerprints, size groups, counts and timestamps. No images or passages are stored.']
})
;(()=>{
 const work={text:null,image:null}
 let project='default', library=null, changing=false, opening=0, editing=null, pageSize=30
 const split=value=>value.split(/[,，；;\n]/).map(x=>x.trim()).filter(Boolean)
 const call=(op,fields={})=>api('learning/'+op,{project,...fields})
 const el=(tag,txt,cls)=>{const e=document.createElement(tag);if(txt!==undefined)e.textContent=txt;if(cls)e.className=cls;return e}
 const btn=(txt,fn,cls)=>{const e=el('button',txt,cls);e.type='button';e.onclick=fn;return e}
 function note(msg,fail=false){
  $('notice').hidden=!msg;$('notice').textContent=msg;$('notice').className=fail?'fail':'ok'
  if(msg&&fail&&$('notice').getBoundingClientRect().top<0)$('notice').scrollIntoView({block:'nearest'})
 }
 function problem(e){note(e.message||String(e),true)}
 function source(v){
  return ({'cross-word':t('跨词纠错 · 请核对','Cross-word match · check spelling'),'check-word':t('原词也可能正确，请确认','Original may be valid. Check first.'),learned:t('确认记录','Confirmed example'),keep:t('已确认保留','Confirmed original'),
   english:t('英文校对','English review'),conflict:t('线索冲突，请核对','Conflicting cues'),
   confirmed:t('确认记录','Feedback'),variant:t('词库匹配','Dictionary')})[v]||t('项目建议','Project suggestion')
 }
 function viewTerms(){
  if(!library)return
  const termNames=Object.keys(library.terms).sort(),history=library.history
  $('project').replaceChildren(...library.projects.map(n=>new Option(n==='default'?t('默认项目','Default'):n,n)))
  $('project').value=project
  $('catalogLine').hidden=!termNames.length
  if(!termNames.length)$('closedCatalog').checked=false
  $('count').textContent=termNames.length+t(' 个词条 · ',termNames.length===1?' term · ':' terms · ')+history.length+t(' 条确认',history.length===1?' confirmation':' confirmations')
  $('dbPath').textContent=(state?state.storage:'local-data')+'/learning.sqlite3 · '+library.scope
  $('export').disabled=termNames.length===0
  const query=$('findTerm').value.trim().toLowerCase(),terms=$('terms')
  terms.replaceChildren()
  for(const name of termNames){
   const x=library.terms[name]
   if(![name,...x.cues,...x.variants,...(x.exclude||[]),...(x.aliases||[])].join(' ').toLowerCase().includes(query))continue
   const row=el('div',undefined,'entry'),info=el('div'),actions=el('div',undefined,'rowactions')
   info.append(el('strong',name),el('p',(x.variants.length?x.variants.join(' / ')+' → '+name+' · ':'')+t('线索 ','Cues ')+x.cues.join(', ')))
   if(x.exclude?.length)info.append(el('small',t('排除 ','Exclude ')+x.exclude.join(', ')))
   if(x.aliases?.length)info.append(el('small',t('关联 ','Aliases ')+x.aliases.join(', ')))
   actions.append(btn(t('编辑','Edit'),()=>edit(name)),btn(t('删除','Delete'),()=>{
    if(confirm(t('只删除手动词条？学习记录仍会保留。','Delete this manual term? Confirmed examples will remain.')+'\n'+name))
     change('delete',{original:name},t('词条已删除','Term deleted'))
   },'danger'))
   row.append(info,actions);terms.append(row)
  }
  if(!terms.children.length)terms.append(el('p',query?t('没有匹配的词条','No matching terms'):t('暂无手动词条。可以添加一个专有名词和它的常见误读。','Add a term with its common OCR variants to get started.'),'empty'))
  const q=$('findLabel').value.trim().toLowerCase(),records=$('records')
  const filter=$('labelFilter').value
  const matches=history.filter(x=>(filter==='all'||(x.raw===x.actual)===(filter==='keep'))&&
    [x.raw,x.actual,...x.cues].join(' ').toLowerCase().includes(q))
  records.replaceChildren()
  for(const x of matches.slice(0,pageSize)){
   const row=el('div',undefined,'entry'),info=el('div')
   info.append(el('strong',x.raw===x.actual?t('保留原词 ','Keep ')+x.raw:x.raw+' → '+x.actual))
   const timestamp=/^ui-(\d{4})(\d\d)(\d\d)(\d\d)(\d\d)(\d\d)-/.exec(x.id)
   const stamp=timestamp?new Date(Date.UTC(...timestamp.slice(1).map((v,i)=>Number(v)-(i===1?1:0)))).toLocaleString(en?'en':'zh-CN'):''
   info.append(el('p',x.cues.join(', ')),el('small',stamp))
   row.append(info,btn(t('撤回学习','Undo learning'),()=>{
    if(confirm(t('撤回这条确认？原词将回到待核状态。','Withdraw this example? The original will return to pending.')+'\n'+x.raw+' → '+x.actual))
     change('undo',{id:x.id},t('已撤回并重新校对','Example withdrawn. Preview refreshed.'))
   },'danger'))
   records.append(row)
  }
  if(!records.children.length)records.append(el('p',q?t('没有匹配记录','No matching examples'):t('尚无已确认的学习记录。','No confirmed examples yet.'),'empty'))
  $('more').hidden=matches.length<=pageSize
 }
 function edit(name=null){
  editing=name
  const entry=library.terms[name]||{}
  $('editor').hidden=false;$('word').value=name||''
  for(const key of ['cues','variants','aliases','exclude'])$(key).value=(entry[key]||[]).join(', ')
  $('word').focus()
 }
 function reset(which){
  delete $(which+'Review').dataset.openWords
  work[which]=null;$(which+'Review').hidden=true;$(which+'Review').replaceChildren()
  if(which==='text')$('corrected').hidden=true
 }
 async function scan(which,input,local=new Map(),page=null){
  if(!input.trim()&&!page){reset(which);return}
  const item=work[which]={input,local,page,choice:null},startProject=project
  $(which+'Review').hidden=true
  $(which+'Review').replaceChildren()
  if(page&&!input.trim()){
   item.data={input,words:[]}
   draw(which)
   return
  }
  if(which==='text')$('corrected').hidden=true
  try{
   const r=await call('review',{text:input,closed_catalog:$('closedCatalog').checked})
   if(work[which]!==item||startProject!==project)return
   item.data=r
   const first=r.words.findIndex(x=>x.target!==x.raw||x.source==='conflict')
   item.choice=first<0?null:first
   draw(which)
  }catch(e){if(work[which]===item)problem(e)}
 }
 let strategyRequest=0
 async function processing(action='list',fields={},reader=comparable.includes(profile())?profile():'windows'){
  const ticket=++strategyRequest,here=project,root=$('processingHistory')
  if(action==='list')root.replaceChildren()
  try{
   const data=await api('processing/'+action,{...fields,project:here,reader})
   if(here!==project||ticket!==strategyRequest)return
   const line=el('div',undefined,'line')
   const select=el('select')
   select.setAttribute('aria-label',t('查看引擎的学习记录','Reader history'))
   for(const key of comparable)select.append(new Option(names[key],key))
   select.value=reader
   select.onchange=()=>processing('list',{},select.value)
   line.append(el('h2',t('处理方式学习','Processing history')),
    btn(data.paused?t('恢复使用','Resume'):t('暂停使用','Pause'),()=>processing('pause',{value:!data.paused},reader),'toggleProcessing'))
   root.replaceChildren(line,el('p',t('仅用于固定引擎。此列表只切换记录视图。暂停后，读图沿用默认页面流程，历史记录保留。撤回从下次读图起生效。',
    'Fixed readers only. This list changes the history view without switching readers. Pausing restores the page workflow and keeps your records. Undo takes effect on the next read.')),select)
   root.append(el('small',t('当前项目已确认 ','Confirmed in this project · ')+data.records.length+' · '+(data.paused?t('已暂停','Paused'):t('已启用','Enabled'))))
   for(const x of data.records){
    const row=el('div',undefined,'entry'),info=el('div')
    info.append(el('strong',x.created+' UTC · '+x.profile+' px'),
     el('p',t('字符数 ','Characters ')+x.chars+t(' · 错误数 · 页面 ',' · Errors · Page ')+x.baseline+
      t(' / 直读 ',' / Direct ')+x.direct+t(' / 预处理 ',' / Prepared ')+x.prepared))
    row.append(info,btn(t('撤回对照','Undo comparison'),()=>{
     if(here===project&&confirm(t('撤回这一条对照记录？','Undo this comparison?')))processing('undo',{id:x.id},reader)
    },'undoProcessing'))
    root.append(row)
   }
  }catch(e){if(here===project)root.replaceChildren(el('p',e.message,'fail'))}
 }
 function processingNote(c){
  const reasons={paused:t('已暂停','Paused'),insufficient:t('样本不足','Insufficient examples'),
   unsupported:t('版面不适用','Unsupported layout'),tie:t('效果相同','Tied results'),
   unavailable:t('无法读取记录','History unavailable'),fallback:t('候选读数需复核','Candidate needs review'),
   'no-consensus':t('未达到切换条件','Insufficient evidence')}
  if(c.method==='default')return t('采用默认页面流程 · ','Default page workflow · ')+reasons[c.reason]
  return (c.method==='direct'?t('按反馈直读原图','Direct read from feedback'):t('按反馈预处理','Preparation from feedback'))+
   ' · '+c.wins+'/'+c.examples+t(' 张对照图错误更少，请核对本次结果。',' comparisons improved. Check this reading.')
 }
 function confirmTrial(item,body,reference,chars){
  const page=item.page,trial=page.trial
  if(!trial||trial.project!==project||chars<20){
   body.append(el('p',t('仅支持当前项目的单块正文，请核对至少 20 个非空白字符。',
    'Use one text block in the current project and verify at least 20 non-space characters.')))
   return
  }
  body.append(el('p',t('核对标准答案后，可记住三种读法的错误数。至少 3 张相似图片有改善、没有退步且总增益达到 0.5 个百分点才会切换。只保存统计、图片指纹和项目等信息，可在“项目学习”中撤回。',
   'Save error counts for all three methods only after checking the reference. Switching requires at least three wins, no losses and a gain of 0.5 percentage points. Only counts, image fingerprint and project metadata are saved. Undo under Learning.')))
  const message=el('p')
  const save=btn(t('确认对照并学习','Confirm comparison & learn'),async()=>{
   if(work.image!==item||project!==trial.project)return
   save.disabled=true
   try{
    const result=await api('processing/confirm',{project,reader:trial.reader,id:trial.id,reference})
    delete page.trial
    save.remove()
    message.textContent=t('已记录。同类图片共 ','Saved. Similar examples · ')+result.records.filter(x=>x.profile===trial.profile).length
    message.className='ok'
    if(tab==='learn')processing()
   }catch(e){message.textContent=e.message;message.className='fail';save.disabled=false}
  },'confirmTrial')
  body.append(save,message)
 }
 function evaluation(item){
  const r=item.data,page=item.page
  const box=el('details',undefined,'evaluation'),body=el('div',undefined,'scores')
  const label=el('label',t('标准答案（可选）','Reference text (optional)')),ref=el('textarea')
  ref.rows=2;ref.maxLength=12000;ref.spellcheck=false;ref.autocomplete='off';ref.value=item.reference||''
  ref.placeholder=t('留空只看改动量和耗时','Leave blank for edit counts and timings only')
  ref.oninput=()=>{item.reference=ref.value;body.replaceChildren()}
  label.append(ref)
  const times=[]
  if(page)times.push(t('整页识别','Page OCR')+' '+page.page_ms.toFixed(2)+' ms')
  if(r.general_ms!=null)times.push(t('通用校对','General')+' '+r.general_ms.toFixed(2)+' ms',
   t('校对总计（含通用）','Full review incl. general')+' '+r.review_ms.toFixed(2)+' ms')
  const names={direct:t('原图直读','Direct'),prepared:t('预处理后','Prepared'),raw:t('页面原文','Raw page'),reading:page?t('页面读数','Page reading'):t('原文','Input'),
   general:t('通用校对','General'),project:t('项目预览','Project')}
  const button=btn(t('评估各阶段','Evaluate stages'),async()=>{
   const reference=ref.value.trim()||null
   const data={reading:r.input,reference}
   if(page)data.raw=page.raw
   if(r.general!=null)Object.assign(data,{general:r.general,project:r.preview})
   button.disabled=true
   function tableFor(report){
    const table=el('table'),head=el('tr')
    const titles=[t('阶段','Stage'),t('改动','Edits')]
    if(reference)titles.push(t('错误','Errors'),t('修复','Fixed'),t('新增错误','New errors'),t('字符正确率','Accuracy'),t('变化（百分点）','Change (pp)'))
    for(const name of titles)head.append(el('th',name))
    table.append(head)
    for(const s of report.stages){
     const row=el('tr'),values=[names[s.stage],s.changes]
     if(reference)values.push(s.errors,s.fixed,s.introduced,s.accuracy_pct.toFixed(2)+'%',
      s.delta_pp==null?null:(s.delta_pp>0?'+':'')+s.delta_pp.toFixed(2))
     for(const value of values)row.append(el('td',value??'—'))
     if(s.introduced>0)row.cells[4].className='regression'
     table.append(row)
    }
    return table
   }
   try{
    const report=await api('evaluate',data)
    const pair=page?.pair
    const comparison=pair&&await api('evaluate',{direct:pair.direct,prepared:pair.prepared,reference})
    if((ref.value.trim()||null)!==reference)return
    body.replaceChildren()
    if(comparison){
     const ms=pair.times
     body.append(el('h3',t('单独预处理对照','Preprocessing comparison')),
      el('p',t('直读','Direct')+' '+ms.direct_ocr.toFixed(2)+' ms · '+t('预处理','Preparation')+' '+
       ms.preprocess.toFixed(2)+' ms · '+t('处理后识别','Prepared OCR')+' '+ms.ocr.toFixed(2)+' ms'),
      tableFor(comparison),el('h3',t('完整页面流程','Full page workflow')))
    }
    body.append(tableFor(report))
    if(reference)body.append(el('p',t('标准答案字数 ','Reference characters ')+report.reference_chars+
     t(' · 按字符编辑距离评分，忽略空白，保留大小写和标点。',' · Edit distance ignores whitespace and keeps case and punctuation.')))
    if(reference&&pair)confirmTrial(item,body,reference,report.reference_chars)
   }catch(e){body.replaceChildren(el('p',e.message,'fail'))}
   finally{button.disabled=false}
  })
  box.append(el('summary',t('阶段评估','Stage evaluation')),el('p',times.join(' · ')),
   el('p',t('逐行与上一行比较。只评估自动预览，排除手动修改。标准答案仅在本机评分，不保存或学习。',
   'Each row compares with the previous row. Manual edits are excluded. Reference text stays local and is never saved or learned.')),
   label,button,body)
  if(page?.comparison_failed)box.append(el('p',t('额外对照失败，页面结果已保留。','Comparison failed. Page results are still available.'),'fail'))
  return box
 }
 function draw(which){
  const item=work[which]
  if(!item?.data)return
  const image=which==='image',root=$(which+'Review'),r=item.data,chars=Array.from(r.input)
  root.hidden=false;root.replaceChildren()
  if(item.page?.processing)root.append(el('p',processingNote(item.page.processing),'processChoice'))
  const heading=el('div',undefined,'line'),copy=btn(t('复制预览','Copy preview'),async()=>{
   try{await navigator.clipboard.writeText(item.draft??preview);note(t('已复制','Copied'));copy.textContent=t('已复制','Copied');setTimeout(()=>{copy.textContent=t('复制预览','Copy preview')},1200)}catch{note(t('请手动选中预览复制','Select the preview and copy it manually.'),true)}
  })
  const details=image?el('details',undefined,'wordTools'):root
  if(image){
   details.open=!!root.dataset.openWords
   details.append(el('summary',t('逐词校对与项目学习','Review words and teach this project')))
   details.ontoggle=()=>{if(details.isConnected)root.dataset.openWords=details.open?'yes':''}
   copy.className='primary'
  }
  heading.append(el('h3',image?t('识别结果','Result'):t('逐词校对','Review words')),copy)
  const overlay=el('div',undefined,'tokens')
  let next=0,preview='',changed=0
  r.words.forEach((x,index)=>{
   const protectedLine=image&&item.page?.small_text&&item.page.protected_lines?.some(([a,b])=>a<x.end&&x.start<b)
   const gap=chars.slice(next,x.start).join('')
   const value=item.local.has(index)?item.local.get(index):(protectedLine?x.raw:x.value)
   preview+=gap+value;next=x.end;overlay.append(gap)
   if(value!==x.raw)changed++
   const tag=btn(x.raw,()=>{item.choice=index;draw(which)},'token')
   tag.dataset.idx=index
   if(x.source==='keep')tag.classList.add('kept')
   if(x.source==='conflict'||(x.raw!==x.target&&x.value===x.raw))tag.classList.add('ask')
   if(value!==x.raw)tag.classList.add('different')
   if(index===item.choice)tag.classList.add('selected')
   tag.title=(x.source?source(x.source)+' · ':'')+x.raw+(x.raw!==x.target?' → '+x.target:'')
   overlay.append(tag)
  })
  const tail=chars.slice(next).join('');preview+=tail;overlay.append(tail)
  root.append(heading)
  details.append(el('p',t('点击任意单词修改。带数字、路径或编号的内容不能学习。','Click a word to edit it. Numbers, paths and IDs are protected.'),'note'),overlay)
  const x=r.words[item.choice]
  if(x){
   const i=item.choice,card=el('div',undefined,'decision'),top=el('div',undefined,'line')
   top.append(el('b',x.raw+(x.target===x.raw?'':' → '+x.target)),el('span',x.source?source(x.source):t('手动纠错','Manual edit'),'badge'))
   const grid=el('div',undefined,'fields'),label=el('label',t('正确拼写','Correct spelling')),answer=el('input')
   answer.className='answer';answer.maxLength=64;answer.value=item.local.get(i)||x.target;answer.spellcheck=false
   const hint=el('label',t('匹配关键词（命中任一）','Context cues (any match)')),cue=el('input')
   cue.className='clues';cue.value=x.cues[0]||'';cue.placeholder=t('例如 soybean','Example: soybean')
   label.append(answer);hint.append(cue);grid.append(label,hint)
   const options=el('div',undefined,'choices')
   for(const h of x.cues)options.append(btn(h,()=>{cue.value=h;cue.focus()},'cue'))
   const actions=el('div',undefined,'rowactions')
   const remember=keep=>{
    const actual=keep?x.raw:answer.value.trim()
    if(x.confirmed&&actual===x.target&&cue.value===x.cues[0]){
     item.local.set(i,actual);item.choice=null;draw(which);note(t('已使用之前的确认，本次未重复记录','Applied the existing choice without recording a duplicate.'));return
    }
    if(!keep&&actual===x.raw&&!x.confirmed){
     note(t('请改成正确拼写。若原词正确，请点“保留并记住”。','Enter a correction or choose Remember original.'),true);return
    }
    if(!actual||!split(cue.value).length){note(t('请填写正确拼写和至少一个匹配关键词。','Enter a spelling and at least one context cue.'),true);return}
    change('confirm',{raw:x.raw,actual,cues:split(cue.value)},t('已记住 ','Saved ')+x.raw+' → '+actual,r.revision,{which,i,actual,item})
   }
   actions.append(btn(t('确认并记住','Confirm & learn'),()=>remember(false),'primary remember'),
    btn(t('保留并记住','Remember original'),()=>remember(true),'keep'),
    btn(t('仅本次修改','Apply once'),()=>{if(!answer.value.trim())return;item.local.set(i,answer.value.trim());item.choice=null;draw(which)},'once'),
    btn(t('忽略建议','Dismiss'),()=>{item.local.set(i,x.raw);item.choice=null;draw(which)},'dismiss'))
   card.append(top,grid,options,el('small',t('点“记住”才会保存这对词和所填线索。下次匹配附近两词，多个线索用逗号分隔。','Only Learn or Remember saves this pair and the cues. Match within two words on either side. Separate cues with commas.')),actions)
   details.append(card)
  }
  const holder=image?el('pre',preview):$('suggestion')
  holder.textContent=preview
  const hint=changed+t(' 处预览变化 · 原文保留',changed===1?' preview change · original retained':' preview changes · original retained')
  if(image){
   const editField=el('textarea')
   editField.rows=Math.min(12,Math.max(3,preview.split('\n').length+1))
   editField.maxLength=12000;editField.spellcheck=false
   editField.setAttribute('aria-label',t('修改本次结果','Edit this result'))
   const restore=btn(t('恢复预览','Reset preview'),()=>{delete item.draft;draw(which)},'ghost')
   const edit=btn(t('修改文字','Edit text'),()=>{
    item.draft=preview
    edit.replaceWith(restore)
    editField.hidden=false;holder.hidden=true;details.hidden=true
    copy.disabled=!editField.value.trim()
    panel?.after(editNote)
    if(!panel)editField.after(editNote)
    editField.focus()
   },'ghost')
   editField.className='manualText'
   editField.value=item.draft??preview
   editField.oninput=()=>{item.draft=editField.value;copy.disabled=!editField.value.trim()}
   const editing=item.draft!==undefined
   heading.insertBefore(editing?restore:edit,copy)
   editField.hidden=!editing;holder.hidden=editing
   details.hidden=editing
   root.append(holder,editField)
   const panel=fieldPanel(item.page?.review_evidence,$('preview'),()=>{
    if(editField.hidden)edit.click()
    return root.querySelector('.manualText')
   },(target,state)=>{
    Object.assign(target,state)
    if(!target.confirmed)delete target.reviewed_value
   })
   if(panel)root.append(panel)
   const editNote=el('p',t('仅修改本次复制的文字，不写入词库。换图前请复制。','Changes apply to this copy only. Copy before switching images. No changes are learned.'),'note')
   if(editing){
    copy.disabled=!item.draft.trim()
    root.append(editNote)
   }
   if(changed)root.append(el('small',hint))
   root.append(details)
   if(!preview.trim()&&!editing){
    holder.textContent=t('没有读到文字。请换用更清晰的原图，或在设置中切换引擎。','No text found. Try a clearer image or another reader.')
    copy.disabled=true
   }
  }
  else{$('flags').textContent=hint;$('corrected').hidden=false}
  root.append(evaluation(item))
 }
 async function refresh(resetLocal=false){
  await Promise.all(Object.entries(work).map(([k,r])=>r?scan(k,r.input,resetLocal?new Map():r.local,r.page):null))
 }
 async function load(name){
  if(changing){viewTerms();return}
  const ticket=++opening
  try{
   const result=await api('learning/list',{project:name})
   if(ticket!==opening)return
   $('closedCatalog').checked=false
   project=result.project;library=result
   $('editor').hidden=true;$('projectForm').hidden=true
   $('findTerm').value=$('findLabel').value='';pageSize=30
   note('');viewTerms();await refresh(true)
   if(tab==='learn')processing()
  }catch(e){problem(e)}
 }
 async function change(action,data,msg,rev,choice){
  if(changing||!library)return
  changing=true;$('project').disabled=true
  const here=project
  try{
   const result=await call(action,{revision:rev||library.revision,...data})
   ++opening;library=result;project=result.project
   const switched=here!==project
   if(switched||['delete','term','import'].includes(action))$('closedCatalog').checked=false
   if(switched){$('findTerm').value=$('findLabel').value='';pageSize=30}
   $('projectForm').hidden=true;$('editor').hidden=true
   if(choice&&work[choice.which]===choice.item){
    choice.item.local.delete(choice.i)
   }
   viewTerms();note(msg)
   await refresh(switched||action==='undo')
   if(switched&&tab==='learn')processing()
   if(choice&&work[choice.which]?.input===choice.item.input){
    const updated=work[choice.which]
    if(updated.data&&updated.data.words[choice.i]?.value!==choice.actual)updated.local.set(choice.i,choice.actual)
    updated.choice=null;draw(choice.which)
   }
  }catch(e){problem(e)}finally{changing=false;$('project').disabled=false}
 }
 $('project').onchange=()=>load($('project').value)
 $('closedCatalog').onchange=()=>refresh()
 $('newProject').onclick=()=>{$('projectForm').hidden=!$('projectForm').hidden;$('newName').value='';$('newName').focus()}
 $('createProject').onclick=()=>change('create',{project:$('newName').value.trim()},t('已切换项目','Project selected'))
 $('newName').onkeydown=e=>{if(e.key==='Enter')$('createProject').click()}
 $('cancelProject').onclick=()=>{$('projectForm').hidden=true}
 $('learningExample').onclick=()=>{
  clearImport()
  $('input').value='The soybean MISQ soup is ready.\n我是歌手的粉丝 FUN.\nThe optional arqument is missing.'
  scan('text',$('input').value).then(()=>{
   const r=work.text
   if(r?.data){const n=r.data.words.findIndex(x=>x.raw==='MISQ');if(n>=0){r.choice=n;draw('text')}}
  })
  note(t('点选 MISQ，填入 MISO，保留关键词 soybean，再点“确认并记住”。','Select MISQ, enter MISO, keep soybean as the cue and choose Confirm & learn.'))
 }
 $('addTerm').onclick=()=>edit()
 $('cancelTerm').onclick=()=>{$('editor').hidden=true}
 $('saveTerm').onclick=()=>{
  const entry={}
  for(const k of ['cues','variants','aliases','exclude'])entry[k]=split($(k).value)
  change('term',{original:editing,terms:{[$('word').value.trim()]:entry}},t('词条已保存','Term saved'))
 }
 $('reload').onclick=()=>load(project)
 $('findLabel').oninput=$('findTerm').oninput=()=>{pageSize=30;viewTerms()}
 $('labelFilter').onchange=()=>{pageSize=30;viewTerms()}
 let restoreData=null
 $('saveProject').onclick=async()=>{
  if(!library||changing)return
  const scope=library.scope
  try{
   const data=await call('backup')
   const url=URL.createObjectURL(new Blob([JSON.stringify(data)],{type:'application/json'}))
   const a=el('a');a.href=url;a.download='OCR-'+scope+'-'+Date.now()+'.json'
   a.click();setTimeout(()=>URL.revokeObjectURL(url),30000)
   note(t('已请求下载项目备份。请核对下载文件。','Backup requested. Check your downloads.'))
  }catch(e){problem(e)}
 }
 $('openProject').onclick=()=>$('projectFile').click()
 $('closeRestore').onclick=()=>{restoreData=null;$('restorePanel').hidden=true}
 $('projectFile').onchange=async()=>{
  const file=$('projectFile').files[0];$('projectFile').value=''
  if(!file)return
  $('closeRestore').click()
  try{
   if(file.size>16*1024**2)throw Error(t('备份超过 16 MiB','Backup exceeds 16 MiB'))
   const data=JSON.parse(await file.text())
   if(data?.format!=='adaptive-ocr-project-1'||typeof data.project!=='string'||!Array.isArray(data.history))
    throw Error(t('请选择项目备份 JSON 文件','Choose a project backup JSON file'))
   const trials=Object.values(data.processing).reduce((n,g)=>n+g.records.length,0)
   $('backupSummary').textContent=data.project+' · '+Object.keys(data.terms).length+t(' 个词条 · ',' terms · ')+
    data.history.length+t(' 条确认 · ',' confirmations · ')+trials+t(' 条对照',' comparisons')
   $('restoreName').value=data.project.slice(0,12)+t(' 副本',' copy')
   restoreData=data;$('restorePanel').hidden=false;$('restoreName').focus()
  }catch(e){problem(e)}
 }
 $('restoreProject').onclick=async()=>{
  if(!restoreData||changing)return
  const name=$('restoreName').value.trim()
  $('restoreProject').disabled=true
  try{
   const result=await api('learning/restore',{project:name,backup:restoreData})
   $('closeRestore').click();$('labelFilter').value='all'
   await load(result.project)
   note(t('已恢复到新项目 ','Restored into ')+result.project)
  }catch(e){problem(e)}finally{$('restoreProject').disabled=false}
 }
 $('more').onclick=()=>{pageSize+=30;viewTerms()}
 $('export').onclick=()=>{
  if(!library)return
  const blob=new Blob([JSON.stringify({format:'adaptive-ocr-terms-1',terms:library.terms})],{type:'application/json'})
  const url=URL.createObjectURL(blob),link=el('a');link.href=url;link.download=library.scope+'-terms.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),2000)
 }
 $('import').onclick=()=>$('jsonFile').click()
 $('jsonFile').onchange=async()=>{
  const file=$('jsonFile').files[0];$('jsonFile').value=''
  if(!file)return
  const name=project,rev=library.revision
  try{
   if(file.size>240000)throw Error(t('文件超过 240 KB','File exceeds 240 KB'))
   const obj=JSON.parse(await file.text())
   if(obj?.format!=='adaptive-ocr-terms-1'||!obj.terms||Array.isArray(obj.terms)||typeof obj.terms!=='object')throw Error(t('请选择导出的词库 JSON','Choose an exported dictionary JSON'))
   if(name!==project)return
   if(confirm(t('合并词条到当前项目？','Merge terms into the current project?')+' '+name+' · '+Object.keys(obj.terms).length))
    await change('import',{terms:obj.terms},t('导入成功','Import complete'),rev)
  }catch(e){problem(e)}
 }
 window.learnUI={scan,reset,project:()=>project,changed:()=>{
  if(tab==='learn')processing()
  if(library)viewTerms()
  for(const part of ['text','image']){
   const container=$(part+'Review')
   const oldAnswer=container.querySelector('.answer')?.value
   const oldCue=container.querySelector('.clues')?.value
   if(!container.querySelector('.manualText:focus'))draw(part)
   if(!container.hidden&&container.querySelector('.answer')&&oldAnswer!==undefined){
    container.querySelector('.answer').value=oldAnswer;container.querySelector('.clues').value=oldCue
   }
  }
 }}
 init().then(()=>load(project))
})()
