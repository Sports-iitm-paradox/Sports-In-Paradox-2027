import { useEffect, useState, type FormEvent } from 'react'
import { ArrowUpRight, Check, CheckCircle2, Plus, X } from 'lucide-react'
import { del, get, patch, post } from '../../lib/api'
import { safeExternalUrl } from '../../lib/media'
import type { Event, PageContent, Section } from '../../lib/types'
import {
  ContentMetadataFields,
  metadataDraft,
  metadataPayload,
  pageContentKinds,
  pageContentLabels,
} from './metadata'

type Props = {
  event: Event
  onUpdated: (event: Event) => void
  canEdit: boolean
  canManage: boolean
}

function rulebookIsVisible(event: Event) {
  const configured = event.page_config?.rulebook_visible
  if (typeof configured === 'boolean') return configured
  return Boolean(event.page_config?.rulebook_url) && Boolean(event.page_config?.modules?.includes('RULES'))
}

export default function EventContentManager({event, onUpdated, canEdit, canManage}: Props) {
  const [sections, setSections] = useState<Section[]>(event.sections || [])
  const [records, setRecords] = useState<PageContent[]>(event.page_content || [])
  const [rulebook, setRulebook] = useState({
    title: String(event.page_config?.rulebook_title || 'Official rulebook'),
    url: String(event.page_config?.rulebook_url || ''),
    description: String(event.page_config?.rulebook_description || ''),
  })
  const [rulebookVisible, setRulebookVisible] = useState(() => rulebookIsVisible(event))
  const [kind, setKind] = useState<(typeof pageContentKinds)[number]>('CATEGORIES')
  const [recordTitle, setRecordTitle] = useState('')
  const [recordDescription, setRecordDescription] = useState('')
  const [recordUrl, setRecordUrl] = useState('')
  const [recordMetadata, setRecordMetadata] = useState(metadataDraft('CATEGORIES'))
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    setSections(event.sections || [])
    setRecords(event.page_content || [])
    setRulebook({
      title: String(event.page_config?.rulebook_title || 'Official rulebook'),
      url: String(event.page_config?.rulebook_url || ''),
      description: String(event.page_config?.rulebook_description || ''),
    })
    setRulebookVisible(rulebookIsVisible(event))
  }, [event.id, event.sections, event.page_config, event.page_content])

  function syncRecords(nextRecords: PageContent[], modules = event.page_config?.modules || []) {
    setRecords(nextRecords)
    onUpdated({...event, page_content: nextRecords, page_config: {...event.page_config, modules}})
  }

  async function saveRulebook() {
    setBusy(true); setError(''); setMessage('')
    try {
      const modules = (event.page_config?.modules || []).filter(module => module !== 'RULES')
      const updated = await patch<Event>(`/admin/events/${event.id}`, {
        page_config: {...event.page_config, rulebook_title: rulebook.title, rulebook_url: rulebook.url,
          rulebook_description: rulebook.description, rulebook_visible: false, modules},
      })
      onUpdated(updated)
      setMessage('Rulebook draft saved. Review it, then show it on the public page.')
    } catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }

  async function toggleRulebookVisibility() {
    const next = !rulebookVisible
    if (next && !safeExternalUrl(rulebook.url)) {
      setError('Add a valid http:// or https:// rulebook link before showing it on the public page.')
      return
    }
    setBusy(true); setError(''); setMessage('')
    try {
      const modules = new Set(event.page_config?.modules || [])
      if (next) modules.add('RULES')
      else modules.delete('RULES')
      const updated = await patch<Event>(`/admin/events/${event.id}`, {
        page_config: {...event.page_config, rulebook_title: rulebook.title, rulebook_url: rulebook.url,
          rulebook_description: rulebook.description, rulebook_visible: next, modules: [...modules]},
      })
      setRulebookVisible(next)
      onUpdated(updated)
      setMessage(next ? 'Rulebook is now visible on the event page.' : 'Rulebook hidden from the public page.')
    } catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }

  async function addRecord(eventForm: FormEvent) {
    eventForm.preventDefault(); setBusy(true); setError(''); setMessage('')
    try {
      const created = await post<PageContent>(`/admin/events/${event.id}/page-content`, {
        kind,
        title: recordTitle,
        description: recordDescription,
        url: recordUrl,
        metadata: metadataPayload(kind, recordMetadata),
        sort_order: records.filter(item => item.kind === kind).length,
        visible: false,
      })
      syncRecords([...records, created])
      setRecordTitle(''); setRecordDescription(''); setRecordUrl(''); setRecordMetadata(metadataDraft(kind))
      setMessage(`${pageContentLabels[kind]} draft saved under ${event.name}. Review it, then show it on the public page.`)
    } catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }

  async function deleteRecord(id: number) {
    if (!window.confirm('Delete this event page entry?')) return
    setError('')
    try {
      await del(`/admin/page-content/${id}`)
      const removed = records.find(item => item.id === id)
      const nextRecords = records.filter(item => item.id !== id)
      const modules = new Set(event.page_config?.modules || [])
      if (removed?.visible && !nextRecords.some(item => item.kind === removed.kind && item.visible)) modules.delete(removed.kind)
      syncRecords(nextRecords, [...modules])
      setMessage('Entry deleted.')
    } catch (err) { setError((err as Error).message) }
  }

  async function toggleRecord(item: PageContent) {
    setError('')
    try {
      const updated = await patch<PageContent>(`/admin/page-content/${item.id}`, {visible: !item.visible})
      const nextRecords = records.map(record => record.id === item.id ? updated : record)
      const modules = new Set(event.page_config?.modules || [])
      if (updated.visible) modules.add(updated.kind)
      else if (!nextRecords.some(record => record.kind === updated.kind && record.visible)) modules.delete(updated.kind)
      syncRecords(nextRecords, [...modules])
    } catch (err) { setError((err as Error).message) }
  }

  async function deleteLegacySection(id: number) {
    if (!window.confirm('Delete this custom section? This cannot be undone.')) return
    try {
      await del(`/admin/sections/${id}`)
      setSections(current => current.filter(section => section.id !== id))
      setMessage('Earlier content block deleted.')
    } catch (err) { setError((err as Error).message) }
  }

  return <div className="content-manager-layout">
    {canEdit && <section className="manager-card">
      <div className="manager-card-heading"><div>
        <span className="eyebrow dark-eyebrow">Official documents</span>
        <h2>Rulebook and regulations</h2>
        <p className="helper-copy">Add a PDF link or Google Drive share link. Set Drive access to anyone with the link.</p>
      </div></div>
      <div className="form-grid">
        <label className="span-2">Document title<input disabled={rulebookVisible} maxLength={180} value={rulebook.title} onChange={e => setRulebook({...rulebook, title: e.target.value})}/></label>
        <label className="span-2">PDF or Google Drive URL<input disabled={rulebookVisible} type="url" maxLength={1000} value={rulebook.url} onChange={e => setRulebook({...rulebook, url: e.target.value})} placeholder="https://drive.google.com/file/d/.../view"/></label>
        <label className="span-2">Short description<textarea disabled={rulebookVisible} rows={2} maxLength={10000} value={rulebook.description} onChange={e => setRulebook({...rulebook, description: e.target.value})} placeholder="Read the official competition rules before participating."/></label>
      </div>
      {rulebook.url && <a className="custom-section-link" href={safeExternalUrl(rulebook.url) || undefined} target="_blank" rel="noreferrer">Test document link <ArrowUpRight size={15}/></a>}
      <div className="content-workflow-note"><CheckCircle2 size={16}/><span>{rulebookVisible ? 'This document is visible to visitors. Hide it before editing its details.' : 'Save this as a hidden draft, then show it when the link and instructions are ready.'}</span></div>
      <div className="button-row"><button className="button button-dark" type="button" disabled={busy || rulebookVisible} onClick={saveRulebook}>{busy ? 'Saving…' : 'Save rulebook draft'} <Check size={15}/></button><button className={rulebookVisible ? 'button button-light' : 'button button-lime'} type="button" disabled={busy || (!rulebookVisible && !safeExternalUrl(rulebook.url))} onClick={() => void toggleRulebookVisibility()}>{rulebookVisible ? 'Hide from page' : 'Show on page'} <ArrowUpRight size={15}/></button></div>
    </section>}

    {canManage && <section className="manager-card">
      <div className="manager-card-heading"><div>
        <span className="eyebrow dark-eyebrow">Structured event information</span>
        <h2>Manage public page sections</h2>
        <p className="helper-copy">Each section has its own fields and is saved under this event. New entries stay hidden until you publish them.</p>
      </div></div>

      <div className="structured-admin-list">
        {pageContentKinds.map(contentKind => <div className="structured-admin-group" key={contentKind}>
          <h3>{pageContentLabels[contentKind]}</h3>
          {records.filter(record => record.kind === contentKind).map(record => <PageContentEditor
            key={record.id}
            item={record}
            onDelete={() => void deleteRecord(record.id)}
            onToggle={() => void toggleRecord(record)}
            onSaved={updated => syncRecords(records.map(current => current.id === updated.id ? updated : current))}
          />)}
          {!records.some(record => record.kind === contentKind) && <p className="helper-copy">No {pageContentLabels[contentKind].toLowerCase()} entries yet.</p>}
        </div>)}
      </div>

      <form className="content-create-form" onSubmit={addRecord}>
        <div className="content-create-heading"><div>
          <span className="eyebrow dark-eyebrow">Add to public page</span>
          <h3>New {pageContentLabels[kind].toLowerCase()} entry</h3>
        </div><span className="published-tag is-draft">Draft · hidden from visitors</span></div>
        <div className="form-grid">
          <label>Section type<select value={kind} onChange={e => {const next = e.target.value as typeof kind; setKind(next); setRecordMetadata(metadataDraft(next))}}>{pageContentKinds.map(contentKind => <option key={contentKind} value={contentKind}>{pageContentLabels[contentKind]}</option>)}</select></label>
          <label>Entry title<input required maxLength={180} value={recordTitle} onChange={e => setRecordTitle(e.target.value)} placeholder={kind === 'CATEGORIES' ? 'e.g. Men’s singles' : kind === 'VENUES' ? 'e.g. Football Ground' : kind === 'PARTICIPANTS' ? 'e.g. Team registration' : 'Enter a clear title'}/></label>
          <label className="span-2">Description / instructions<textarea rows={3} maxLength={10000} value={recordDescription} onChange={e => setRecordDescription(e.target.value)} placeholder={kind === 'CATEGORIES' ? 'Eligibility, entry requirements and competition format' : kind === 'ROUTE' ? 'Distance, checkpoints and participant instructions' : kind === 'GALLERY' ? 'A short caption for this image' : kind === 'VENUES' ? 'Venue access, facilities and reporting instructions' : 'Participant or team information'}/></label>
          <label className="span-2">{kind === 'GALLERY' ? 'Image URL' : kind === 'VENUES' ? 'Map / location URL' : kind === 'ROUTE' ? 'Route map URL' : kind === 'PARTICIPANTS' ? 'Roster or details URL' : 'Reference URL'}{kind === 'GALLERY' && <span className="required-mark">Required</span>}<input required={kind === 'GALLERY'} type="url" maxLength={1000} value={recordUrl} onChange={e => setRecordUrl(e.target.value)} placeholder="https:// or a public Google Drive share link"/></label>
        </div>
        <ContentMetadataFields kind={kind} value={recordMetadata} onChange={setRecordMetadata}/>
        <div className="content-workflow-note"><CheckCircle2 size={16}/><span>Saving stores this entry under {event.name}. It stays hidden until you choose “Show on page”.</span></div>
        <button className="button button-dark" type="submit" disabled={busy || !recordTitle.trim()}>{busy ? 'Saving…' : <><Plus size={15}/> Save {pageContentLabels[kind].toLowerCase()} draft</>}</button>
      </form>

      <div className="legacy-content-area">
        <h3>Earlier custom content blocks</h3>
        <p className="helper-copy">These older blocks remain available for editing. Use the structured sections above for new public page information.</p>
        <div className="content-section-list">{sections.length ? sections.map(section => <LegacySectionEditor
          key={section.id}
          section={section}
          onDelete={() => void deleteLegacySection(section.id)}
          onSaved={updated => setSections(current => current.map(item => item.id === updated.id ? updated : item))}
        />) : <p className="helper-copy">No earlier blocks for this event.</p>}</div>
      </div>
    </section>}

    {message && <div className="success-message">{message}</div>}
    {error && <div className="form-error">{error}</div>}
  </div>
}

function PageContentEditor({item, onDelete, onToggle, onSaved}: {item: PageContent; onDelete: () => void; onToggle: () => void; onSaved: (item: PageContent) => void}) {
  const [title, setTitle] = useState(item.title)
  const [description, setDescription] = useState(item.description)
  const [url, setUrl] = useState(item.url)
  const [metadata, setMetadata] = useState(metadataDraft(item.kind, item.metadata))
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')

  useEffect(() => {
    setTitle(item.title); setDescription(item.description); setUrl(item.url)
    setMetadata(metadataDraft(item.kind, item.metadata))
  }, [item.id, item.title, item.description, item.url, item.metadata, item.kind])

  async function save() {
    setBusy(true); setMessage('')
    try {
      const updated = await patch<PageContent>(`/admin/page-content/${item.id}`, {title, description, url, metadata: metadataPayload(item.kind, metadata)})
      onSaved(updated); setMessage('Draft saved.')
    } catch (err) { setMessage((err as Error).message) } finally { setBusy(false) }
  }

  return <div className="structured-admin-edit">
    <div className="structured-entry-state"><span className={`published-tag ${item.visible ? 'is-published' : 'is-draft'}`}>{item.visible ? 'On public page' : 'Draft · hidden'}</span>{item.visible && <small>Hide this entry before editing its public content.</small>}</div>
    <div className="form-grid">
      <label>Title<input disabled={item.visible} maxLength={180} value={title} onChange={e => setTitle(e.target.value)}/></label>
      <label>{item.kind === 'GALLERY' ? 'Image URL' : item.kind === 'VENUES' ? 'Map URL' : item.kind === 'ROUTE' ? 'Route map URL' : 'Reference URL'}<input disabled={item.visible} type="url" maxLength={1000} required={item.kind === 'GALLERY'} value={url} onChange={e => setUrl(e.target.value)} placeholder="Optional https:// link"/></label>
      <label className="span-2">Description / instructions<textarea disabled={item.visible} rows={2} maxLength={10000} value={description} onChange={e => setDescription(e.target.value)}/></label>
    </div>
    <fieldset className="metadata-fieldset" disabled={item.visible}><ContentMetadataFields kind={item.kind} value={metadata} onChange={setMetadata}/></fieldset>
    <div className="custom-section-edit-actions">
      <button type="button" className="mini-action" disabled={busy || item.visible || !title.trim()} onClick={() => void save()}>{busy ? 'Saving…' : 'Save draft'}</button>
      <button type="button" className="mini-action" onClick={onToggle}>{item.visible ? 'Hide from page' : 'Show on page'}</button>
      <button type="button" className="icon-button danger" onClick={onDelete} aria-label={`Delete ${item.title}`}><X size={15}/></button>
      {message && <small>{message}</small>}
    </div>
  </div>
}

function LegacySectionEditor({section, onDelete, onSaved}: {section: Section; onDelete: () => void; onSaved: (section: Section) => void}) {
  const [title, setTitle] = useState(section.title)
  const [content, setContent] = useState(section.content)
  const [sectionType, setSectionType] = useState(section.section_type)
  const [visible, setVisible] = useState(section.visible)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')

  async function save() {
    setBusy(true)
    try {
      const updated = await patch<Section>(`/admin/sections/${section.id}`, {title, content, section_type: sectionType, visible})
      onSaved(updated); setMessage('Saved.')
    } catch (err) { setMessage((err as Error).message) } finally { setBusy(false) }
  }

  return <div className="custom-section-edit">
    <div className="custom-section-edit-fields">
      <label>Section title<input maxLength={150} value={title} onChange={e => setTitle(e.target.value)}/></label>
      <label>Section type<select value={sectionType} onChange={e => setSectionType(e.target.value)}><option value="RICH_TEXT">Text / instructions</option><option value="IMAGE">Image URL</option><option value="LINK">External link</option><option value="TABLE">Data table (legacy JSON)</option></select></label>
      <label className="section-editor-content">Content<textarea rows={3} maxLength={20000} value={content} onChange={e => setContent(e.target.value)}/></label>
      <label className="toggle-label">Visible on public page<input type="checkbox" checked={visible} onChange={e => setVisible(e.target.checked)}/><span className="toggle-ui"/></label>
    </div>
    <div className="custom-section-edit-actions"><button type="button" className="mini-action" onClick={() => void save()} disabled={busy}>{busy ? 'Saving…' : 'Save section'}</button><button type="button" className="icon-button danger" onClick={onDelete} aria-label={`Delete ${section.title}`}><X size={15}/></button>{message && <small>{message}</small>}</div>
  </div>
}
