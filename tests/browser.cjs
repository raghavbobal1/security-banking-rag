// Exercise the generated file at a repository subpath. No external traffic.
const {chromium} = require('playwright-core')
const assert = require('node:assert/strict')
const url = 'http://127.0.0.1:8123/security-banking-rag/'

async function exercise(browser, width) {
  const page = await browser.newPage({viewport:{width, height:900}, timezoneId:'America/Toronto'})
  page.setDefaultTimeout(4000)
  const errors = []
  page.on('pageerror', err => errors.push(err.message))
  await page.route('**/*', route => {
    if (route.request().url().startsWith(url)) return route.continue()
    errors.push('Unexpected request')
    return route.abort()
  })
  await page.goto(url)
  const el = selector => page.locator(selector)
  const fits = async () => assert.ok(await page.evaluate(() =>
    document.documentElement.scrollWidth <= innerWidth), 'Overflow at '+width)
  await fits()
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
  await page.screenshot({path:'screens/desk-'+width+'.png',fullPage:true})
  await page.close()
  console.log('Passed at '+width+'px')
}

async function main() {
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome'})
  try {
    for (const width of [390, 1366, 320, 768]) await exercise(browser, width)
  } finally { await browser.close() }
}
main().catch(err => { console.error(err); process.exitCode = 1 })
