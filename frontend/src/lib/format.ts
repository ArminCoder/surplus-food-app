/** Money is integer feninga (1 KM = 100). Show as "5,00 KM" (BRIEF section 4). */
export function formatKm(feninga: number): string {
  const km = Math.trunc(feninga / 100)
  const rest = Math.abs(feninga % 100)
  return `${km},${rest.toString().padStart(2, '0')} KM`
}

/** A "HH:MM:SS" or "HH:MM" time string trimmed to "HH:MM" for <input type="time">. */
export function toHm(value: string): string {
  return value.slice(0, 5)
}

/** A UTC ISO timestamp shown as local "HH:MM" (pickup windows). */
export function timeOf(iso: string): string {
  return new Date(iso).toLocaleTimeString('bs-BA', { hour: '2-digit', minute: '2-digit' })
}
