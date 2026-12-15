const {chromium}=require('playwright'),fs=require('fs'),path=require('path')
const dir=__dirname,s=path.join(dir,'source'),read=f=>fs.readFileSync(path.join(dir,f),'utf8')
const samples=[],encode=t=>t.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const label=(g,i)=>g+'-'+String(i).padStart(3,'0')
let seed=39393
function shuffled(input){for(let i=input.length-1;i>0;i--){seed=(Math.imul(seed,1664525)+1013904223)>>>0;const j=seed%(i+1);[input[i],input[j]]=[input[j],input[i]]}return input}
;(async()=>{
 const b=await chromium.launch({headless:true,executablePath:process.env.CHROME})
 try{
 const ctx=await b.newContext({offline:true,javaScriptEnabled:false,viewport:{width:924,height:1050}}),page=await ctx.newPage()
 for(const g of ['r','http']){
   const file=g+'.html'
   await page.setContent(fs.readFileSync(path.join(s,file),'utf8'))
   const pool=await page.evaluate(()=>{
     const all=[]
     for(const e of document.querySelectorAll('p')){
      const r=e.getBoundingClientRect(),ref=e.innerText.trim()
      if(!e.checkVisibility()||ref.length<210||ref.length>440||r.height<46||r.height>194||r.width<510||r.x<0||r.right>innerWidth||ref.includes('@')||/https?:/.test(ref))continue
      if(e.closest('li,td,dd,aside,header,figure,footer,nav')||e.querySelector('img,math,sup,sub,svg,br')||getComputedStyle(e,'::before').content!=='none')continue
      if(!/^[A-Z]/.test(ref)||e.scrollWidth>e.clientWidth+1||/[\u200B\u00AD\u2060]/.test(ref))continue
      const x=Math.max(0,Math.floor(r.x)-4),y=Math.floor(r.y)-1
      all.push({ref,clip:{x,y,width:Math.min(innerWidth,Math.ceil(r.right)+4)-x,height:Math.ceil(r.bottom)-y+1}})
     }
     return all
   })
   console.log(g,pool.length)
   const set=new Set()
   for(const row of shuffled(pool)){
    if(set.has(row.ref))continue
    const id=label(g,set.size)
    await page.screenshot({fullPage:true,clip:row.clip,path:path.join(dir,'original',id+'.png')})
    samples.push({file,group:g,id,...row});set.add(row.ref);if(set.size===100)break
   }
 }
 for(const g of ['dual','grid']){
   const data=JSON.parse(read(g+'.json'))
   const fonts=['Cambria','Arial','Georgia','Segoe UI','Times New Roman','Calibri','Verdana','Tahoma']
   const rules='*{box-sizing:border-box}body{margin:0}main{padding:16px 20px;color:#1b2429;background:#fff;margin:0 0 12px} h2{font-size:1.22em;margin:0 0 18px}section{display:grid}p{margin:0 0 18px}table{width:100%;border-collapse:collapse;table-layout:fixed}td,th{text-align:left;padding:5px 8px;overflow-wrap:break-word}th{background:#e5eff8}tr:nth-child(even){background:#f5f8f9}td:first-child{width:38%}td:nth-child(2),td:nth-child(3){width:25%}'
   let body=''
   for(let i=0;i<100;i++){
    const row=data[i],font=fonts[i%8],size= g==='grid'?14+i%3:15+i%4
    let html=''
    if(g==='dual'){
     const title=['Selected passages from Pride and Prejudice','Pride and Prejudice','Notes from the reading group','Austen · Selected passages',''][i%5]
     const heading=title?'<h2 data-k>'+title+' · '+(i+1)+'</h2>':''
     html=heading+'<section style="gap:'+(16+(i*13)%47)+'px;grid-template-columns:'+['1fr 1fr','0.87fr 1fr','1fr .9fr'][i%3]+'">'+row.map((v,j)=>'<article><p data-k>'+encode(v)+'</p><span data-k>'+['Extract','Passage'][j]+' '+(2*i+j+1)+'</span></article>').join('')+'</section>'
    } else {
     const head=['Quantity','Value','Uncertainty','Unit']
     html='<table data-k style="font-variant-numeric:tabular-nums"><colgroup><col style="width:36%"><col style="width:26%"><col style="width:25%"><col style="width:13%"></colgroup>'
     if(i%2===1)html+='<tr><th colspan="4">Physical constants · 2022 CODATA</th></tr>'
     html+='<tr>'+head.map(v=>'<th>'+v+'</th>').join('')+'</tr>'+row.map(r=>'<tr>'+r.map(v=>'<td>'+encode(v)+'</td>').join('')+'</tr>').join('')+'</table>'
    }
    const style='width:'+(g==='grid'?872+(i%4)*20:740+(i%6)*34)+'px;font:'+size+'px/1.38 '+font
    body+='<main id="'+label(g,i)+'" style="'+style+'">'+html+'</main>'
   }
   await page.setViewportSize({width:980,height:1050})
   await page.setContent('<!doctype html><meta charset="utf-8"><style>'+rules+'main:nth-child(3n+1) td,main:nth-child(3n+1) th{border-bottom:1px solid #627385}main:not(:nth-child(3n+1)) td,main:not(:nth-child(3n+1)) th{border:1px solid #566878}</style>'+body)
   const entries=await page.evaluate(()=>[...document.querySelectorAll('main')].map(el=>{
     const r=el.getBoundingClientRect(),parts=[...el.querySelectorAll('[data-k]')].map(e=>e.innerText.trim())
     return {id:el.id,ref:parts.join('\n'),parts,clip:{x:0,y:Math.floor(r.top),width:r.width,height:Math.ceil(r.bottom)-Math.floor(r.top)}}
   }))
   for(const entry of entries){
    await page.screenshot({fullPage:true,clip:entry.clip,path:path.join(dir,'original',entry.id+'.png')})
    samples.push({group:g,file:g==='grid'?'constants.html':'austen.txt',...entry})
   }
   console.log(g,entries.length)
 }
 fs.writeFileSync(path.join(dir,'browser.json'),JSON.stringify(samples))
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
