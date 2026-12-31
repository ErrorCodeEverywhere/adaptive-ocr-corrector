// An independent, deterministic rendering set for right-aligned columns.
// Requires Playwright and Chrome. Run in a new local output directory.
const {chromium}=require('playwright'),path=require('path'),fs=require('fs')
const destination=path.resolve(process.argv[2])
fs.mkdirSync(destination)
const sites='Bristol|Durham|Oak Grove|Mill Road|Ashford|Belfast|Leeds|Orchard|Clifton|Derby|Market Hall|High Point|Norton|Ash Lane|Butler|Kings Park|Haven|Walnut|Stirling|Springfield'.split('|')
const fonts=['Arial','Cambria','Calibri','Verdana','Georgia','Segoe UI','Consolas','Tahoma']
let seed=190127
const rand=n=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed%n}
;(async()=>{
 const browser=await chromium.launch({headless:true,channel:'chrome'})
 const page=await browser.newPage({viewport:{width:1360,height:1160}})
 try{
  const truth=[]
  for(let i=0;i<240;i++){
   const id='screen-'+String(i).padStart(3,'0')
   const group=i<120?'right':i<160?'left':i<200?'sparse':'prose'
   const cols=3+Math.floor(i/8)%4,n=4+rand(7)
   const size=14+(Math.floor(i/4)%5), font=fonts[i%fonts.length], pad=4+rand(6)
   const width=cols*(124+rand(29))+165
   const style='*{box-sizing:border-box}body{margin:0}main{color:#182432;background:#fff;padding:18px 22px;width:'+width+'px;font:'+size+'px/1.4 "'+font+'"}table{width:100%;border-collapse:collapse;table-layout:fixed}th:first-child{width:28%}th,td{text-align:'+(group==='left'?'left':'right')+';padding:'+pad+'px 9px}tr>*:first-child{text-align:left}th{border-bottom:2px solid #7f8995;background:#e7ecf3}'+(i%3===0?'td{border-bottom:1px solid #b3c1c8}':i%3===1?'tr:nth-child(even){background:#f1f4f7}':'')
   const lines=[]
   let html='<style>'+style+'</style><main>'
   if(group==='prose'){
    html+='<section style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:26px">'
    for(let c=0;c<3;c++){
     const label=sites[(i+c)%sites.length]
     const paragraph='On the morning train to '+label+' the ticket clerk kept a spare roll of paper beside the blue clock. We counted '+(i+c)+' bags on the platform.'
     html+='<article><b>'+label+'</b><p>'+paragraph+'</p></article>'
     lines.push(label,paragraph)
    }
    html+='</section>'
   }else{
    if(i%5===2){const t='District record '+(i+130);html+='<h3>'+t+'</h3>';lines.push(t)}
    const headings=(i%2?['Office','April','May','June','July','August']:['Location','Open','Sales','Returns','Average','Balance']).slice(0,cols)
    html+='<table><tr>'+headings.map(x=>'<th>'+x+'</th>').join('')+'</tr>'
    lines.push(headings.join('\t'))
    for(let j=0;j<n;j++){
     const fields=[sites[(i+j)%sites.length]]
     for(let k=1;k<cols;k++){
      let value=String(rand(k%2?1450:170))
      if(k===4 || i%3===1&&k===1)value=(rand(17409)/100).toFixed(2)
      if(group==='sparse' && k===2 && j%4===1)value=''
      if(group==='sparse' && k===1 && j%3===0)value='-'+value
      fields.push(value)
     }
     html+='<tr>'+fields.map(x=>'<td>'+x+'</td>').join('')+'</tr>'
     lines.push(fields.join('\t'))
    }
    html+='</table>'
   }
   await page.setContent(html+'</main>')
   await page.locator('main').screenshot({path:path.join(destination,id+'.png')})
   truth.push({group,id,font,size,ref:lines.join('\n')})
  }
  fs.writeFileSync(path.join(destination,'truth.json'),JSON.stringify(truth))
  console.log('Rendered',truth.length)
 } finally {await browser.close()}
})()
