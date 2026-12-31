// Rasterize synthetic fragments offline. Uses no OCR examples, labels or weights.
const {chromium}=require('playwright'),fs=require('fs'),path=require('path')
const dir=path.resolve(process.argv[2]||'atlas')
const {families,loadFonts}=require('./reference-fonts.cjs')
const fonts=families.slice(0,6)
const letters=[...'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ']
const caps=letters.concat(letters.flatMap(x=>letters.map(y=>x+y)))
const units='m mm cm nm µm km Hz kHz MHz GHz s ms µs kg mg g V mV nV kV A mA nA µA W mW kW MW N kN Pa kPa MPa bar dB °C °F K % Ω m/s'.split(' ')
const parts=caps.map(x=>x+'-').concat([...'abcdefghijklmnopqrstuvwxyz'].flatMap(x=>[x+'-',x+x+'-']),units,['+','-','.',',',...letters,...'abcdefghijklmnopqrstuvwxyz'])
;(async()=>{
 fs.mkdirSync(dir)
 const b=await chromium.launch({headless:true,channel:'chrome'})
 try{
  const p=await b.newPage({deviceScaleFactor:.5,viewport:{width:64*64,height:32*Math.ceil(parts.length*8/64)}})
  await p.route('**/*',r=>r.abort())
  await p.setContent('<style>body{margin:0;color:#111;background:white;line-height:32px}span{position:absolute;white-space:pre}</style>')
  await loadFonts(p,6)
  await p.evaluate(parts=>{
   let i=0
   for(const word of parts)for(const shift of [0,.25,.5,.75,1,1.25,1.5,1.75]){
    const el=document.createElement('span')
    el.style.left=(i%64*64+6+shift)+'px';el.style.top=(Math.floor(i/64)*32)+'px'
    el.textContent=word;document.body.appendChild(el);i++
   }
  },parts)
  fs.writeFileSync(path.join(dir,'parts.json'),JSON.stringify(parts))
  for(const light of [true,false])for(const size of [15,16,14,17])for(const [i,font] of fonts.entries()){
   const file=path.join(dir,(light?'light-':'dark-')+i+'-'+size+'.png')
   await p.evaluate(([font,size,light])=>{document.body.style.background=light?'#fafafa':'#252b35';document.body.style.color=light?'#1e2734':'#edf1f7';document.body.style.fontFamily='"'+font+'"';document.body.style.fontSize=size+'px'},[font,size,light])
   await p.screenshot({path:file})
   console.log(i,size)
  }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
