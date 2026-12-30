// Parse bounded integer cents. No floating point comparisons or round-to-fit.
function cents(value) {
  if (typeof value !== "string" || !/^(?:[0-9]{1,10}|[1-9][0-9]{0,2}(?:,[0-9]{3}){1,3})(?:\.[0-9]{1,2})?$/.test(value)) return null
  const [dollars, fraction = ''] = value.replaceAll(',', '').split('.')
  const n = Number(dollars + fraction.padEnd(2, '0'))
  return n > 0 && n <= 999999999999 ? n : null
}
function check(editions, draft) {
  const edition = editions.findLast(e => e.effective <= draft.date)
  if (!edition || !Number.isSafeInteger(draft.amount) || draft.amount < 1 ||
      draft.amount > 999999999999 || typeof draft.changed !== 'boolean' ||
      typeof draft.conflict !== 'boolean' || !/^\d{4}-\d{2}-\d{2}$/.test(draft.date) ||
      !Number.isFinite(Date.parse(draft.date)) ||
      new Date(draft.date).toISOString().slice(0,10) !== draft.date) throw Error('Invalid scenario')
  const hits = [draft.amount >= edition.limit, draft.changed, draft.conflict]
  const route = edition.routes[hits.map(Number).join('')]
  if (!route) throw Error('Missing policy route')
  return {...draft, version: edition.version, effective: edition.effective,
    threshold: edition.limit, outcome: route, findings: hits.map((triggered, i) => {
      const clause = edition.clauses.find(c => c.code === 'W0' + (i+1))
      if (!clause?.text) throw Error('Missing clause')
      return {...clause, triggered}
    })}
}
