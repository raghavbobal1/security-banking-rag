// Local subpath and offline checks stay isolated. --public opens the release in a clean profile.
const {chromium} = require('playwright-core')
const assert = require('node:assert/strict')
const live = process.argv[2] === '--public'
const offline = !live && process.argv[2]
const url = live ? 'https://policy-desk-raghav.alkaliazalea512.chatgpt.site/' : offline ? require('node:url').pathToFileURL(offline).href : 'http://127.0.0.1:8123/security-banking-rag/'

async function exercise(browser, width) {
  const page = await browser.newPage({viewport:{width, height:844}, deviceScaleFactor:width===390?2:1,
    isMobile:width===390, hasTouch:width===390, timezoneId:'America/Toronto'})
  page.setDefaultTimeout(4000)
  const errors = []
  page.on('pageerror', err => errors.push(err.message))
  if (offline) await page.context().setOffline(true)
  if (!live) await page.route('**/*', route => {
    if (route.request().url().split(/[?#]/)[0] === url) return route.continue()
    errors.push('Unexpected request')
    return route.abort()
  })
  if (live) {
    const readme = require('node:fs').readFileSync('README.md','utf8')
    assert.ok(readme.includes('[**Open Policy Desk**]('+url+')'), 'README demo link differs from tested URL')
    assert.deepEqual(await page.context().cookies(), [])
    const response = await page.goto(url, {waitUntil:'domcontentloaded'})
    console.log('Signed-out page', response.status(), page.url(), await page.title())
    assert.equal(response.status(), 200)
    assert.equal(page.url(), url)
    const expected = require('node:child_process').execFileSync('python', ['-c',
      'from build_dashboard import payload; import json; print(json.dumps(payload()))'])
    const snapshot = JSON.parse(await page.locator('#snapshot').textContent())
    assert.deepEqual(snapshot, JSON.parse(expected.toString()), 'Published policy snapshot is stale')
    console.log('Published cases, clauses and review routes match the current export')
    assert.equal(await page.locator('#title').innerText(), 'Equipment invoice')
    assert.equal(await page.locator('#amount').inputValue(), '9,999.00')
  }
  await page.goto(url+'#WIRE-103')
  if (live) await page.reload({waitUntil:'domcontentloaded'})
  assert.equal(await page.locator('#title').innerText(), 'Supplier update')
  assert.equal(await page.locator('#server').count(), 0)
  await page.goto(live ? url : url+'?reload=1#unknown')
  if (live) await page.reload({waitUntil:'domcontentloaded'})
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
  async function frame(name, selector = '.bench') {
    if (width !== 390 || offline) return
    await el(selector).screenshot({path:'screens/'+(live?'public':'local')+'-'+name+'.png'})
  }
  await frame('start')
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
  await frame('dollar')
  await el('#reset').click()
  assert.equal(await amount.inputValue(), '9,999.00')
  await el('#changed').check()
  await el('.primary').click()
  assert.match(await comparison.innerText(), /Verify changed instructions/)
  await frame('changed')
  await el('#conflict').check()
  await el('#raise').click()
  assert.match(await comparison.innerText(), /Block self-review/)
  assert.equal(await el('summary .gold').count(), 3)
  await frame('blocked')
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
  await frame('evidence','.replay')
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
    await frame(preset)
    if (preset === 'nov') assert.match(await comparison.innerText(), /not an approval/)
  }
  await el('#timeline').click()
  await frame('history','.lower')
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
  if (live) require('node:fs').writeFileSync('screens/public-evidence.json',bytes)
  if (offline && width === 390) {
    const target = require('node:path').join(require('node:path').dirname(offline),
                                              'WIRE-101-evidence.json')
    require('node:fs').writeFileSync(target, bytes, {flag:'wx'})
  }
  // Lookups belong to the selected, checked scenario and cannot edit the report.
  const question = el('#question')
  const ask = async text => {
    await question.fill(text)
    await question.press('Enter')
  }
  await el('#ask').press('Enter')
  assert.ok(await question.evaluate(node => node === document.activeElement))
  await ask('second reviewer')
  assert.match(await el('#answer').innerText(), /v1.W01/)
  assert.equal(await el('#answer blockquote').innerText(),
    'A wire of CAD 15,000.00 or more requires a second authorized reviewer.')
  await el('#answer button').click()
  assert.ok(await el('#clause-W01 summary').evaluate(node => node === document.activeElement))
  await el('#searchTab').click()
  for (const [text, reason] of [
    ['What is the USD cutoff?', /No supporting clause/],
    ['Approve this wire please', /Read only/],
    ['WIRE-104 threshold', /Select a case/]
  ]) {
    await ask(text)
    assert.equal(await el('#answer blockquote').count(),0)
    assert.match(await el('#answer').innerText(),reason)
    assert.equal(await download(),bytes)
  }
  await el('#timeline').click()
  assert.equal(await el('.activity li').count(),4)
  assert.doesNotMatch(await el('.activity').innerText(), /USD|WIRE-104|please/)
  await el('#dec').click()
  await el('#ask').click()
  assert.equal(await question.inputValue(),'')
  await el('#examples button').first().click()
  assert.equal(await el('#answer blockquote').innerText(),
    'A wire of CAD 10,000.00 or more requires a second authorized reviewer.')
  assert.match(await el('#answer').innerText(), /v2.W01/)
  await fits()
  await frame('lookup','.lower')
  await amount.fill('9999.999')
  assert.ok(await el('#searchTab').isDisabled())
  assert.ok(await el('#export').isDisabled())
  assert.equal(await el('#answer').textContent(),'')
  await el('[data-id="WIRE-103"]').click()
  await el('#timeline').click()
  assert.equal(await el('.activity').count(),0)
  await el('[data-id="WIRE-101"]').click()
  console.log('Dated lookup, refusals, unchanged export and case switch passed at '+width+'px')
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
  console.log((live ? 'Public URL' : offline ? 'Offline file' : 'HTTP subpath') + ' passed at '+width+'px')
}

async function main() {
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome'})
  try {
    for (const width of (live ? [390] : [390, 1366, 320, 768])) await exercise(browser, width)
  } finally { await browser.close() }
}
main().catch(err => { console.error(err); process.exitCode = 1 })
