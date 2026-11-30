import { ApiRequestError } from '../api/client'
import bs from '../i18n/bs.json'

const MAP: Record<string, string> = bs.errors

/**
 * Bosnian text for an API error, mapped from its `code` (BRIEF section 4).
 *
 * Codes whose server message carries dynamic detail — the block end date
 * (`user_blocked`) or the delete-refusal reason (`cannot_delete_account`) —
 * are intentionally absent from the map, so the server's own Bosnian message
 * is shown instead of a generic line.
 */
export function errorText(err: unknown): string {
  const fallback = bs.errors.default
  if (err instanceof ApiRequestError) {
    return MAP[err.code] ?? err.message ?? fallback
  }
  return fallback
}
