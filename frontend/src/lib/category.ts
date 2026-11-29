import bs from '../i18n/bs.json'

const COLOR: Record<string, string> = {
  bakery: '#b45309',
  pastry: '#be185d',
  restaurant: '#15803d',
  grocery: '#0e7490',
  hotel: '#6d28d9',
  other: '#525252',
}

const labels = bs.admin.categories as Record<string, string>

export function categoryColor(category: string): string {
  return COLOR[category] ?? COLOR.other
}

export function categoryLabel(category: string): string {
  return labels[category] ?? labels.other
}

/** "1 kesica" / "2 kesice" style suffix count (Bosnian plural kept simple). */
export function bags(n: number): string {
  return `${n} ${bs.user.bagsSuffix}`
}
