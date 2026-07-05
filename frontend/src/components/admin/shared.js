// Small formatting helpers shared across admin panels.

export function formatWhen(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString()
}

export function initialsOf(nameOrEmail) {
  const base = (nameOrEmail || '?').trim()
  return base.slice(0, 2).toUpperCase()
}

export function ratingLabel(isCorrect) {
  if (isCorrect === true) return { text: '👍 Correct', cls: 'tag-ok' }
  if (isCorrect === false) return { text: '👎 Reported wrong', cls: 'tag-wrong' }
  return { text: '— No rating', cls: '' }
}
