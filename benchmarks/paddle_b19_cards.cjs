// Render evaluation images locally. No model or network access required.
const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),crypto=require('crypto')
const seeds={holdout:'b19-accept-v1-',challenge:'b19-variant-v1-',fonts:'b19-novel-fonts-v1-',control:'b19-counterexamples-v1-',stress:'b19-boundary-v1-',unseen:'b19-transfer-v1-',extended:'b19-extended-v1-',transfer:'b19-layout-v1-'}
const group=process.argv[3]||'holdout'
const stage=process.argv[4]||'confirm'
if(!['trial','final','confirm'].includes(stage))throw Error('Choose trial, final or confirm')
if(stage==='confirm')for(const key of Object.keys(seeds))seeds[key]='external-check-'+seeds[key]
if(stage==='final')for(const key of Object.keys(seeds))seeds[key]='frozen-'+seeds[key]
if(!Object.hasOwn(seeds,group))throw Error('Choose holdout, challenge, fonts, control, stress, extended, transfer or unseen')
const guard=group==='challenge'||group==='control'||group==='stress',dest=path.resolve(process.argv[2]||group),sha=x=>crypto.createHash('sha256').update(x).digest('hex')
const fonts=group==='unseen'&&stage!=='trial'?['Arial Narrow','Franklin Gothic Medium','Lucida Bright','Century','Ebrima','Baskerville Old Face']:group==='unseen'||group==='extended'?['Candara','Constantia','Corbel','Lucida Console','Palatino Linotype','Gadugi']:group==='fonts'?['Georgia','Calibri','Times New Roman','Trebuchet MS','Courier New','Cambria Math']:['Arial','Verdana','Cambria','Consolas','Segoe UI','Tahoma']
const sites=['Ballast','Terminal','Deck','Bay','Garage','Gate','Inlet','Dock','Field','Depot']
const units=['mA','kg','mW','MHz','kPa','mm','nm','mV','ms','Hz']
const alpha='ABCDEFGHIJKLMNOPQRSTUVWXYZ'
;(async()=>{
 fs.mkdirSync(dest);const b=await chromium.launch({channel:'chrome',headless:true}),rows=[]
 try{
  const p=await b.newPage({deviceScaleFactor:0.5,viewport:{width:900,height:640}})
  await p.route('**/*',r=>r.abort())
  for(const kind of ['panel','probe'])for(let i=0;i<(guard?48:(stage==='confirm'&&group==='holdout'?100:60));i++){
   let seed=sha(seeds[group]+kind+'-'+i),r=n=>parseInt(seed.slice(n,n+4),16)
   const font=fonts[(i*5+Math.floor(i/6)+2)%6],size=14+((i+Math.floor(i/12))%4)
   const code=(guard?(group==='stress'?['NV','VU','W','VV','GI','Gl','PI','Pl','0A','OA','OK','BK','CT','BL','IL','JL']:group==='control'?['00','10','50','01','0A','PP','pp','Pp','P','I0','O','OO','II','VV','W','S0']:['A0','T0','I0','B8','S0','SO','YY','Y','VV','W','PP','P','II','IO','OO','O'])[(i+Math.floor(i/16))%16]:alpha[r(0)%26]+alpha[r(4)%26])+'-'+(1000+r(8)%9000)
   const number=['','+','-'][(i+Math.floor(i/3))%3]+((r(12)%9700+100)/100).toFixed(2),unit=guard&&i%2?'m':units[(i*7+Math.floor(i/10))%10]
   const lines=kind==='panel'?[(guard?'Item code: ':'Asset code: ')+code,'Offset: '+number+' '+unit,'Station: '+sites[i%10]+' '+(i+35)]:[(guard?'Part ID: ':'Probe ID: ')+code,'Level: '+number+' '+unit,'Rack: '+(i+15)]
   if(group==='transfer'){
    lines[0]=(kind==='panel'?'Motor ID: ':'Sensor code: ')+code
    lines[1]=(kind==='panel'?'Current: ':'Reading: ')+number+' '+unit
    lines[2]='Run: '+(i+103)
    if(i%2===0)lines.unshift(lines.pop())
   }
   if(i%3===1)lines.unshift(kind==='panel'?'Operator log':'Bench check')
   if(i%4===0)lines.push('Pending review')
   const css='body{margin:0}main{display:inline-block;padding:'+(group==='transfer'?'11px 14px':'15px 19px')+';font:'+size+'px/1.6 "'+font+'";'+(i%5===4?'color:#eef3f8;background:#21293b':'color:#142336;background:#fcfcfa')+'}div+div{margin-top:5px}'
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
