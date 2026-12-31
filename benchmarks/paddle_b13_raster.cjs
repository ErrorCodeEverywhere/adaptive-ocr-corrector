// Synthetic paired color patches. No document images, labels or OCR answers.
const {chromium}=require('playwright'),fs=require('fs'),path=require('path')
const fonts=['Arial','Verdana','Cambria','Consolas','Segoe UI','Tahoma','Calibri','Georgia','Times New Roman','Courier New','Trebuchet MS','Arial','Consolas','Segoe UI','Tahoma','Calibri','Verdana','Cambria']
let seed=773986
function rand(n){seed=(Math.imul(1664525,seed)+1013904223)>>>0; return Math.floor(n*seed/2**32)}
const chars='ABCDEFGHIJKLMNOPQRSTUVWXYZ',digs='0123456789',lower=chars.toLowerCase()
function token(letters,n){return Array.from({length:n},()=>letters[rand(letters.length)]).join('')}
function line(){
 let text=''
 while(text.length<110){
  let k=rand(6)
  text+=' '+(k===0?token(chars,2+rand(2))+['-','/','_'][rand(3)]+token(digs,3+rand(4)):
   k===1?['-','+',''][rand(3)]+token(digs,1+rand(3))+'.'+token(digs,2+rand(2))+' '+token('mnrWgkHzAVMdaPTs',2+rand(2)):
   k===2?token(digs+'0123456789.,+-:',3+rand(5)):token(chars,1)+token(lower,2+rand(6))+(rand(3)===0?':':''))
 }
 return text
}
;(async()=>{
 fs.mkdirSync('color')
 const b=await chromium.launch({channel:'chrome',headless:true})
 try{
  let pages=[]
  for(let scale of [.5,1,2]){
   let page=await b.newPage({deviceScaleFactor:scale,viewport:{width:1152,height:768}})
   await page.route('**/*',r=>r.abort());pages.push(page)
  }
  for(let i=0;i<40;i++){
   let palette=['#18354a;background:#fafbfc','#1f232b;background:#f5f6f9','#f1f2fe;background:#202d40','#ffffff;background:#18181b','#282828;background:#ffffff','#000;background:#fff'];let src='<style>body{color:'+palette[i%6]+';margin:0;overflow:hidden}div{position:absolute;white-space:pre;line-height:24px}</style>'
   for(let y=0;y<32;y++){
    const font=fonts[rand(fonts.length)],size=13+rand(6)
    const left=rand(5),top=y*24+rand(2)
    src+='<div style="left:'+left+'px;top:'+top+'px;font-family:'+font+';font-size:'+size+'px">'+line()+'</div>'
   }
   for(let [j,p] of pages.entries()){await p.setContent(src);await p.screenshot({path:'color/'+i+'-'+j+'.png'})}
  }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
