// Read only the reviewed open font files. No system font lookup or network fetches.
const fs = require('fs'), path = require('path'), crypto = require('crypto')
const manifest = require('./reference-fonts.json')
const entries = Object.entries(manifest)
const families = entries.map((_, i) => 'Reference' + i)
async function loadFonts(page, count) {
  const directory = process.argv[3]
  if (!directory) throw new Error('Supply a local directory of reference fonts after the output directory.')
  for (let i = 0; i < count; ++i) {
    const [name, checksum] = entries[i]
    const data = fs.readFileSync(path.join(directory, name))
    if (crypto.createHash('sha256').update(data).digest('hex') !== checksum) throw new Error('Wrong font: '+name)
    await page.evaluate(async ([family, encoded]) => {
      const bytes = Uint8Array.from(atob(encoded), c => c.charCodeAt(0))
      const face = await new FontFace(family, bytes.buffer).load()
      document.fonts.add(face)
      if (!document.fonts.check('16px '+family)) throw new Error('Font did not load')
    }, [families[i], data.toString('base64')])
  }
}
module.exports = {families,loadFonts}
