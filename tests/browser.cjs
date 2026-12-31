// Exercise the generated file at a repository subpath. No external traffic.
const {chromium} = require('playwright-core')
const assert = require('node:assert/strict')
const offline = process.argv[2]
const url = offline ? require('node:url').pathToFileURL(offline).href : 'http://127.0.0.1:8123/security-banking-rag/'

async function exercise(browser, width) {
  const page = await browser.newPage({viewport:{width, height:900}, timezoneId:'America/Toronto'})
  page.setDefaultTimeout(4000)
  const errors = []
  page.on('pageerror', err => errors.push(err.message))
  if (offline) await page.context().setOffline(true)
  await page.route('**/*', route => {
    if (route.request().url().split(/[?#]/)[0] === url) return route.continue()
    errors.push('Unexpected request')
    return route.abort()
  })
  await page.goto(url+'#WIRE-103')
  assert.equal(await page.locator('#title').innerText(), 'Supplier update')
  assert.equal(await page.locator('#server').count(), 0)
  await page.goto(url+'?reload=1#unknown')
  const el = selector => page.locator(selector)
  const fits = async () => assert.ok(await page.evaluate(() =>
    document.documentElement.scrollWidth <= innerWidth), 'Overflow at '+width)
  await fits()
  assert.equal(await el('#title').innerText(), 'Equipment invoice')
  assert.equal(await el('#queue button').count(), 4)
  await el('#flagged').click()
  assert.equal(await el('#queue button').count(), 3)
  await el('[data-id="WIRE-104"]').press('Enter')
  assert.equal(await page.evaluate(()=>document.activeElement.id), 'current')
  assert.match(await el('#compare').innerText(), /Block self-review/)
  await el('summary').last().press('Space')
  assert.match(await el('details[open]').innerText(), /cannot act as its reviewer/)
  await el('#all').click()
  await el('[data-id="WIRE-101"]').click()
  const comparison = el('#compare')
  const amount = el('#amount')
  await amount.fill('9999.999')
  assert.ok(await el('#export').isDisabled())
  await amount.press('Enter')
  assert.match(await el('#notice').innerText(), /decimal places/)
  await amount.fill('10,000')
  await amount.press('Enter')
  assert.match(await comparison.innerText(), /Second reviewer required/)
  assert.match(await comparison.innerText(), /raised by CAD 1.00/)
  await fits()
  await el('#reset').click()
  assert.equal(await amount.inputValue(), '9,999.00')
  await el('#changed').check()
  await el('.primary').click()
  assert.match(await comparison.innerText(), /Verify changed instructions/)
  await el('#conflict').check()
  await el('#raise').click()
  assert.match(await comparison.innerText(), /Block self-review/)
  assert.equal(await el('summary .gold').count(), 3)
  await el('#reset').click()
  await el('#raise').click()
  await fits()
  assert.deepEqual(errors, [])
  if (!offline) await page.screenshot({path:'screens/desk-'+width+'.png',fullPage:true})
  await el('#timeline').click()
  await el('[data-source="W01"]').press('Enter')
  assert.ok(await el('#clause-W01 summary').evaluate(node=>node===document.activeElement))
  assert.deepEqual(await el('.versions strong').allTextContents(),
    ['Below threshold','Second reviewer required'])
  assert.match(await el('.replay').innerText(), /CAD 10,000.00/)
  assert.match(await el('.replay').innerText(), /not an approval/)
  await fits()
  if (!offline) await page.screenshot({path:'screens/replay-'+width+'.png',fullPage:true})
  for (const [preset,limit,outcome] of [
    ['nov','15,000.00','Standard review'], ['dec','10,000.00','Second reviewer required']
  ]) {
    await el('#'+preset).click()
    assert.equal(await amount.inputValue(), '10,000.00')
    assert.equal(await el('.pair strong').last().innerText(), outcome)
    await el('summary').first().click()
    assert.equal(await el('details[open] > blockquote').innerText(),
      'A wire of CAD '+limit+' or more requires a second authorized reviewer.')
    await fits()
    if (preset === 'nov') assert.match(await comparison.innerText(), /not an approval/)
  }
  await el('#timeline').click()
  await el('[data-step="2"]').press('Enter')
  assert.equal(await el('#date').inputValue(), '2026-11-30')
  assert.equal(await el('.pair strong').last().innerText(), 'Standard review')
  async function download() {
    const ready = page.waitForEvent('download')
    await el('#export').click()
    const file = await ready
    assert.equal(file.suggestedFilename(), 'WIRE-101-evidence.json')
    return require('node:fs').readFileSync(await file.path(), 'utf8')
  }
  const bytes = await download()
  assert.equal(bytes, await download())
  if (offline && width === 390) {
    const target = require('node:path').join(require('node:path').dirname(offline),
                                              'WIRE-101-evidence.json')
    require('node:fs').writeFileSync(target, bytes, {flag:'wx'})
  }
  const report = JSON.parse(bytes)
  assert.equal(report.active, 2)
  assert.deepEqual(report.history.map(r=>r.version), [2,2,1,2])
  assert.doesNotMatch(bytes, /maker-|"creator"|"reviewer"|reviewer-0/)
  require('node:child_process').execFileSync('python',['verify_export.py'],{input:bytes})
  await page.evaluate(() => { for (let i=0;i<32;i++) document.getElementById('dec').click() })
  await el('#timeline').click()
  assert.equal(await el('.past').count(), 30)
  await el('#reset').click()
  assert.equal(await el('#timeline').innerText(), 'History (1)')
  assert.deepEqual(errors, [])
  await page.close()
  console.log((offline ? 'Offline file' : 'HTTP subpath') + ' passed at '+width+'px')
}

async function main() {
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome'})
  try {
    for (const width of [390, 1366, 320, 768]) await exercise(browser, width)
  } finally { await browser.close() }
}
main().catch(err => { console.error(err); process.exitCode = 1 })
