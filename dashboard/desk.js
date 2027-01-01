const $ = id => document.getElementById(id)
const {cases, editions, search: index} = JSON.parse($('snapshot').textContent)
const money = n => (n / 100).toLocaleString('en-CA', {minimumFractionDigits:2, maximumFractionDigits:2})
const day = d => new Date(d).toLocaleDateString('en-CA', {month:'short',day:'numeric',year:'numeric',timeZone:'UTC'})
const safe = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const run = draft => check(editions, draft)
const original = c => run({date:c.review_date, amount:cents(c.amount),
  changed:c.instructions_changed, conflict:c.creator === c.reviewer})
const flagged = r => r.findings.some(f => f.triggered)
let selected, base, scenario, historyRows, onlyFlags = false, view = 'sources'

let activity = []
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
  historyRows = [base]
  activity = []
  view = 'sources'
  $('meta').textContent = c.case_id+'  /  CAD wire'
  $('title').textContent = c.purpose
  if ($('server')) $('server').href = '/?case_id='+encodeURIComponent(c.case_id)
  drawQueue()
  paint()
}
function narrative(r) {
  const lines = []
  if (r.amount !== base.amount) lines.push('Amount '+(r.amount>base.amount?'raised':'lowered')+' by CAD '+money(Math.abs(r.amount-base.amount))+'.')
  if (r.threshold !== base.threshold) lines.push('The threshold moved from CAD '+money(base.threshold)+' to CAD '+money(r.threshold)+'.')
  if (r.date !== base.date && r.threshold === base.threshold) lines.push('The date changed within the same policy version.')
  if (!r.conflict && base.conflict) lines.push('The reviewer conflict was removed.')
  if (!r.changed && base.changed) lines.push('The scenario uses unchanged instructions.')
  if (r.conflict) lines.push('The creator is the reviewer. Reassign this case.')
  if (r.changed) lines.push('Discard any prior review. Verify changed instructions independently through a registered channel before restarting.')
  const high = r.findings[0].triggered
  lines.push(high ? 'The amount meets or exceeds the CAD '+money(r.threshold)+' threshold for a second reviewer.' :
    'The amount is below CAD '+money(r.threshold)+'. Amount alone does not require a second reviewer. This is not an approval.')
  return lines.join(' ')
}
// Hold every input except the review date fixed, even on a changed wire.
function replay(r) {
  const rows = ['2026-11-30','2026-12-01'].map(date =>
    run({date, amount:r.amount, changed:r.changed, conflict:r.conflict}))
  return '<section class="replay" aria-label="W01 policy comparison">'+
    '<h3>Same wire, two policies</h3><p>CAD '+money(r.amount)+
    ' · Only the date changes. Other checks still apply.</p><div class="versions">'+
    rows.map(row => '<article><b>'+day(row.date)+' · v'+row.version+'/W01</b>'+
      '<strong>'+(row.findings[0].triggered?'Second reviewer required':'Below threshold')+
      '</strong><blockquote>'+safe(row.findings[0].text)+'</blockquote>'+
      '<p>Effective '+day(row.effective)+'</p></article>').join('')+
    '</div><p>Below threshold means no second reviewer by amount alone. This is not an approval.</p></section>'
}
function card(title,r) {
  return '<div><div class="line"><b>'+title+'</b><span>v'+r.version+'</span></div>'+
    '<div class="number"><small>CAD</small> '+money(r.amount)+'</div>'+
    '<div class="day">'+day(r.date)+'</div><strong>'+safe(r.outcome)+'</strong></div>'
}
function paint() {
  $('amount').value = money(scenario.amount)
  $('date').value = scenario.date
  $('changed').checked = scenario.changed
  $('conflict').checked = scenario.conflict
  $('notice').textContent = ''
  clearLookup()
  $('searchTab').disabled = false
  $('export').disabled = false
  $('compare').removeAttribute('data-pending')
  $('compare').innerHTML = '<div class="pair">'+card('Original',base)+card('Scenario',scenario)+'</div>'+
    '<div class="reason">'+safe(narrative(scenario))+'</div>'+
    '<div class="cite">'+scenario.findings.filter(f=>f.triggered || f.code==='W01').map(f=>
      '<button type="button" data-source="'+f.code+'">View v'+scenario.version+'/'+f.code+' ↓</button>'
    ).join('')+'</div>'+
    '<div class="next"><span><b>Next step</b> · '+nextStep(scenario)+'</span>'+
    '<button type="button" class="plain" id="ask">Search policy ↓</button></div>'
  details()
}
function nextStep(r) {
  if (r.conflict) return 'Assign a different reviewer first.'
  if (r.changed) return 'Verify independently, then restart review.'
  if (r.findings[0].triggered) return 'Route to a second authorized reviewer.'
  return 'Continue standard review. No approval granted.'
}
function clearLookup() {
  $('question').value = ''
  $('answer').replaceChildren()
}
function switchView(name) {
  view = name
  details()
  if (view === 'searchTab') $('question').focus()
}
function details() {
  for (const id of ['sources','timeline','searchTab'])
    $(id).setAttribute('aria-pressed', id === view)
  $('timeline').textContent = 'History ('+historyRows.length+')'
  $('lookupPanel').hidden = view !== 'searchTab'
  $('details').hidden = view === 'searchTab'
  if (view === 'searchTab') {
    $('context').textContent = selected.case_id+' · '+day(scenario.date)+' · v'+scenario.version+
      ' · Results explain the checked case. They cannot change it.'
    $('details').replaceChildren()
    return
  }
  if (view === 'timeline') {
    $('details').innerHTML = '<p>Choose a run to replay it. Switching cases or resetting clears this history. Only the original and last 29 runs are kept.</p>' + historyRows.map((r,i) =>
      '<button class="past" data-step="'+i+'" aria-current="'+(scenario===r)+'"><span>'+
      (i ? 'v'+r.version : 'Original')+' · '+day(r.date)+' · CAD '+money(r.amount)+
      (r.changed?' · Changed instructions':'')+(r.conflict?' · Self-review':'')+'</span><b>'+safe(r.outcome)+' ↗</b></button>'
    ).reverse().join('') + (activity.length ?
      '<section class="activity"><b>Policy lookups · Last 10 for this case</b><ol>'+
      activity.map(a=>'<li>'+day(a.date)+' · v'+a.version+' · '+safe(a.result)+'</li>').join('')+
      '</ol>Reset or switch cases to clear. No question text saved.</section>' : '')
  } else {
    $('details').innerHTML = scenario.findings.map(f =>
      '<details id="clause-'+f.code+'"><summary><span class="code">'+f.code+'</span>'+safe(f.title)+'<span class="state '+(f.triggered?'gold':'')+'">'+
      (f.triggered?'Triggered':'Clear')+'</span></summary><blockquote>'+safe(f.text)+'</blockquote>'+
      '<p>Wire handbook v'+scenario.version+' · Effective '+day(scenario.effective)+'</p>'+
      (f.code==='W01' ? replay(scenario) : '')+'</details>'
    ).join('')
  }
}
function pending(message) {
  clearLookup()
  $('searchTab').disabled = true
  $('ask').disabled = true
  if (view === 'searchTab') switchView('sources')
  $('export').disabled = true
  $('notice').textContent = message
  $('compare').setAttribute('data-pending','')
}
function apply() {
  const amount = cents($('amount').value)
  if (amount===null) {
    pending('Enter CAD 0.01 to 9,999,999,999.99 with at most two decimal places. The last result is still shown.')
    return
  }
  const date = $('date').value
  if (!$('date').validity.valid || !/^\d{4}-\d{2}-\d{2}$/.test(date)) {
    pending('Choose a date on or after January 1, 2026. The last result is still shown.')
    return
  }
  scenario = run({amount,date,changed:$('changed').checked,conflict:$('conflict').checked})
  historyRows.push(scenario)
  if (historyRows.length > 30) historyRows.splice(1,1)
  view = 'sources'
  paint()
}
function openClause(code) {
  if (view !== 'sources') switchView('sources')
  const clause = $('clause-'+code)
  clause.open = true
  clause.querySelector('summary').focus()
  clause.scrollIntoView({block:'start'})
}
$('compare').onclick = event => {
  if (event.target.id === 'ask') switchView('searchTab')
  const source = event.target.closest('[data-source]')
  if (source) openClause(source.dataset.source)
}
const feedback = {
  invalid: 'Enter a policy question of up to 180 characters.',
  read_only: 'Read only. This simulator cannot approve or send a wire.',
  case_reference: 'Select a case in the queue. Search only reads handbook clauses.',
  unsupported: 'No supporting clause. This handbook only covers the three fictional CAD controls.',
  no_match: 'No unique match. Try a clause code or choose a topic above.',
  missing: 'Evidence unavailable. Check the policy edition before continuing.'
}
function findPolicy() {
  if (view !== 'searchTab' || $('export').disabled) return
  const result = lookup(index, scenario, $('question').value)
  const message = feedback[result.status]
  const answer = $('answer')
  answer.replaceChildren()
  activity.unshift({date:scenario.date, version:scenario.version,
    result:message || result.hits.map(h=>h.code).join(', ')})
  activity.length = Math.min(10, activity.length)
  if (message) {
    const note = document.createElement('p')
    note.textContent = message + ' Review unchanged. ' + nextStep(scenario)
    answer.append(note)
    return
  }
  for (const hit of result.hits) {
    const f = scenario.findings.find(c=>c.code===hit.code)
    const row = document.createElement('article')
    row.innerHTML = '<strong>v'+scenario.version+'/'+f.code+' · '+safe(f.title)+'</strong>'+
      '<p>Effective '+day(scenario.effective)+' · '+(f.triggered?'Triggered':'Not triggered')+
      ' on this scenario</p><blockquote>'+safe(f.text)+'</blockquote>'+
      '<button class="plain">Open '+f.code+' evidence ↓</button>'
    row.querySelector('button').onclick = () => openClause(f.code)
    answer.append(row)
  }
}
$('lookupForm').onsubmit = event => { event.preventDefault(); findPolicy() }
$('question').oninput = () => $('answer').replaceChildren()
$('examples').onclick = event => {
  const topic = event.target.closest('button')
  if (topic) {
    $('question').value = topic.textContent
    findPolicy()
  }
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
$('nov').onclick = () => {$('date').value='2026-11-30'; apply()}
$('dec').onclick = () => {$('date').value='2026-12-01'; apply()}
for (const id of ['sources','timeline','searchTab']) $(id).onclick = () => switchView(id)
$('details').onclick = event => {
  const step = event.target.closest('[data-step]')
  if (!step) return
  scenario = historyRows[Number(step.dataset.step)]
  view = 'sources'
  paint()
  $('current').focus()
}
$('export').onclick = () => {
  const data = {format:'policy-desk/1', mode:'fictional offline simulation',
    currency:'CAD',amountUnit:'cents',caseId:selected.case_id,
    active:historyRows.indexOf(scenario), history:historyRows}
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
  a.download = selected.case_id+'-evidence.json'
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(()=>URL.revokeObjectURL(a.href),10000)
}
select(cases.find(c => c.case_id === location.hash.slice(1)) || cases[0])
