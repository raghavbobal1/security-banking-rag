// The export contains terms and weights only. Quotes always come from checked findings.
function lookup(index, review, input) {
  const empty = status => ({status, hits: []})
  if (typeof input !== 'string' || !input.trim() || input.length > index.maxQuery)
    return empty('invalid')
  const normalized = input.normalize('NFKC').toLowerCase().replaceAll('c$', 'cad ')
    .replace(/\b([0-9]+)k\b/g, '$1')
  if (/\b(?:approve|authorize|release|transfer|send|execute)\b/.test(normalized))
    return empty('read_only')
  if (/\bwire[ -]?\d{3,}\b/.test(normalized)) return empty('case_reference')
  if (/\p{Sc}/u.test(normalized) ||
      [...normalized].some(c => c.codePointAt(0)>127 && /[\p{L}\p{M}\p{N}\p{C}]/u.test(c)))
    return empty('unsupported')
  const words = normalized.match(/[a-z0-9]+/g) || []
  const wanted = new Set(words.filter(w => !/^\d+$/.test(w) && !index.generic.includes(w))
    .map(w => Object.hasOwn(index.aliases,w) ? index.aliases[w] : w))
  const edition = index.editions[review.version]
  if (!edition || edition.effective !== review.effective) return empty('missing')
  if ([...wanted].some(w => !edition.vocabulary.includes(w))) return empty('unsupported')
  const hits = []
  for (const doc of edition.documents) {
    const clause = review.findings.find(c => c.code === doc.code)
    if (!clause?.text) return empty('missing')
    if (!doc.distinct.some(w => wanted.has(w))) continue
    let score = 0
    for (const [term,weight] of Object.entries(doc.weights)) {
      if (wanted.has(term)) score += weight
    }
    hits.push({code:doc.code, score})
  }
  hits.sort((a,b) => b.score-a.score || a.code.localeCompare(b.code))
  return {status:hits.length ? 'matched' : 'no_match', hits}
}
