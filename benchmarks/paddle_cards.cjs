// Final validation format. Use Chrome, Playwright and a new output directory. Keep each target in one visual row. The recognition runner receives only PNGs.
const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),crypto=require('crypto')
const dest=path.resolve(process.argv[2]||'paddle-validation'),sha=x=>crypto.createHash('sha256').update(x).digest('hex')
const fonts=['Arial','Verdana','Cambria','Consolas','Segoe UI','Tahoma']
const sites=['Oxford','Midway','Beacon','Crest','Cape','Palms','Dover','Elm','Port','Canal']
const units=['mA','kg','mW','MHz','kPa','mm','nm','mV','ms','Hz']
const ids=['VJ','SD','CU','FX','AH','QR','OU','XL','BR','SY']
;(async()=>{
 fs.mkdirSync(dest);const b=await chromium.launch({channel:'chrome',headless:true}),rows=[]
 try{
  for(let scale of [50,75,100]){
   const p=await b.newPage({deviceScaleFactor:scale/100,viewport:{width:900,height:640}})
   await p.route('**/*',r=>r.abort())
   for(let i=0;i<30;i++){
    const font=fonts[(i+1)%6],size=14+(i%4),code=ids[i%10]+'-'+(1000+(i*547+3109)%8879),number=['','+','-'][Math.floor(i/2)%3]+((i*421+1387)%8857/100).toFixed(2),unit=units[(i*3+Math.floor(i/10))%10]
    const lines=['Asset code: '+code,'Offset: '+number+' '+unit,'Unit site: '+sites[i%10]+' '+(i+41)]
    if(i%3===0)lines.unshift('Maintenance report')
    if(i%4===2)lines.push('Next inspection')
    let css='body{margin:0}main{display:inline-block;padding:15px 19px;font:'+size+'px/1.6 "'+font+'";'+(i%5===0?'color:#eef3f8;background:#21293b':'color:#142336;background:#fcfcfa')+'}div+div{margin-top:6px}'
    await p.setContent('<style>'+css+'</style><main>'+lines.map(s=>'<div>'+s+'</div>').join('')+'</main>')
    const id=sha('b11-confirm:'+i+'-'+scale).slice(0,14)
    const pic=await p.locator('main').screenshot({path:path.join(dest,id+'.png')})
    rows.push({id,scale,font,size,kind:'held',reference:lines.join('\n'),targets:[code,number,unit],sha256:sha(pic)})
   }
   await p.close()
  }
 }finally{await b.close()}
 rows.sort((a,b)=>a.id.localeCompare(b.id))
 fs.writeFileSync(path.join(dest,'input.json'),JSON.stringify(rows.map(t=>t.id)))
 fs.writeFileSync(path.join(dest,'truth.json'),JSON.stringify(rows,null,1))
 console.log(rows.length,sha(fs.readFileSync(path.join(dest,'truth.json'))))
})().catch(e=>{console.error(e);process.exitCode=1})
