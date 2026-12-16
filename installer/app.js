'use strict'
const $=id=>document.getElementById(id)
let key=location.hash.slice(1)||sessionStorage.getItem('ocr-key')
if(key){sessionStorage.setItem('ocr-key',key);history.replaceState(null,'','/')}
let en=!navigator.language.toLowerCase().startsWith('zh'),tab='setup',state,active=false,task='',timer,chosen=new Set(),estimateId=0,closed=false
const names={windows:'Windows OCR',tess:'Tesseract.js',paddle:'PP-OCRv5',glm:'GLM-OCR',qwen:'Qwen3-VL-2B',vl:'PaddleOCR-VL-1.8'}
const messages={
  exit:['退出','Exit'],title:['配置识别引擎','Set up OCR engines'],subtitle:['文字校对已可用。选择需要的图像引擎，安装后即可在本机读图。','Text review is ready. Choose an engine to read images on this computer.'],
  setup:['引擎管理','Engines'],text:['文字校对','Review text'],image:['图片识别','Read PNG'],choose:['选择引擎','Choose engines'],clear:['清空选择','Clear selection'],
  plan:['安装清单','Installation plan'],install:['安装并验证','Install and verify'],cancel:['取消','Cancel'],foot:['本地运行','Local processing'],
  requirements:['每项显示单独安装的预计下载量。共用依赖只下载一次，安装清单会去重。','Estimates include shared components. The total counts each download once.'],
  help:['安装、隐私与移除','Installation, privacy and removal'],helptext:[
  '安装时只从软件和模型发布方下载文件，识别时无需上传图片。请阅读随包的第三方来源和许可说明。图片经本机回环地址传给本机程序，临时文件在任务结束时清理。\n安装文件留在 local-data。若要移除，先退出程序，再移走对应目录。原有模型不受影响。重新打开 Install.cmd 可继续使用。请勿关闭 Windows 安全保护。','Setup contacts the software and model publishers for selected downloads. See the package guide for sources and licensing. Images stay on this PC. The local service removes temporary input files after each run.\nInstalled files live in local-data. Exit setup before removing this folder. External models are untouched. Reopen Install.cmd to use the app. Keep Windows protection enabled.'],
  sample:['检查英文文本','Review English text'],textnote:['先用示例试试。此模式不下载模型，不保存输入。','Try the sample first. No downloads or saved history.'],input:['输入文字','Input'],reset:['恢复示例','Reset sample'],review:['校对文字','Review text'],suggested:['建议文本','Suggested text'],
  localpng:['读取本机 PNG 图片','Read a PNG on this PC'],pngnote:['仅支持单帧 PNG，最大 20 MB、1,600 万像素。核对重要数字和符号。','Single-frame PNG up to 20 MB and 16 million pixels. Check critical values and symbols.'],missing:['请先在引擎管理中安装一个引擎。','Install an engine first.'],engine:['识别引擎','OCR engine'],png:['选择 PNG','Choose a PNG'],read:['读取图片','Read image'],output:['建议读数','Preview'],raw:['模型原始读数','Raw reading'],
  windows:['系统引擎，适合快速试用。需要英语 OCR 语言包。','Built into Windows. Requires the English OCR language pack.'],
  tess:['传统英文识别。自动准备 Node 与英语数据。','English OCR with a private Node runtime and language data.'],
  paddle:['轻量 CPU 检测和英文识别，单独配置运行库。','Mobile detection and English recognition on CPU.'],
  glm:['适合英文正文。使用本机视觉模型。','Local vision model for English paragraphs.'],
  qwen:['适合对照检查文字与标点。','A second reading for text and punctuation.'],
  vl:['适合文档与多栏排版。使用本机视觉模型。','Local vision model for documents and columns.']
}
const t=(a,b)=>b===undefined?messages[a][en?1:0]:(en?b:a)
const size=n=>n>=1e9?(n/1e9).toFixed(2)+' GB':Math.ceil(n/1e6)+' MB'
function showError(e){$('error').textContent=e.message||String(e);$('error').hidden=false}
async function api(path,payload={},image=false){
 const headers={'X-Setup':key,'Content-Type':image?'image/png':'application/json'}
 if(image)headers['X-Engine']=$('profile').value
 const res=await fetch('/'+path,{method:'POST',headers,body:image?payload:JSON.stringify(payload),credentials:'omit'})
 const json=await res.json()
 if(!res.ok)throw Error(json.error||'Local setup unavailable')
 return json
}
function view(where){
 tab=where
 for(const [name,id]of [['setup','manage'],['text','prose'],['image','pictures'],['learn','library']]){
  $(id).hidden=where!==name;$(name).classList.toggle('current',where===name);$(name).setAttribute('aria-pressed',where===name)
 }
 document.querySelector('h1').textContent=where==='setup'?t('title'):t(where)
 document.querySelector('.intro p').textContent=where==='setup'?t('subtitle'):t(where+'Intro')
 $('projectBar').hidden=where==='setup'
 if(where==='setup')$('projectForm').hidden=true
 if(window.learnUI)window.learnUI.changed(where)
}
async function estimate(){
 const seq=++estimateId,keys=Array.from(chosen)
 $('install').disabled=active||!keys.length
 $('clear').disabled=active||!keys.length
 $('selected').textContent=keys.map(k=>names[k]).join(' · ')||t('尚未选择引擎','No engine selected')
 try{
  const obj=await api('estimate',{engines:keys})
  if(seq===estimateId)$('amount').textContent=t('预计下载 ','Estimated download ')+size(obj.bytes)
 }catch(e){if(!closed)showError(e)}
}
function render(){
 document.documentElement.lang=en?'en':'zh-CN'
 $('language').textContent=en?'简体中文':'English'
 for(const node of document.querySelectorAll('[data-i]'))node.textContent=t(node.dataset.i)
 view(tab)
 if(!state)return
 $('status').textContent=t('文字自检通过','Text check passed')
 $('version').textContent=state.version
 $('free').textContent=t('剩余 ','Free ')+size(state.free)
 $('path').textContent=state.storage
 $('scope').textContent=t('仅安装到此目录，不修改系统 Python 或 PATH。视觉模型需要较大空间，首次验证需等待模型加载。','Private installation. System Python and PATH stay unchanged. Large models take extra time to load.')
 $('cards').replaceChildren()
 for(const [id,name] of Object.entries(names)){
  const card=document.createElement('label'),line=document.createElement('div'),title=document.createElement('b'),toggle=document.createElement('input'),desc=document.createElement('span'),info=document.createElement('small')
  card.className='card';line.className='line';title.textContent=name;desc.textContent=t(id);toggle.type='checkbox';toggle.id='pick-'+id;toggle.checked=chosen.has(id);toggle.disabled=active
  toggle.onchange=()=>{if(toggle.checked)chosen.add(id);else chosen.delete(id);estimate()}
  info.textContent=state.ready.includes(id)?t('已验证 · 可重新检查','Verified · check again'):(state.sizes[id]?t('约 ','About ')+size(state.sizes[id]):t('文件已缓存','Files cached'))
  line.append(title,toggle);card.append(line,desc,info);$('cards').append(card)
 }
 const previous=$('profile').value
 $('profile').replaceChildren(...state.ready.map(k=>new Option(names[k],k)))
 if(state.ready.includes(previous))$('profile').value=previous
 $('reader').hidden=!state.ready.length;$('missing').hidden=$('goto').hidden=!!state.ready.length
 $('read').disabled=active||!$('file').files.length
 $('file').disabled=active;$('profile').disabled=active
 estimate()
}
function log(text,cls){
 const n=document.createElement('div');n.textContent=text;n.className=cls;$('outcome').append(n)
}
function update(s){
 state=s;const was=active;active=s.busy
 if(!was&&!active&&task==='')return
 $('job').hidden=!active||task==='image'
 $('message').textContent=(names[s.active]||'')+'  '+s.message
 if(task==='image'&&active)$('working').textContent=t('正在本机读取，请等待…','Reading locally…')
 if(was!==active)render()
 if(active)return
 if(task==='install'){
  $('outcome').replaceChildren()
  for(const id of s.done){chosen.delete(id);log(names[id]+t(' 已通过样图测试',' passed the image test'),'ok')}
  if(s.message==='cancelled')log(t('已取消。已核验的缓存可复用。','Cancelled. Verified downloads can be reused.'),'ok')
 }
 for(const [id,error]of Object.entries(s.errors)){
  let msg=names[id]+' · '+error
  if(id==='windows')msg+=t('。请在 Windows 语言设置中确认英语 OCR 组件已安装。',' Check the Windows English OCR language feature.')
  if(task==='image')showError(Error(msg));else log(msg,'fail')
 }
 if(task==='image'){
  $('working').textContent=''
  if(s.result){
   $('result').hidden=false;window.learnUI.scan('image',s.result.text);$('reading').textContent=s.result.text;$('original').textContent=s.result.raw
   $('notes').textContent=s.result.review?t('需复核 · ','Check · ')+s.result.warnings.join(', '):t('未触发提醒，请核对原图。','No warning. Compare with the original.')
  }
 }
 task='';render()
}
async function poll(){
 if(closed)return
 try{update(await api('state'))}catch(e){if(!closed)showError(e);return}
 timer=setTimeout(poll,active?600:10000)
}
async function start(where,body){
 clearTimeout(timer);$('error').hidden=true
 $('install').disabled=$('read').disabled=true
 try{
  const s=await api(where,body,where==='image')
  task=where;active=true;update(s);render()
 }catch(e){showError(e);active=false;task='';render()}
 clearTimeout(timer);timer=setTimeout(poll,500)
}
$('language').onclick=()=>{en=!en;render()}
for(const n of ['setup','image','text','learn'])$(n).onclick=()=>view(n)
$('clear').onclick=()=>{chosen.clear();render()}
$('install').onclick=()=>{if(chosen.size&&!active){$('outcome').replaceChildren();start('install',{engines:[...chosen]})}}
$('cancel').onclick=async()=>{try{await api('cancel');$('message').textContent=t('即将停止…','Stopping…')}catch(e){showError(e)}}
$('quit').onclick=async()=>{
 if(active&&!confirm(t('退出后会在当前步骤完成时停止，是否退出？','Stop after this step and exit?')))return
 closed=true;clearTimeout(timer);try{await api('quit')}catch{}
 sessionStorage.removeItem('ocr-key');document.querySelector('main').textContent=t('本机服务已退出。可以关闭这个标签页。','The local service has closed. You can close this tab.');$('quit').disabled=$('language').disabled=true
}
$('example').onclick=()=>{$('input').value='The optional arqument is missing.';window.learnUI.reset('text')}
$('review').onclick=()=>window.learnUI.scan('text',$('input').value)
$('input').oninput=()=>window.learnUI.reset('text')
$('goto').onclick=()=>view('setup')
$('profile').onchange=()=>{$('result').hidden=true;window.learnUI.reset('image')}
let imageURL
$('file').onchange=()=>{
 const f=$('file').files[0];$('result').hidden=true;window.learnUI.reset('image')
 if(imageURL)URL.revokeObjectURL(imageURL)
 $('preview').hidden=true;$('read').disabled=true
 if(!f)return
 if(f.size>20971520||f.type!=='image/png'){showError(Error(t('选择 20 MB 以内的 PNG。','Select a PNG up to 20 MB.')));return}
 $('error').hidden=true;imageURL=URL.createObjectURL(f);$('preview').src=imageURL;$('preview').hidden=false;$('read').disabled=active
}
$('read').onclick=()=>{const f=$('file').files[0];if(f&&!active){$('result').hidden=true;window.learnUI.reset('image');start('image',f)}}
async function init(){
 try{state=await api('state');active=state.busy;if(active)task='install';render();poll()}catch(e){showError(e)}
}
