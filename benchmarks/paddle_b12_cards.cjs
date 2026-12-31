// Independent formats. Keep each target in one visual row. The recognition runner receives only PNGs.
const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),crypto=require('crypto')
const dest=path.resolve(process.argv[2]||'b12-final'),sha=x=>crypto.createHash('sha256').update(x).digest('hex')
const fonts=['Arial','Verdana','Cambria','Consolas','Segoe UI','Tahoma']
const sites=['Brook','Pier','Mill','Square','Yard','Oak','Tunnel','View','Springs','Locks']
const units=['mA','kg','mW','MHz','kPa','mm','nm','mV','ms','Hz']
const ids=['HV','RK','WT','FX','TM','QL','NP','SA','UG','DC','EX','BP']
;(async()=>{
 fs.mkdirSync(dest);const b=await chromium.launch({channel:'chrome',headless:true}),rows=[]
 try{
  for(let scale of [50]){
   const p=await b.newPage({deviceScaleFactor:scale/100,viewport:{width:900,height:640}})
   await p.route('**/*',r=>r.abort())
   for(let i=0;i<60;i++){
    const font=fonts[(i*5+Math.floor(i/6)+3)%6],size=14+((i+Math.floor(i/12))%4),code=ids[i%12]+'-'+(1000+(i*379+5125)%8761),number=['','+','-'][Math.floor(i/2)%3]+((i*463+1852)%8857/100).toFixed(2),unit=units[(i*9+Math.floor(i/10))%10]
    const lines=['Asset code: '+code,'Offset: '+number+' '+unit,'Facility: '+sites[i%10]+' '+(i+41)]
    if(i%3===2)lines.unshift('Instrument check')
    if(i%4===0)lines.push('Pending approval')
    let css='body{margin:0}main{display:inline-block;padding:15px 19px;font:'+size+'px/1.6 "'+font+'";'+(i%5===2?'color:#eef3f8;background:#21293b':'color:#142336;background:#fcfcfa')+'}div+div{margin-top:5px}'
    await p.setContent('<style>'+css+'</style><main>'+lines.map(s=>'<div>'+s+'</div>').join('')+'</main>')
    const id=sha('b12-final:'+i+'-'+scale).slice(0,14)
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
