// Holdout only. No training script consumes this directory.
const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),crypto=require('crypto')
const dest=path.resolve(process.argv[2]||'confirm'),sha=x=>crypto.createHash('sha256').update(x).digest('hex')
const fonts=['Arial','Verdana','Cambria','Consolas','Segoe UI','Tahoma']
const sites=['Ballast','Terminal','Deck','Bay','Garage','Gate','Inlet','Dock','Field','Depot']
const units=['mA','kg','mW','MHz','kPa','mm','nm','mV','ms','Hz']
const alpha='ABCDEFGHIJKLMNOPQRSTUVWXYZ'
;(async()=>{
 fs.mkdirSync(dest);const b=await chromium.launch({channel:'chrome',headless:true}),rows=[]
 try{
  const p=await b.newPage({deviceScaleFactor:0.5,viewport:{width:900,height:640}})
  await p.route('**/*',r=>r.abort())
  for(const kind of ['panel','probe'])for(let i=0;i<60;i++){
   let seed=sha('confirm-b13-fold-'+kind+'-'+i),r=n=>parseInt(seed.slice(n,n+4),16)
   const font=fonts[(i*5+Math.floor(i/6)+1)%6],size=14+((i+Math.floor(i/12))%4)
   const code=alpha[r(0)%26]+alpha[r(4)%26]+'-'+(1000+r(8)%9000)
   const number=['','+','-'][(i+Math.floor(i/3))%3]+((r(12)%9700+100)/100).toFixed(2),unit=units[(i*7+Math.floor(i/10))%10]
   const lines=kind==='panel'?['Asset code: '+code,'Offset: '+number+' '+unit,'Building: '+sites[i%10]+' '+(i+35)]:['Probe ID: '+code,'Level: '+number+' '+unit,'Slot: '+(i+15)]
   if(i%3===1)lines.unshift(kind==='panel'?'Daily log':'Field test')
   if(i%4===0)lines.push('Review needed')
   const css='body{margin:0}main{display:inline-block;padding:15px 19px;font:'+size+'px/1.6 "'+font+'";'+(i%5===1?'color:#eef3f8;background:#21293b':'color:#142336;background:#fcfcfa')+'}div+div{margin-top:5px}'
   await p.setContent('<style>'+css+'</style><main>'+lines.map(s=>'<div>'+s+'</div>').join('')+'</main>')
   const id=seed.slice(0,14),pic=await p.locator('main').screenshot({path:path.join(dest,id+'.png')})
   rows.push({id,scale:50,font,size,kind,reference:lines.join('\n'),targets:[code,number,unit],sha256:sha(pic)})
  }
  await p.close()
 }finally{await b.close()}
 rows.sort((a,b)=>a.id.localeCompare(b.id))
 fs.writeFileSync(path.join(dest,'input.json'),JSON.stringify(rows.map(t=>t.id)))
 fs.writeFileSync(path.join(dest,'truth.json'),JSON.stringify(rows,null,1))
 console.log(rows.length,sha(fs.readFileSync(path.join(dest,'truth.json'))))
})().catch(e=>{console.error(e);process.exitCode=1})
