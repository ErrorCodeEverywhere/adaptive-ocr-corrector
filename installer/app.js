'use strict'
const $=id=>document.getElementById(id)
let key=location.hash.slice(1)||sessionStorage.getItem('ocr-key')
if(key){sessionStorage.setItem('ocr-key',key);history.replaceState(null,'','/')}
let en=!navigator.language.toLowerCase().startsWith('zh'),tab='setup',state,active=false,task='',timer,chosen=new Set(),estimateId=0,closed=false
const reuseOnlyReaders=['native','rapidocr','easyocr','umi']
const names={rapidocr:'RapidOCR',easyocr:'EasyOCR',umi:'Umi-OCR',windows:'Windows OCR',native:'Tesseract',tess:'Tesseract.js',paddle:'PP-OCRv5',glm:'GLM-OCR',qwen:'Qwen3-VL-2B',vl:'PaddleOCR-VL-1.8'}
const messages={
  exit:['退出','Exit'],title:['配置识别引擎','Set up OCR engines'],subtitle:['文字校对已可用。选择需要的图像引擎，安装后即可在本机读图。','Text review is ready. Choose an engine to read images on this computer.'],
  setup:['引擎管理','Engines'],text:['文字校对','Review text'],image:['图片识别','Read image'],choose:['选择引擎','Choose engines'],clear:['清空选择','Clear selection'],
  plan:['安装清单','Installation plan'],install:['安装并验证','Install and verify'],cancel:['取消','Cancel'],foot:['本地运行','Local processing'],
  requirements:['每项显示单独安装的预计下载量。共用依赖只下载一次，安装清单会去重。','Estimates include shared components. The total counts each download once.'],
  help:['安装、隐私与移除','Installation, privacy and removal'],helptext:[
  '安装时只从软件和模型发布方下载文件，识别时无需上传图片。请阅读随包的第三方来源和许可说明。图片经本机回环地址传给本机程序，临时文件在任务结束时清理。\n安装文件留在 local-data。若要移除，先退出程序，再移走对应目录。原有模型不受影响。重新打开 Install.cmd 可继续使用。请勿关闭 Windows 安全保护。','Setup contacts the software and model publishers for selected downloads. See the package guide for sources and licensing. Images stay on this PC. The local service removes temporary input files after each run.\nInstalled files live in local-data. Exit setup before removing this folder. External models are untouched. Reopen Install.cmd to use the app. Keep Windows protection enabled.'],
  sample:['检查英文文本','Review English text'],textnote:['先用示例试试。此模式不下载模型，不保存输入。','Try the sample first. No downloads or saved history.'],input:['输入文字','Input'],reset:['恢复示例','Reset sample'],review:['校对文字','Review text'],suggested:['建议文本','Suggested text'],
  localpng:['读取本机图片','Read an image on this PC'],pngnote:['支持 PNG、JPG、BMP、WebP、TIFF 单帧图片，最大 20 MiB、1,600 万像素。','Single-frame PNG, JPG, BMP, WebP or TIFF up to 20 MiB and 16 million pixels.'],missing:['请先在引擎管理中安装一个引擎。','Install an engine first.'],engine:['识别引擎','OCR engine'],png:['选择图片','Choose an image'],read:['读取图片','Read image'],output:['建议读数','Preview'],raw:['模型原始读数','Raw reading'],
  windows:['系统引擎，适合快速试用。需要英语 OCR 语言包。','Built into Windows. Requires the English OCR language pack.'],
  tess:['传统英文识别。自动准备 Node 与英语数据。','English OCR with a private Node runtime and language data.'],
  paddle:['轻量 CPU 检测和英文识别，单独配置运行库。','Mobile detection and English recognition on CPU.'],
  glm:['适合英文正文。使用本机视觉模型。','Local vision model for English paragraphs.'],
  qwen:['适合对照检查文字与标点。','A second reading for text and punctuation.'],
  vl:['适合文档与多栏排版。使用本机视觉模型。','Local vision model for documents and columns.']
}
const t=(a,b)=>b===undefined?messages[a][en?1:0]:(en?b:a)
Object.assign(messages,{
 fastHeading:['从一张图片开始','Start with an image'],
 fastHint:['使用系统自带的 Windows 英语 OCR。选图后自动验证并识别，无需下载模型。','Use Windows English OCR. Choose an image to verify the reader and read it locally. No OCR model download.'],
 instant:['立即识别图片','Choose and read an image'],
 evidence:['查看校对前的读数','Compare original readings'],
 batchCaution:['已处理表示识别已完成。即使没有提醒，也请核对原图中的数字和编号。','Processed means recognition finished. Check important values and IDs even on pages without warnings.'],
 'check-fields':['有具体字段待核对','Check flagged fields'],
 'technical-preview':['预览采用了分行复读，请核对原图','Review the row-based preview'],
 'technical-unavailable':['字段复读未完成，请核对原图','Field check unavailable. Verify the image.'],
 'empty-reading':['没有读到文字，请查看原图','Empty reading. Check the source image.'],
 'verify-values':['请核对数字、金额或编号','Check values, prices or IDs'],
 'priority-code':['优先核对编号及字段名','Check the ID and its label first'],
 'priority-value':['优先核对数值、符号和单位','Check the number, sign and unit first'],
 'priority-change':['复读改变了字段，请对照原图','A field changed on rereading. Compare it with the image.'],
 'verify-spelling':['有疑似错词，请对照原图','Check possible spelling errors'],
 'verify-views':['不同清晰度下读数不一致','Readings differ at another scale'],
 'zoom-line-preview':['已用三倍复读补全英文行，请对照原图','English lines restored from the 3× reading. Check the image.'],
 'spelling-preview':['已按第二次读数调整拼写','Spelling adjusted using a second reading'],
 'single-region':['单区识别','Single region'],
 'check-region':['请检查文字完整性','Check for missing text'],
 'check-small-text':['小字可能有误','Small print may be inaccurate'],
 'check-identifier':['编号或数值行保留引擎原读数，请逐字核对','Check IDs and values. These lines keep the original OCR reading.'],
 'windows-word-preview':['已对照多次读数','Compared several readings'],
 'check-paddle-views':['读数有差异，请对照原图核对编号、数值和单位','Readings differ. Check IDs, values and units against the image.'],
 'check-paddle-spacing':['请对照原图检查字段名称中的空格','Check the spacing of field names against the image.'],
 'paddle-retry-failed':['复读未完成，已保留原读数','Reread incomplete. Kept the original reading.']
})
const warningLabel=code=>Object.hasOwn(messages,code)?t(code):code==='check-table-order'?
 t('已按行排列表格，请核对数字和列标题','Table reordered by row. Check values against column headings.'):code
// Queue order only. Keep original warnings, confirmations and exports intact.
function paddlePriority(engines,raw,preview,warnings){
 if(engines?.length!==1||engines[0]!=='paddle')return ''
 if(warnings?.includes('paddle-retry-failed'))return 'paddle-retry-failed'
 if(!preview||preview.length>1000)return ''
 const lines=preview.split(/\r?\n/)
 if(lines.length<2||lines.length>10||!lines.some(x=>/[A-Za-z0-9][- ]\d{2,}/.test(x)))return ''
 const ids=lines.filter(x=>/\b(?:id|ref|serial|code|asset|batch|lot|tag|sku)\s*:/i.test(x))
 const code=ids.length===1&&/:\s*([A-Z]{2,10})-\d{2,12}\s*$/.exec(ids[0])
 if(!code||/[IO]|(.)\1/.test(code[1]))return 'priority-code'
 const amounts=lines.filter(x=>/^[a-zA-Z][a-zA-Z ]{1,32}:\s*[+−-]?\d+[.,]\d+\s+(?:[munµkMG]?(?:Hz|V|A|W|m|s|g|Pa|N)|bar|dB|°[CF]|K|%|Ω|m\/s)\s*$/.test(x))
 if(amounts.length!==1)return 'priority-value'
 const source=(raw||'').split(/\r?\n/)
 if(!source.includes(ids[0])||!source.includes(amounts[0]))return 'priority-change'
 return ''
}
function displayWarnings(warnings,priority){
 const flags=warnings.filter(w=>w!=='single-region')
 if(!priority)return flags
 return [priority,...flags.filter(w=>w!==priority&&w!=='verify-values'&&w!=='check-paddle-views')]
}
const size=n=>n>=1e9?(n/1e9).toFixed(2)+' GB':Math.ceil(n/1e6)+' MB'
Object.assign(messages,{
 loadOutput:['导入已有 OCR 结果','Import an OCR export'],
 exportHint:['读取 UTF-8 的 TXT、JSON 或 Tesseract TSV 文件。最多 2 MiB，提取文字不超过 12,000 字符。','UTF-8 TXT, JSON or Tesseract TSV. Up to 2 MiB and 12,000 extracted characters.'],
 fieldPath:['JSON 文字字段（可选）','JSON text field (optional)'],loadText:['载入文字','Load text'],
 prepare:['图像预处理','Prepare image'],prepareIntro:['只处理图片，不调用 OCR。导出的 PNG 可以交给你自己的识别工具。','Prepare an image for your own tool without starting an OCR engine.'],
 prepareTitle:['导出处理后的图片','Export a prepared image'],prepareLimit:['单帧 PNG、JPG、BMP、WebP 或 TIFF，最多 20 MiB、1,600 万像素','Single-frame PNG, JPG, BMP, WebP or TIFF up to 20 MiB and 16 million pixels'],
 prepareMode:['处理方式','Processing'],prepareAuto:['自动 · 根据文字大小和边缘留白选择','Auto · based on text height and margins'],
 prepareWindows:['Windows OCR · 原有单块英文处理','Windows OCR · original English block mode'],
 prepareSmall:['小字增强 · 英文截图，按笔画选择倍率','Small text · adapt to English screen text'],
 smallText:['小字增强 · 默认只读一次，限固定 Windows OCR 单图','Small text · one pass by default, single image with fixed Windows OCR'],
 verifyIds:['编号对照 · 最多加读一次，读数不同时保留 b21 全文供核对','Compare IDs · up to one extra pass. Keep b21 text if readings differ.'],
 priorText:['b21 读数（保留）','b21 reading (kept)'],
 newText:['新读数（仅供对照）','New reading (comparison only)'],
 'check-id-conflict':['读数不同，请对照原图','Readings differ. Check the original.'],
 prepareEnlarge:['放大两倍并加白边','Enlarge 2× with a white border'],preparePad:['只加白边','Add a white border'],prepareDirect:['原尺寸 · 透明背景转白色','Original size · composite on white'],
 applyPrepare:['预处理','Prepare image'],sourceImage:['原图','Original'],preparedImage:['处理后','Prepared'],savePrepared:['保存 PNG','Save PNG'],
 native:['沿用本机原生程序和语言数据，不安装 Tesseract.js。','Uses the existing executable and language data without installing Tesseract.js.'],
 rapidocr:['使用已有 Python 环境和本地 ONNX 模型。','Reuse an existing Python environment and local ONNX models.'],
 easyocr:['使用已有的 EasyOCR 和本地权重，关闭自动下载。','Use installed EasyOCR weights with downloads disabled.'],
 umi:['使用正在运行的本机 Umi-OCR 服务。','Use a running local Umi-OCR service.'],
 localReaders:['其他 Python 环境与 Umi-OCR 端口','Other Python environments and Umi-OCR ports'],
 localNotice:['只连接本机 127.0.0.1。请先启动你信任的 Umi-OCR 并开启 HTTP 服务，确认它使用本地模型。验证会发送内置样图。','Only 127.0.0.1 is supported. Start a trusted Umi-OCR instance with HTTP enabled and local models selected. Verification sends a sample image.'],
 umiPort:['Umi-OCR 本机端口','Umi-OCR local port'],connectUmi:['验证并固定使用','Verify and use only'],
 pythonHint:['未列出 Python 引擎时，请在原环境中启动 Install.cmd，或使用 --reuse-from 指定环境目录。核对解释器、软件包和模型来源后再使用。','If a Python reader is missing, start Install.cmd from its environment or pass the environment directory with --reuse-from. Verify the interpreter, package and model locations before use.'],
 rescan:['重新检测','Scan again'],
 quickText:['直接校对文字','Review existing text'],quickTextHint:['粘贴文字或导入文件，无需安装 OCR。','Paste or import OCR output. No reader needed.'],
 quickPrepareHint:['仅文字安装请先运行 Add-Image-Tools.cmd。','Text-only install? Run Add-Image-Tools.cmd first.'],
 quickAuto:['帮我选择引擎','Help me choose'],quickAutoHint:['先看本机建议和下载量，再决定。','Check suggested readers and download size first.'],
 moreSetup:['选择其他引擎或调整自动模式','Other readers and automatic mode'],
 setup:['设置','Settings'],title:['选择读图方式','Choose how to read images'],
 subtitle:['保存一次，以后直接选图、拖入或粘贴截图。随时可以在这里更改。','Save once, then choose, drop or paste an image. You can change these settings anytime.'],
 mode:['读图方式','Reading mode'],skip:['已有识别结果？直接校对文字','Have OCR text? Review it now'],
 fixed:['固定引擎','Fixed reader'],fixedHelp:['优先复用现有 OCR，始终使用你指定的引擎。','Reuse your existing OCR and stay with the reader you choose.'],
 auto:['智能自动','Automatic'],autoHelp:['按图片内容选择引擎，只使用下方允许的组合。','Choose a reader for each region from the set you allow below.'],
 autoRead:['选图、拖入或粘贴图片 后立即识别','Read immediately when I choose, drop or paste an image'],
 light:['轻量','Light'],balanced:['常规文档','Everyday documents'],vision:['本地视觉模型','Local vision'],
 compareDirect:['下次对照原图与预处理效果（当前引擎额外读取两次）','Compare original and prepared images on the next read (two extra passes with this reader)'],
 change:['更改设置','Change settings'],drop:['拖入或粘贴图片，也可以点击这里选图','Drop or paste an image, or click here to choose one'],
 missing:['请先在设置中配置图像引擎。','Choose an image reader in Settings first.'],
 textnote:['可粘贴任意 OCR 输出的英文文字，离线校对并学习，无需下载引擎。','Paste English text from any OCR tool. Review and learning work offline without an image engine.'],
 plan:['确认设置','Confirm settings'],requirements:['只下载你确认的组件。识别时不会安装新引擎，已验证的文件会复用。','Setup downloads only the components you confirm. Reading an image never installs an engine. Verified components are reused.']
})
const bundles={light:['windows','tess'],balanced:['windows','tess','paddle'],vision:['windows','glm','qwen']}
let mode='auto',autoRead=true,file=null,imageURL=null,submitting=false
function available(){
 return [...new Set([...state.reusable,...Object.keys(state.detected)])]
}
function existingPlan(){
 const availableKeys=available()
 if(state.previous&&state.previous.engines.every(k=>availableKeys.includes(k)))return state.previous
 const first=availableKeys.includes('native')?'native':availableKeys[0]
 return first?{mode:'fixed',engines:[first],autoRead:true}:null
}
function resetDraft(){
 const saved=state.settings||existingPlan()
 mode=saved?.mode||'auto'
 autoRead=saved?.autoRead??true
 chosen=new Set(saved?.engines||bundles[state.recommended])
 $('advanced').open=mode==='fixed'||!!saved
 $('moreSetup').open=!!state.settings||!available().length
}
function showDetected(){
 const keys=available()
 $('firstUse').hidden=!!state.settings
 $('fastStart').hidden=!keys.includes('windows')||state.sizes.windows!==0
 $('instant').disabled=active||submitting
 for(const id of ['skip','quickPrepare','quickAuto'])$(id).disabled=active||submitting
 const preferred=existingPlan()
 $('rescan').disabled=active||submitting
 $('foundTitle').textContent=keys.length?t('使用现有 OCR','Use existing OCR'):t('未检测到可复用的引擎','No compatible reader found')
 $('foundHint').textContent=keys.length
  ?t('选择后才运行对应的本机程序或连接本机服务。请先核对来源。验证失败时不会下载替代品。','Check the source before running an installed reader or connecting to a local service. Verification never downloads replacements.')
  :t('可以先校对已有文字，或在下方选择需要的引擎。','You can still review existing text or choose a reader below.')
 $('foundList').replaceChildren()
 $('connectUmi').disabled=$('umiPort').disabled=active||submitting
 const missing=state.incomplete||[]
 $('incompleteReaders').hidden=!missing.length
 $('incompleteReaders').textContent=missing.map(k=>names[k]).join(' / ')+t(' · 找到软件包，但缺少兼容的本地依赖或模型。未下载。',' · Package found, but compatible dependencies or weights are missing. Nothing downloaded.')
 if(state.detected.umi?.port&&!$('umiPort').dataset.edited)$('umiPort').value=state.detected.umi.port
 for(const id of keys){
  const row=document.createElement('div'),title=document.createElement('b'),path=document.createElement('small')
  row.className='foundRow';title.textContent=names[id]
  const source=state.detected[id],options=state.alternatives?.[id]||[]
  const describe=v=>[v?.path,v?.library,id==='tess'?null:v?.models,v?.files?.rec,v?.languages?.join('+'),v?.location].filter(Boolean).join(' · ')
  path.textContent=!source?t('本机已验证','Verified in this installation'):describe(source)
  let picker=null
  if(options.length&&['rapidocr','easyocr'].includes(id)){
   const match=options.findIndex(v=>describe(v)===describe(source))
   if(options.length>1||match===-1){
    picker=document.createElement('select')
    picker.setAttribute('aria-label',names[id]+t(' 来源',' source'))
    if(match<0)picker.add(new Option(t('已保存的来源','Saved source'),'-1'))
    options.forEach((v,i)=>picker.add(new Option((i+1)+' · '+v.package+' · '+v.files.rec+' · '+v.path,String(i))))
    picker.value=String(match)
    const detail=document.createElement('span')
    picker.onchange=()=>{detail.textContent=describe(options[Number(picker.value)]||source)}
    picker.onchange();path.replaceChildren(picker,detail)
   }
  }
  const use=document.createElement('button')
  use.type='button';use.className='useExisting';use.id='use-'+id
  use.textContent=t('固定使用','Use only')
  use.setAttribute('aria-label',use.textContent+' '+names[id])
  use.disabled=active||submitting
  use.onclick=()=>{
   if(active||submitting)return
   $('outcome').replaceChildren();$('result').hidden=true
   start('configure',{mode:'fixed',engines:[id],autoRead,reuseOnly:true,...(picker&&Number(picker.value)>=0?{option:Number(picker.value)}:{})})
  }
  row.append(title,path,use);$('foundList').append(row)
 }
 $('reuse').hidden=!state.previous||!preferred||!!state.settings||mode!==preferred.mode||chosen.size!==preferred.engines.length||!preferred.engines.every(k=>chosen.has(k))
 $('reuse').disabled=active||submitting
 if(preferred)$('reuse').textContent=t('沿用上次设置 · ','Use previous settings · ')+preferred.engines.map(k=>names[k]).join(' + ')
}
$('umiPort').oninput=()=>{$('umiPort').dataset.edited='1'}
$('connectUmi').onclick=()=>{
 if(active||submitting||!$('umiPort').reportValidity())return
 $('outcome').replaceChildren();$('result').hidden=true
 start('configure',{mode:'fixed',engines:['umi'],autoRead,reuseOnly:true,port:Number($('umiPort').value)})
}
const comparable=['windows','native','tess','paddle','rapidocr','easyocr','umi']
function profile(){
 return state.settings?.mode==='auto'?'auto':state.settings?.engines[0]
}
function fieldPanel(evidence,image,getEditor,commit,blocked=()=>false){
 const fields=evidence?.fields
 if(!fields?.length)return null
 const el=(tag,value,cls)=>{
  const n=document.createElement(tag)
  if(value!=null)n.textContent=value
  if(cls)n.className=cls
  return n
 }
 const labels={identifier:t('编号','ID'),label:t('行标','Row label'),unit:t('单位','Unit'),number:t('数值','Value')}
 const reasons={
  disagreement:t('读数冲突','Disagreement'),sign:t('正负号','Sign'),decimal:t('小数点或分隔符','Decimal or separator'),
  unit:t('单位或大小写','Unit or case'),digits:t('数字不同','Digits'),exponent:t('指数','Exponent'),
  'single-read':t('仅一次读数','Single reading'),alignment:t('行列无法确认','Uncertain alignment'),
  incomplete:t('部分读数缺失','Incomplete evidence'),format:t('格式异常','Unexpected format'),
  missing:t('缺失','Missing'),preview:t('预览有改动','Preview changed')
 }
 const panel=el('details',null,'fieldPanel'),heading=el('summary')
 panel.append(heading,el('p',t('选择字段查看原图和复读证据。星号表示待核。核对单项不会确认整页，未标记的内容也可能有错。','Select a field for its source and readings. A star marks a review request. Check the rest of the page separately.')))
 const list=el('div',null,'fieldList'),body=el('div',null,'fieldBody')
 panel.append(list,body)
 function render(){
  const pending=fields.filter(f=>f.review_required&&!f.confirmed)
  heading.textContent=t('字段复核','Field review')+' · '+pending.length+' / '+fields.length+t(' 项待核',' to check')
  list.replaceChildren()
  for(const f of fields){
   const b=el('button',(f.confirmed?'✓ ':f.review_required?'* ':'')+t('行','R')+f.row+' · '+(f.reviewed_value||f.text||'?'),f.confirmed?'confirmed':f.review_required?'risk':'')
   b.type='button'
   b.title=f.label+' '+labels[f.kind]
   b.onclick=()=>open(f)
   list.append(b)
  }
 }
 function open(f){
  body.replaceChildren()
  const title=el('b',t('行 ','Row ')+f.row+' · '+(f.column?t('列 ','Column ')+f.column:t('行标','Row label'))+' · '+labels[f.kind]+'  '+f.label)
  body.append(title)
  const canvas=el('canvas')
  function draw(){
   if(!image?.naturalWidth||image.hidden)return
   const [l,y,r,d]=f.box,x=Math.max(0,l-5),top=Math.max(0,y-4)
   const w=Math.min(image.naturalWidth,r+5)-x,h=Math.min(image.naturalHeight,d+4)-top
   if(w<=0||h<=0)return
   const scale=Math.min(4,1200/w,220/h)
   canvas.width=Math.max(1,Math.round(w*scale));canvas.height=Math.max(1,Math.round(h*scale))
   canvas.getContext('2d').drawImage(image,x,top,w,h,0,0,canvas.width,canvas.height)
   canvas.hidden=false
  }
  canvas.hidden=true
  body.append(canvas)
  if(image?.complete)draw()
  else image?.addEventListener('load',draw,{once:true})
  body.append(el('p',t('识别值　','Reading  ')+(f.text||'[?]')+(f.alternatives.length?t('　其他读数　','  Other readings  ')+f.alternatives.join(' / '):'')))
  if(f.reasons.length)body.append(el('p',f.reasons.map(c=>reasons[c]||c).join(' · '),'fieldReason'))
  for(const text of f.observations||[])body.append(el('div',text,'fieldObs'))
  const buttons=el('div',null,'barActions')
  const edit=el('button',t('定位并修改','Find in text'))
  edit.type='button'
  edit.onclick=()=>{
   if(blocked())return
   const area=getEditor()
   if(!area)return
   const needle=f.text||'[?]',lines=area.value.split('\n')
   const n=lines[f.row-1]||''
   let pos=-1
   if(n.includes('\t')&&f.column){
    const cells=n.split('\t'),first=f.label&&cells[0]===f.label?1:0,col=f.column-1+first
    if(cells[col]===needle)pos=cells.slice(0,col).join('\t').length+Number(col>0)
   }else if(n.indexOf(needle)===n.lastIndexOf(needle))pos=n.indexOf(needle)
   if(pos>=0)pos+=lines.slice(0,f.row-1).reduce((sum,line)=>sum+line.length+1,0)
   else if(area.value.indexOf(needle)===area.value.lastIndexOf(needle))pos=area.value.indexOf(needle)
   area.focus()
   if(pos>=0)area.setSelectionRange(pos,pos+needle.length)
   else alert(t('未找到唯一位置，请对照原图手动修改。','No unique match. Check the source before editing.'))
  }
  const checked=el('button',f.confirmed?t('撤销单项确认','Undo field check'):t('已核对此值','Confirm this reading'))
  checked.type='button'
  checked.disabled=!f.text&&!f.confirmed
  checked.onclick=async()=>{
   if(blocked())return
   if(!f.confirmed&&!confirm(t('确认原图与此值一致？此操作不改正文，不写入词库。','Does this match the image? This does not edit text or train the project.')+'\n'+f.text))return
   const state={...f,confirmed:!f.confirmed}
   if(state.confirmed)state.reviewed_value=f.text
   else delete state.reviewed_value
   await commit(f,state)
   render();open(f)
  }
  buttons.append(edit,checked);body.append(buttons)
 }
 render()
 return panel
}

function showReadings(root,evidence,raw){
 root.replaceChildren()
 if(!evidence)return
 const labels={page:t('页面初读','Initial page'),zoom3:t('三倍放大','3× view'),zoom4:t('四倍放大','4× view')}
 for(const view of evidence.views){
  if(view.source==='page'&&view.text===raw)continue
  const title=document.createElement('h3')
  title.textContent=labels[view.source]
  root.append(title)
  if(view.text===raw){
   const same=document.createElement('p')
   same.textContent=t('与原始读数相同','Same as original reading')
   root.append(same)
  }else{
   const value=document.createElement('pre')
   value.textContent=view.text||t('没有读到文字','No text detected')
   root.append(value)
  }
 }
}
function showError(e){$('error').textContent=e.message||String(e);$('error').hidden=false}
const inFlight=new Set()
function api(path,payload={},image=false){
 if(closed&&path!=='quit')return Promise.reject(Error(t('服务正在退出','Closing local service')))
 const request=sendAPI(path,payload,image)
 inFlight.add(request)
 const done=()=>inFlight.delete(request)
 request.then(done,done)
 return request
}
async function sendAPI(path,payload,image){
 const headers={'X-Setup':key,'Content-Type':image?(payload.type||'application/octet-stream'):'application/json'}
 if(image)headers['X-Engine']=profile()
 if(image&&profile()==='windows'&&$('smallText').checked)headers['X-Small-Text']=$('verifyIds').checked?'verify':'1'
 if(image&&comparable.includes(profile()))headers['X-Project']=encodeURIComponent(window.learnUI.project())
 if(image&&comparable.includes(profile())&&$('compareDirect').checked){
  headers['X-Compare-Direct']='1';$('compareDirect').checked=false
 }
 const res=await fetch('/'+path,{method:'POST',headers,body:image?payload:JSON.stringify(payload),credentials:'omit'})
 const json=await res.json()
 if(!res.ok)throw Error(json.error||'Local setup unavailable')
 return json
}
function view(where){
 tab=where
 for(const [name,id]of [['setup','manage'],['prepare','preparation'],['text','prose'],['image','pictures'],['batch','batches'],['learn','library']]){
  $(id).hidden=where!==name;$(name).classList.toggle('current',where===name);$(name).setAttribute('aria-pressed',where===name)
 }
 document.querySelector('h1').textContent=where==='setup'?t('title'):t(where)
 document.querySelector('.intro p').textContent=where==='setup'?t('subtitle'):t(where+'Intro')
 $('projectBar').hidden=where==='setup'||where==='prepare'
 if($('projectBar').hidden)$('projectForm').hidden=true
 if(window.learnUI)window.learnUI.changed(where)
 if(window.batchUI&&where==="batch")window.batchUI.refresh()
 else window.batchUI?.recoveryControls()
}
async function estimate(){
 const seq=++estimateId,keys=[...chosen]
 const missing=keys.filter(k=>!state.reusable.includes(k))
 $('install').disabled=true
 $('install').textContent=missing.length?(missing.every(k=>state.detected[k])?t('验证并复用','Verify and reuse'):t('保存并安装','Save and install')):t('保存设置','Save settings')
 $('clear').disabled=active||!keys.length
 $('selected').textContent=keys.map(k=>names[k]).join(' · ')||t('尚未选择引擎','No engine selected')
 $('amount').textContent='…'
 try{
  const obj=await api('estimate',{engines:keys})
  if(seq!==estimateId)return
  $('amount').textContent=obj.bytes?t('预计下载 ','Estimated download ')+size(obj.bytes):t('无需下载','No download')
  $('install').disabled=active||submitting||!keys.length
 }catch(e){if(!closed&&seq===estimateId)showError(e)}
}
function card(id,title,detail,radio,checked,action,info){
 const item=document.createElement('label'),line=document.createElement('div'),b=document.createElement('b')
 const input=document.createElement('input'),desc=document.createElement('span')
 item.className='card';line.className='line';b.textContent=title
 input.type=radio?'radio':'checkbox';input.name=radio||id;input.id=id;input.checked=checked
 input.disabled=active||submitting;input.onchange=()=>action(input.checked)
 desc.textContent=detail;line.append(b,input);item.append(line,desc)
 if(info){const small=document.createElement('small');small.textContent=info;item.append(small)}
 return item
}
function render(){
 document.documentElement.lang=en?'en':'zh-CN'
 $('language').textContent=en?'简体中文':'English'
 for(const node of document.querySelectorAll('[data-i]'))node.textContent=t(node.dataset.i)
 view(tab)
 if(!state)return
 $('version').textContent='v'+state.version
 showDetected()
 document.title='Adaptive OCR Corrector '+$('version').textContent
 $('status').textContent=state.ok?t('文字自检通过','Text check passed'):t('文字自检失败','Text check failed')
 if(state.lowResource)$('status').textContent+=t(' · 低资源模式',' · Low resource mode')
 $('free').textContent=t('剩余 ','Free ')+size(state.free)
 $('path').textContent=state.storage
 $('scope').textContent=t('已安装的其他引擎和学习记录将保留。只使用本次保存的选择。','Other installed readers and learning records are kept. Only the saved selection is used.')
 const fixed=mode==='fixed'
 for(const id of ['fixed','auto','autoRead'])$(id).disabled=active||submitting
 $('fixed').checked=fixed;$('auto').checked=!fixed;$('autoRead').checked=autoRead
 $('choice').textContent=fixed?t('选择一个引擎','Choose one reader'):t('选择安装组合','Choose a reader set')
 $('presets').hidden=fixed
 $('presets').replaceChildren()
 for(const [id,keys] of Object.entries(bundles)){
  const checked=chosen.size===keys.length&&keys.every(k=>chosen.has(k))
  $('presets').append(card('bundle-'+id,t(id),keys.map(k=>names[k]).join(' + '),'bundle',checked,
    ()=>{chosen=new Set(keys);render()},state.recommended===id?t('本机建议','Suggested for this PC'):''))
 }
 $('custom').textContent=fixed?t('支持的引擎','Supported readers'):t('自定义允许使用的引擎','Customize allowed readers')
 $('cards').replaceChildren()
 for(const [id,name] of Object.entries(names)){
  if(reuseOnlyReaders.includes(id)&&!state.detected[id]&&!chosen.has(id))continue
  const info=state.reusable.includes(id)?t('已验证 · 可复用','Verified · reusable'):state.detected[id]?t('已检测到 · 原地复用','Detected · reuse in place'):reuseOnlyReaders.includes(id)?t('未找到，请重新检测','Not found. Scan again.'):(state.sizes[id]?t('约 ','About ')+size(state.sizes[id]):t('文件已缓存','Files cached'))
  $('cards').append(card('pick-'+id,name,t(id),fixed?'single':null,chosen.has(id),checked=>{
   if(fixed)chosen.clear()
   if(checked)chosen.add(id);else chosen.delete(id)
   render()
  },info))
 }
 const ready=state.ready.length>0
 $('profile').textContent=profile()==='auto'?t('智能自动 · ','Auto · ')+state.ready.map(k=>names[k]).join(' / '):names[profile()]||''
 $('reader').hidden=!ready;$('missing').hidden=$('goto').hidden=ready
 $('smallTextOption').hidden=profile()!=='windows'
 if($('smallTextOption').hidden)$('smallText').checked=false
 $('smallText').disabled=active||submitting
 $('verifyIdsOption').hidden=!$('smallText').checked
 if($('verifyIdsOption').hidden)$('verifyIds').checked=false
 $('verifyIds').disabled=active||submitting
 $('compareOption').hidden=!comparable.includes(profile())||$('smallText').checked
 if($('compareOption').hidden)$('compareDirect').checked=false
 $('compareDirect').disabled=active||submitting
 $('read').disabled=active||submitting||!file
 $('file').disabled=$('drop').disabled=active||submitting
 $('read').hidden=!!state.settings?.autoRead&&(!file||active||!$('result').hidden)
 estimate()
}
function log(text,cls){
 const n=document.createElement('div');n.textContent=text;n.className=cls;$('outcome').append(n)
}
function update(s){
 if(s.batch||window.batchUI?.busy())return
 const was=active
 state=s;active=s.busy
 if(!was&&!active&&!task)return
 $('job').hidden=!active||task==='image'
 if(!active&&s.settings)$('moreSetup').open=true
 $('message').textContent=(names[s.active]||'')+'  '+s.message
 if(task==='image'&&active)$('working').textContent=t('正在本机读取，请等待…','Reading locally…')
 if(active){if(!was){render();if(task==='configure')$('job').scrollIntoView({block:'nearest'})}return}
 if(task==='configure'){
  resetDraft()
  for(const id of s.done)log(names[id]+t(' 已通过样图测试',' passed the image test'),'ok')
  if(s.message==='cancelled')log(t('已取消，可重新保存设置以重试。','Cancelled. Save again to retry.'),'ok')
  else if(!Object.keys(s.errors).length&&s.ready.length)tab='image'
  else if(s.ready.length)log(t('其他已验证引擎可在图片识别中使用。','Other verified readers are available in Read image.'),'ok')
 }
 for(const [id,error]of Object.entries(s.errors)){
  let msg=(names[id]||t('auto'))+' · '+error
  if(id==='umi')msg+=t('。请确认 Umi-OCR 正在运行，并检查全局设置中的 HTTP 服务和端口。',' Check that Umi-OCR is running and verify HTTP and port settings.')
  if(id==='rapidocr'||id==='easyocr')msg+=t('。请检查原 Python 环境、依赖与本地模型，再重新检测。未下载模型。',' Check the Python environment, dependencies and model files, then scan again. No OCR model downloaded.')
  if(id==='windows'&&task!=='image')msg+=t('。请确认已安装 Windows 英语 OCR 组件。',' Check the Windows English OCR language feature.')
  if(task==='image')showError(Error(msg));else log(msg,'fail')
 }
 if(task==='image'){
  $('working').textContent=''
  if(s.result){
   $('result').hidden=false
   $('reading').textContent=s.result.text
   const comparison=s.result.id_comparison
   $('idCheck').hidden=!comparison
   $('idDiff').hidden=!comparison||comparison.matches
   $('idBefore').textContent=comparison?.baseline||''
   $('idAfter').textContent=comparison?.candidate||''
   $('idStatus').textContent=!comparison?'':comparison.matches?
     (comparison.calls===1?t('两种处理的像素相同，仅识别一次。','Same pixels. Read once.'):t('两次读数相同，编号仍需核对。','Both readings match. Verify the ID.')):
     t('保留 b21 全文。请看原图，再决定是否手动修改。','Kept the full b21 reading. Check the image before editing.')
   $('original').textContent=s.result.raw
   showReadings($('readViews'),s.result.review_evidence,s.result.raw)
   const displayed=s.result
   window.learnUI.scan('image',displayed.text,new Map(),displayed).then(()=>{
    if(tab==='image'&&!$('result').hidden&&state.result===displayed){
     const copy=$('imageReview').querySelector('button.primary')
     if(copy&&copy.getBoundingClientRect().bottom>innerHeight)copy.scrollIntoView({block:'center'})
    }
   })
   const used=(s.result.used||[]).map(k=>names[k]||k).join(', ')
   const alerts=displayWarnings(s.result.warnings,paddlePriority(s.result.used,s.result.raw,s.result.text,s.result.warnings))
   $('notes').classList.toggle('needsCheck',s.result.review)
   $('notes').textContent=(used?used+' · ':'')+(s.result.review?t('需复核','Review needed')+(alerts.length?' · '+alerts.map(warningLabel).join(' · '):''):t('未触发提醒，重要内容仍需核对。','No warning. Still check important details.'))
   if(s.result.small_text){
    const {scale,horizontal_scale:sx}=s.result
    if(scale===1)$('notes').textContent+=t(' · 小字增强未放大，建议框选文字区域',' · No enlargement. Try a tighter crop.')
    else if(sx&&sx!==scale)$('notes').textContent+=t(' · 小字增强 宽 ×'+sx+' 高 ×'+scale,' · Small text W ×'+sx+' H ×'+scale)
    else $('notes').textContent+=t(' · 小字增强 ×',' · Small text ×')+scale
    if(s.result.small_text==='small-text-jpeg')$('notes').textContent+=t(' · 压缩图修复，请核对标点与数字',' · Compression recovery. Verify punctuation and numbers.')
   }
   if(s.result.warnings.includes('windows-word-preview')&&!alerts.includes('check-small-text')){
    $('notes').textContent+=t('。Windows OCR 已对照多种清晰度的读数。请按原图核对补出的词、编号和符号。',' Windows OCR compared several views. Verify recovered words, IDs and symbols against the image.')
   }
  }
 }
 if(task==='configure'&&Object.keys(s.errors).length)$('outcome').scrollIntoView({block:'nearest'})
 const next=task==='configure'&&tab==='image'&&profile()==='windows'&&s.ready.includes('windows')?pendingImage:null
 if(task==='configure')pendingImage=null
 task='';render()
 if(next)queueMicrotask(()=>pick(next))
}
async function poll(){
 if(closed)return
 try{update(await api('state'))}catch(e){if(!closed)showError(e);return}
 timer=setTimeout(poll,active?(task==='image'&&profile()==='windows'?80:300):60000)
}
async function start(where,body){
 if(active||submitting)return
 clearTimeout(timer);$('error').hidden=true;submitting=true
 $('install').disabled=$('read').disabled=$('file').disabled=true
 try{
  const s=await api(where,body,where==='image')
  task=where;submitting=false;update(s)
 }catch(e){pendingImage=null;showError(e);submitting=false;active=false;task='';render()}
 clearTimeout(timer);timer=setTimeout(poll,active?(task==='image'&&profile()==='windows'?80:200):60000)
}
$('language').onclick=()=>{en=!en;render()}
for(const n of ['setup','image','prepare','text','batch','learn'])$(n).onclick=()=>view(n)
let pendingImage=null
$('instant').onclick=()=>$('firstImage').click()
$('firstImage').onchange=()=>{
 const selected=$('firstImage').files[0];$('firstImage').value=''
 if(!selected||active||submitting||!validImage(selected))return
 pendingImage=selected
 $('outcome').replaceChildren()
 start('configure',{mode:'fixed',engines:['windows'],autoRead:true,reuseOnly:true})
}
$('skip').onclick=()=>view('text')
$('quickPrepare').onclick=()=>view('prepare')
$('quickAuto').onclick=()=>{
 if(active||submitting)return
 $('moreSetup').open=true
 mode='auto';chosen=new Set(bundles[state.recommended]);$('advanced').open=false
 render();$('moreSetup').scrollIntoView({block:'start'});$('auto').focus()
}
$('clear').onclick=()=>{chosen.clear();$('advanced').open=true;render()}
for(const id of ['fixed','auto'])$(id).onchange=()=>{
 mode=id
 if(state.settings?.mode===mode)chosen=new Set(state.settings.engines)
 else chosen=new Set(mode==='fixed'?[state.ready[0]||available()[0]||'windows']:available().length?available():bundles[state.recommended])
 $('advanced').open=mode==='fixed'
 render()
}
$('autoRead').onchange=()=>{autoRead=$('autoRead').checked}
$('install').onclick=()=>{
 if(active||submitting||!chosen.size)return
 $('outcome').replaceChildren()
 $('result').hidden=true
 start('configure',{mode,engines:[...chosen],autoRead,reuseOnly:[...chosen].every(k=>available().includes(k))})
}
$('reuse').onclick=()=>{
 const plan=existingPlan()
 if(!plan||active||submitting)return
 $('outcome').replaceChildren()
 start('configure',{...plan,autoRead,reuseOnly:true})
}
$('rescan').onclick=async()=>{
 if(active||submitting)return
 $('rescan').disabled=true
 try{state=await api('rescan');resetDraft();render()}catch(e){showError(e)}
 finally{$('rescan').disabled=false}
}
$('cancel').onclick=async()=>{try{await api('cancel');$('message').textContent=t('即将停止…','Stopping…')}catch(e){showError(e)}}
$('quit').onclick=async()=>{
 if(closed)return
 const warning=window.batchUI?.autosaving()?t('退出将停止处理。可以恢复已自动保存的页面，未确认的编辑会丢失。是否退出？','Exit and stop processing? Saved pages can be recovered. Unconfirmed edits will be lost.'):
  t('退出将停止处理，未导出的结果会丢失。是否退出？','Exit and discard unsaved results?')
 if((active||window.batchUI?.hasWork())&&!confirm(warning))return
 closed=true;clearTimeout(timer)
 await Promise.allSettled([...inFlight])
 try{await api('quit')}catch{}
 sessionStorage.removeItem('ocr-key');document.querySelector('main').textContent=t('本机服务已退出。可以关闭这个标签页。','The local service has closed. You can close this tab.');$('quit').disabled=$('language').disabled=true
}
let importRevision=0
function clearImport(){
 importRevision++
 $('loaded').textContent=''
 window.learnUI.reset('text')
}
$('loadText').onclick=async()=>{
 const source=$('ocrExport').files[0]
 if(!source)return
 const format={json:'json',tsv:'tsv',txt:'text'}[source.name.split('.').pop().toLowerCase()]
 if(!format||!source.size||source.size>2097152){showError(Error(t('exportHint')));return}
 const revision=++importRevision,original=$('input').value
 const textPath=format==='json'?$('fieldPath').value.trim():null
 $('loadText').disabled=true;$('error').hidden=true
 try{
  const content=new TextDecoder('utf-8',{fatal:true}).decode(await source.arrayBuffer())
  const out=await api('import-ocr',{format,content,textPath:textPath||null})
  if(closed||revision!==importRevision||original!==$('input').value||source!==$('ocrExport').files[0])return
  if(original.trim()&&original!==$('input').defaultValue&&!confirm(t('用导入的文字替换当前输入？','Replace the current input with the imported text?')))return
  clearImport()
  $('input').value=out.text
  $('loaded').textContent=source.name+' · '+out.lines+t(' 行',' lines')+
    (out.review?t(' · 原始结果需复核',' · Check the original reading'):'')+
    (out.warnings.length?' · '+out.warnings.join(', '):'')
  $('input').focus()
 }catch(e){if(!closed)showError(e)}
 finally{if(!closed)$('loadText').disabled=!$('ocrExport').files.length}
}
$('ocrExport').onchange=()=>{
 const f=$('ocrExport').files[0]
 $('loadText').disabled=!f
 $('jsonOptions').hidden=!f||!f.name.toLowerCase().endsWith('.json')
}
$('example').onclick=()=>{$('input').value=$('input').defaultValue;clearImport()}
$('review').onclick=()=>window.learnUI.scan('text',$('input').value)
$('input').oninput=clearImport
$('goto').onclick=$('change').onclick=()=>{resetDraft();tab='setup';render()}
$('verifyIds').onchange=()=>{if(file&&!active&&!submitting)readImage()}
$('smallText').onchange=()=>{
 $('verifyIdsOption').hidden=!$('smallText').checked
 if(!$('smallText').checked)$('verifyIds').checked=false
 $('compareDirect').checked=false
 $('compareOption').hidden=$('smallText').checked||!comparable.includes(profile())
 if(file&&!active&&!submitting)readImage()
}
function readImage(){
 if(!file||active||submitting)return
 $('result').hidden=true;$('evidence').open=false;window.learnUI.reset('image')
 start('image',file)
}
function validImage(f){
 if(f.size>0&&f.size<=20971520&&(/^(image\/(png|jpeg|bmp|x-ms-bmp|webp|tiff))$/i.test(f.type)||
    ((!f.type||f.type==='application/octet-stream')&&/\.(png|jpe?g|bmp|webp|tiff?)$/i.test(f.name))))return true
 showError(Error(t('请选择 20 MiB 以内的单帧 PNG、JPG、BMP、WebP 或 TIFF 图片。','Choose a single-frame PNG, JPG, BMP, WebP or TIFF up to 20 MiB.')))
 return false
}
function pick(f){
 if(!f||active||submitting||!state.ready.length)return
 $('result').hidden=true;$('evidence').open=false;window.learnUI.reset('image')
 if(imageURL)URL.revokeObjectURL(imageURL)
 file=null;$('fileLabel').textContent='';$('preview').hidden=true;$('read').disabled=true
 if(!validImage(f))return
 file=f;$('error').hidden=true;imageURL=URL.createObjectURL(f);$('preview').src=imageURL;$('preview').hidden=/\.tiff?$/i.test(f.name);$('preview').alt=f.name;$('fileLabel').textContent=f.name+($('preview').hidden?t(' · TIFF 请在原文件中核对',' · Open the original TIFF to verify'):'');$('read').disabled=false
 if(state.settings.autoRead)readImage()
}
$('file').onchange=()=>{pick($('file').files[0]);$('file').value=''}
$('read').onclick=readImage
$('drop').onclick=()=>$('file').click()
$('pictures').ondragover=e=>{e.preventDefault();$('drop').classList.add('dragging')}
$('pictures').ondragleave=()=>$('drop').classList.remove('dragging')
$('pictures').ondrop=e=>{e.preventDefault();$('drop').classList.remove('dragging');pick(e.dataTransfer.files[0])}
let sourceFile,sourceURL,outputURL,preparing=false
function clearPrepared(){
 $('compareImages').hidden=true;$('prepareStatus').textContent=''
 if(outputURL)URL.revokeObjectURL(outputURL)
 outputURL=null;$('savePrepared').removeAttribute('href')
}
function selectSource(f){
 if(!f||preparing)return
 clearPrepared()
 if(sourceURL)URL.revokeObjectURL(sourceURL)
 sourceFile=null;$('applyPrepare').disabled=true
 if(!validImage(f))return
 $('error').hidden=true;sourceFile=f;sourceURL=URL.createObjectURL(f)
 $('sourceView').src=sourceURL;$('sourceView').hidden=/\.tiff?$/i.test(f.name);$('applyPrepare').disabled=false
 $('prepareStatus').textContent=f.name
}
$('prepareFile').onchange=()=>{selectSource($('prepareFile').files[0]);$('prepareFile').value=''}
$('prepareMode').onchange=clearPrepared
$('preparation').ondragover=e=>e.preventDefault()
$('preparation').ondrop=e=>{e.preventDefault();selectSource(e.dataTransfer.files[0])}
$('applyPrepare').onclick=async()=>{
 if(preparing||!sourceFile)return
 if(active||submitting){showError(Error(t('请先等待当前任务结束','Wait for the current task.')));return}
 preparing=true;clearPrepared();$('error').hidden=true
 $('applyPrepare').disabled=$('prepareMode').disabled=$('prepareFile').disabled=true
 $('prepareStatus').textContent=t('正在本机处理…','Preparing locally…')
 try{
  const response=await fetch('/prepare',{method:'POST',credentials:'omit',body:sourceFile,
   headers:{'X-Setup':key,'Content-Type':sourceFile.type||'application/octet-stream','X-Mode':$('prepareMode').value}})
  if(!response.ok)throw Error((await response.json()).error)
  const plan=JSON.parse(response.headers.get('X-Image-Plan'))
  const blob=await response.blob()
  if(closed)return
  outputURL=URL.createObjectURL(blob);$('outputView').src=outputURL
  $('savePrepared').href=outputURL
  $('savePrepared').download=sourceFile.name.replace(/\.(png|jpe?g|bmp|tiff?|webp)$/i,'')+'-prepared.png'
  const [w,h]=plan.source_size
  $('prepareStatus').textContent=w+' × '+h+' → '+(w*(plan.horizontal_scale||plan.scale)+2*plan.padding)+' × '+(h*plan.scale+2*plan.padding)+' px'
  $('compareImages').hidden=false
 }catch(e){if(!closed){$('prepareStatus').textContent='';showError(e)}}
 finally{preparing=false;if(!closed)$('applyPrepare').disabled=$('prepareMode').disabled=$('prepareFile').disabled=false}
}
document.addEventListener('paste',e=>{
 if((tab==='image'||tab==='prepare')&&e.clipboardData.files.length){
  e.preventDefault();(tab==='image'?pick:selectSource)(e.clipboardData.files[0])
 }
})
async function init(){
 try{
  state=await api('state');active=state.busy&&!state.batch;resetDraft()
  if(active)task=state.active==='auto'?'image':'configure'
  else if(state.ready.length)tab='image'
  if(state.invalidSettings)showError(Error(t('原设置无法读取，请重新选择。','Settings could not be read. Choose your readers again.')))
  render();poll();window.batchUI?.inspect()
 }catch(e){showError(e)}
}
