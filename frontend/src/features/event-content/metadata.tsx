import type { PageContentKind } from '../../lib/types'

type MetadataField = { key: string; label: string; multiline?: boolean; hint?: string }

export const pageContentKinds: PageContentKind[] = ['CATEGORIES', 'ROUTE', 'GALLERY', 'VENUES', 'PARTICIPANTS']

export const pageContentLabels: Record<PageContentKind, string> = {
  CATEGORIES: 'Categories',
  ROUTE: 'Route information',
  GALLERY: 'Gallery',
  VENUES: 'Venue information',
  PARTICIPANTS: 'Participants',
}

const metadataFields: Record<PageContentKind, MetadataField[]> = {
  CATEGORIES: [
    { key: 'age_group', label: 'Age group', hint: 'Example: Under 18 or Open' },
    { key: 'gender', label: 'Division', hint: 'Example: Women, Men or Mixed' },
    { key: 'format', label: 'Competition format', hint: 'Example: Singles, team relay or knockout' },
  ],
  ROUTE: [
    { key: 'distance', label: 'Distance', hint: 'Example: 5 km' },
    { key: 'start_point', label: 'Start point' },
    { key: 'finish_point', label: 'Finish point' },
    { key: 'checkpoints', label: 'Checkpoints', multiline: true, hint: 'One checkpoint per line' },
  ],
  GALLERY: [
    { key: 'alt_text', label: 'Image description', hint: 'Describe the image for screen readers' },
    { key: 'credit', label: 'Photo credit' },
  ],
  VENUES: [
    { key: 'address', label: 'Address', multiline: true },
    { key: 'reporting_point', label: 'Reporting point' },
    { key: 'facilities', label: 'Facilities', multiline: true, hint: 'One facility per line' },
  ],
  PARTICIPANTS: [
    { key: 'affiliation', label: 'House, team or institution' },
    { key: 'category', label: 'Competition category' },
    { key: 'role', label: 'Participant role' },
  ],
}

export type MetadataDraft = Record<string, string>

export function metadataDraft(kind: PageContentKind, metadata: Record<string, unknown> = {}): MetadataDraft {
  const draft: MetadataDraft = {}
  for (const field of metadataFields[kind]) {
    const value = metadata[field.key]
    draft[field.key] = Array.isArray(value) ? value.join('\n') : typeof value === 'string' ? value : ''
  }
  return draft
}

export function metadataPayload(kind: PageContentKind, draft: MetadataDraft): Record<string, unknown> {
  const payload: Record<string, unknown> = {}
  for (const field of metadataFields[kind]) {
    const raw = (draft[field.key] || '').trim()
    if (!raw) continue
    if (field.multiline && ['checkpoints', 'facilities'].includes(field.key)) {
      const values = raw.split(/\r?\n/).map(value => value.trim()).filter(Boolean)
      if (values.length) payload[field.key] = values
      continue
    }
    payload[field.key] = raw
  }
  return payload
}

export function ContentMetadataFields({kind, value, onChange}: {kind: PageContentKind; value: MetadataDraft; onChange: (next: MetadataDraft) => void}) {
  const fields = metadataFields[kind]
  if (!fields.length) return null
  return <div className="metadata-fields">
    <div className="metadata-fields-heading">{pageContentLabels[kind]} details</div>
    <div className="form-grid">
      {fields.map(field => <label key={field.key}>
        {field.label}
        {field.multiline
          ? <textarea rows={2} value={value[field.key] || ''} onChange={event => onChange({...value, [field.key]: event.target.value})} placeholder={field.hint}/>
          : <input value={value[field.key] || ''} onChange={event => onChange({...value, [field.key]: event.target.value})} placeholder={field.hint}/>}
        {field.hint && field.multiline && <small className="field-hint">{field.hint}</small>}
      </label>)}
    </div>
  </div>
}

export function StructuredMetadata({kind, metadata}: {kind: PageContentKind; metadata: Record<string, unknown>}) {
  const populated: {field: MetadataField; value: string | string[]}[] = []
  for (const field of metadataFields[kind]) {
    const value = metadata[field.key]
    if (typeof value === 'string' && value.trim()) populated.push({field, value})
    else if (Array.isArray(value)) {
      const values = value.filter((item): item is string => typeof item === 'string' && Boolean(item.trim()))
      if (values.length) populated.push({field, value: values})
    }
  }
  if (!populated.length) return null
  return <dl className="structured-content-details">
    {populated.map(({field, value}) => <div key={field.key}>
      <dt>{field.label}</dt>
      <dd>{Array.isArray(value) ? <ul>{value.map((item, index) => <li key={`${field.key}-${index}`}>{item}</li>)}</ul> : value}</dd>
    </div>)}
  </dl>
}
