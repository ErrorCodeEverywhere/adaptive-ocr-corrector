'use strict'
// One local worker for a sequence of PNGs. No CDN or language downloads.
const readline = require('node:readline')
const path = require('node:path')
const {createWorker, PSM} = require(process.argv[2])
async function main() {
  const worker = await createWorker('eng', 1, {langPath:path.dirname(process.argv[3]), cacheMethod:'none', gzip:true})
  try {
    await worker.setParameters({tessedit_pageseg_mode:PSM.SINGLE_BLOCK, user_defined_dpi:'150'})
    for await (const encoded of readline.createInterface({input:process.stdin, crlfDelay:Infinity})) {
      const {data} = await worker.recognize(Buffer.from(encoded,'base64'), {}, {text:true,blocks:true})
      const lines = (data.blocks||[]).flatMap(block=>block.paragraphs.flatMap(p=>
        p.lines.filter(l=>l.text.trim()).map(l=>({
          text:l.text.trim(), box:[l.bbox.x0,l.bbox.y0,l.bbox.x1,l.bbox.y1],
          score:l.confidence < 0 ? null : l.confidence/100
        }))))
      if (data.text.replace(/\s/g,'') !== lines.map(l=>l.text).join('').replace(/\s/g,''))
        throw Error('Incomplete Tesseract.js line metadata')
      process.stdout.write(JSON.stringify(lines)+'\n')
    }
  } finally {
    await worker.terminate()
  }
}
main().catch(err=>{console.error(err.message);process.exitCode=1})
