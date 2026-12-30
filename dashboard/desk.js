const $ = id => document.getElementById(id)
const {cases, editions} = JSON.parse($('snapshot').textContent)
const money = n => (n / 100).toLocaleString('en-CA', {minimumFractionDigits:2, maximumFractionDigits:2})
const day = d => new Date(d).toLocaleDateString('en-CA', {month:'short',day:'numeric',year:'numeric',timeZone:'UTC'})
const safe = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const run = draft => check(editions, draft)
const original = c => run({date:c.review_date, amount:cents(c.amount),
  changed:c.instructions_changed, conflict:c.creator === c.reviewer})
const flagged = r => r.findings.some(f => f.triggered)
let selected, base, scenario, onlyFlags = false

function drawQueue() {
  const rows = cases.filter(c => !onlyFlags || flagged(original(c)))
  $('all').setAttribute('aria-pressed', !onlyFlags)
  $('flagged').setAttribute('aria-pressed', onlyFlags)
  $('count').textContent = rows.length
  $('queue').innerHTML = rows.map(c => {
    const r = original(c)
    const state = r.conflict ? 'Blocked' : r.changed ? 'Verify' : flagged(r) ? 'Dual review' : 'Standard'
    return '<button data-id="'+c.case_id+'" aria-current="'+(c===selected)+'">'+
      '<span class="line"><span class="kicker">'+c.case_id+'</span><span class="state '+(r.conflict?'red':flagged(r)?'gold':'')+'">'+state+'</span></span>'+
      '<strong>'+safe(c.purpose)+'</strong>CAD '+money(r.amount)+'</button>'
  }).join('')
}
function filter(on) {
  onlyFlags = on
  if (on && !flagged(base)) select(cases.find(c => flagged(original(c))))
  else drawQueue()
}
function select(c) {
  selected = c
  base = scenario = original(c)
  $('meta').textContent = c.case_id+'  /  CAD wire'
  $('title').textContent = c.purpose
  drawQueue()
  paint()
}
function narrative(r) {
  const lines = []
  if (r.amount !== base.amount) lines.push('Amount '+(r.amount>base.amount?'raised':'lowered')+' by CAD '+money(Math.abs(r.amount-base.amount))+'.')
  if (!r.conflict && base.conflict) lines.push('The reviewer conflict was removed.')
  if (!r.changed && base.changed) lines.push('The scenario uses unchanged instructions.')
  if (r.conflict) lines.push('The creator is the reviewer. Reassign this case.')
  if (r.changed) lines.push('Discard any prior review. Verify changed instructions independently through a registered channel before restarting.')
  const high = r.findings[0].triggered
  lines.push(high ? 'The amount meets or exceeds the CAD '+money(r.threshold)+' threshold for a second reviewer.' :
    'The amount is below CAD '+money(r.threshold)+'. Amount alone does not require a second reviewer.')
  return lines.join(' ')
}
function card(title,r) {
  return '<div><div class="line"><b>'+title+'</b><span>v'+r.version+'</span></div>'+
    '<div class="number"><small>CAD</small> '+money(r.amount)+'</div>'+
    '<div class="day">'+day(r.date)+'</div><strong>'+safe(r.outcome)+'</strong></div>'
}
function paint() {
  $('amount').value = money(scenario.amount)
  $('changed').checked = scenario.changed
  $('conflict').checked = scenario.conflict
  $('notice').textContent = ''
  $('compare').removeAttribute('data-pending')
  $('compare').innerHTML = '<div class="pair">'+card('Original',base)+card('Scenario',scenario)+'</div>'+
    '<div class="reason">'+safe(narrative(scenario))+'</div>'
  details()
}
function details() {
    $('details').innerHTML = scenario.findings.map(f =>
      '<details><summary><span class="code">'+f.code+'</span>'+safe(f.title)+'<span class="state '+(f.triggered?'gold':'')+'">'+
      (f.triggered?'Triggered':'Clear')+'</span></summary><blockquote>'+safe(f.text)+'</blockquote>'+
      '<p>Wire handbook v'+scenario.version+' · Effective '+day(scenario.effective)+'</p></details>'
    ).join('')
}
function pending(message) {
  $('notice').textContent = message
  $('compare').setAttribute('data-pending','')
}
function apply() {
  const amount = cents($('amount').value)
  if (amount===null) {
    pending('Enter CAD 0.01 to 9,999,999,999.99 with at most two decimal places. The last result is still shown.')
    return
  }
  scenario = run({amount,date:base.date,changed:$('changed').checked,conflict:$('conflict').checked})
  paint()
}
$('queue').onclick = event => {
  const button = event.target.closest('[data-id]')
  if (!button) return
  select(cases.find(c => c.case_id===button.dataset.id))
  $('current').focus({preventScroll:true})
  if (matchMedia('(max-width:780px)').matches) $('current').scrollIntoView()
}
$('all').onclick = () => filter(false)
$('flagged').onclick = () => filter(true)
$('reset').onclick = () => select(selected)
$('form').oninput = () => pending('Edits pending. Run checks to update the comparison.')
$('form').onsubmit = event => {event.preventDefault(); apply()}
$('raise').onclick = () => {$('amount').value='10000'; apply()}
select(cases[0])
