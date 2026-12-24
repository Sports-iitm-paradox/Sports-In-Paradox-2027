export function safeExternalUrl(value: string) {
  const cleaned = value.trim()
  try {
    const url = new URL(cleaned)
    return ['http:', 'https:'].includes(url.protocol) && Boolean(url.hostname) ? cleaned : ''
  } catch {
    return ''
  }
}

export function driveFileId(value: string) {
  const raw = safeExternalUrl(value)
  if (!raw) return ''
  try {
    const url = new URL(raw)
    if (!['drive.google.com', 'docs.google.com'].includes(url.hostname.toLowerCase())) return ''
    const pathMatch = url.pathname.match(/\/(?:file\/d|thumbnail)\/([\w-]+)/i)
    return pathMatch?.[1] || url.searchParams.get('id')?.match(/^[\w-]+$/)?.[0] || ''
  } catch { /* Invalid URLs render as ordinary external links, never as app content. */ }
  return ''
}

export function imageDisplayUrl(value: string) {
  const raw = safeExternalUrl(value)
  if (!raw) return ''
  const id = driveFileId(raw)
  return id ? `https://drive.google.com/thumbnail?id=${encodeURIComponent(id)}&sz=w1600` : raw
}
