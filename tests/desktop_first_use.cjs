const { chromium } = require('playwright')
const { spawn } = require('node:child_process')
const { createInterface } = require('node:readline')
const { once } = require('node:events')
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict')

// Opt-in Windows integration test. Point this at a fresh, extracted package.
async function test(app) {
 const browser=await chromium.launch({channel:'chrome',headless:true})
 const proc=spawn('cmd.exe',['/d','/c','Install.cmd','--no-browser'],{cwd:app,windowsHide:true,stdio:['ignore','pipe','inherit']})
 const page=await browser.newPage({locale:'zh-CN',viewport:{width:1366,height:768}})
 page.setDefaultTimeout(12000)
 page.on('dialog',d=>d.accept())
 const start=Date.now()
 try {
  for await (const line of createInterface({input:proc.stdout})) {
   if(!line.startsWith('http://127.0.0.1:'))continue
   await page.goto(line)
   break
  }
  await page.locator('#version').filter({hasText:'1.'}).waitFor()
  const sample=path.join(app,'examples','first-page.png')
  const instant=page.getByRole('button',{name:/立即识别图片/})
  assert(await instant.isVisible(),'Missing first-use shortcut')
  const [files]=await Promise.all([page.waitForEvent('filechooser'),instant.click()])
  await files.setFiles(sample)
  await page.locator('#imageReview pre').filter({hasText:'Adaptive OCR example'}).first().waitFor({timeout:45000})
  console.log('start-to-preview seconds',(Date.now()-start)/1000)
  assert.equal(await page.locator('#result pre:visible').count(),1)
  assert(await page.getByRole('button',{name:'复制预览'}).isVisible())
  await page.getByRole('button',{name:'修改文字'}).click()
  await page.getByRole('textbox',{name:'修改本次结果'}).fill('Test ID B17')
  await page.getByRole('button',{name:'复制预览'}).click()
  await page.locator('#notice').filter({hasText:'已复制'}).waitFor()
  const editor=page.getByRole('textbox',{name:'修改本次结果'})
  await editor.fill('')
  await editor.press('Control+v')
  assert.equal(await editor.inputValue(),'Test ID B17')
  await page.getByRole('button',{name:'恢复预览'}).click()
  await page.locator('#imageReview pre').filter({hasText:'Adaptive OCR example'}).first().waitFor()
  const folder=process.argv[3]
  if(folder){
   for(const name of ['photo.jpg','photo.bmp','photo.tiff','photo.webp']){
    await page.setInputFiles('#file',path.join(folder,name))
    await page.locator('#fileLabel').filter({hasText:name}).waitFor()
    await page.locator('#imageReview pre').filter({hasText:'Adaptive OCR example'}).first().waitFor()
    await page.click('#prepare')
    await page.setInputFiles('#prepareFile',path.join(folder,name))
    await page.click('#applyPrepare')
    await page.waitForSelector('#savePrepared[href]:visible')
    await page.click('#image')
   }
  }
  await page.setViewportSize({width:390,height:844})
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await page.click('#language')
  assert(await page.getByText('Copy preview',{exact:true}).isVisible())
 } finally {
  await page.click('#quit',{timeout:3000}).catch(()=>{})
  await browser.close()
  if(proc.exitCode===null)await once(proc,'exit')
 }
}
test(path.resolve(process.argv[2])).catch(e=>{console.error(e.message);process.exitCode=1})
