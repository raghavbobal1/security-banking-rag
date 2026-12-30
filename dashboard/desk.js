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
    return '<button data-id="'+safe(c.case_id)+'" aria-current="'+(c===selected)+'">'+
      '<span class="line"><span class="kicker">'+safe(c.case_id)+'</span><span class="state '+(r.conflict?'red':flagged(r)?'gold':'')+'">'+state+'</span></span>'+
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
function card(title,r) {
  return '<div><div class="line"><b>'+title+'</b><span>v'+r.version+'</span></div>'+
    '<div class="number"><small>CAD</small> '+money(r.amount)+'</div>'+
    '<div class="day">'+day(r.date)+'</div><strong>'+safe(r.outcome)+'</strong></div>'
}
function paint() {

  $('compare').innerHTML = '<div class="pair">'+card('Original',base)+'</div>'
  details()
}
function details() {
    $('details').innerHTML = scenario.findings.map(f =>
      '<details><summary><span class="code">'+f.code+'</span>'+safe(f.title)+'<span class="state '+(f.triggered?'gold':'')+'">'+
      (f.triggered?'Triggered':'Clear')+'</span></summary><blockquote>'+safe(f.text)+'</blockquote>'+
      '<p>Wire handbook v'+scenario.version+' · Effective '+day(scenario.effective)+'</p></details>'
    ).join('')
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
select(cases[0])
