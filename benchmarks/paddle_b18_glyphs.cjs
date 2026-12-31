// Generate independent single-character ink statistics. No OCR samples or documents.
const {chromium}=require('playwright'),fs=require('fs'),path=require('path')
const chars=" 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-+:./,%#*;µ°"
const {families,loadFonts}=require('./reference-fonts.cjs')
const styles=families.concat(families.slice(0,6))
const dir=path.resolve(process.argv[2]||'atlas')
;(async()=>{
 fs.mkdirSync(dir)
 const b=await chromium.launch({channel:'chrome',headless:true})
 try{
  const p=await b.newPage({deviceScaleFactor:.5,viewport:{width:32*32,height:32*Math.ceil(chars.length*8/32)}})
  await p.route('**/*',r=>r.abort())
  await p.setContent('<style>body{margin:0;line-height:32px}span{position:absolute;white-space:pre}</style>')
  await loadFonts(p,12)
  await p.evaluate(chars=>{
   let i=0
   for(const c of chars) for(let phase=0;phase<8;phase++){
    const span=document.createElement('span')
    span.style.left=(i%32*32+4+phase*.25)+'px'
    span.style.top=(Math.floor(i/32)*32)+'px'
    span.textContent=c;document.body.appendChild(span);i++
   }
  },chars)
  const meta={chars,styles:[]}
  for(const dark of [false,true])for(const size of [13,14,15,16,17,18])for(const [index,font] of styles.entries()){
   const stretch=index<12 ? 1 : 0.9
   const advance=await p.evaluate(([font,size,dark,chars,stretch])=>{
    for(const el of document.querySelectorAll("span")){el.style.transformOrigin="left center"; el.style.transform="scaleX("+stretch+")"}
    const s=document.body.style
    s.background=dark?'#252b35':'#fafafa';s.color=dark?'#edf1f7':'#1e2734'
    s.fontFamily='"'+font+'"';s.fontSize=size+'px'
    const ctx=document.createElement('canvas').getContext('2d')
    ctx.font=size+'px "'+font+'"'
    return [...chars].map(c=>ctx.measureText(c).width*stretch/2)
   },[font,size,dark,chars,stretch])
   await p.screenshot({path:path.join(dir,meta.styles.length+'.png')})
   meta.styles.push({font,size,dark,advance,stretch})
  }
  fs.writeFileSync(path.join(dir,'metrics.json'),JSON.stringify(meta))
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
