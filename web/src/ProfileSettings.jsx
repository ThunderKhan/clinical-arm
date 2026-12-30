import React, { useId, useRef, useState } from 'react'
import { DEFAULT_AVATAR, prepareAvatar } from './profile'
import { ModelLabel } from './ModelBrand'
import { WorkbenchDropdown } from './WorkbenchControls'

const options = [
  ['evidence', 'Show citations'], ['unknown', 'Show missing fields'], ['summary', 'Study summary'],
]

export default function ProfileSettings({ profile, mode, settings, labels, rememberHistory, onSave, onCancel }) {
  const historyNoteId = useId()
  const [draft, setDraft] = useState(profile)
  const [defaultModel, setDefaultModel] = useState(mode)
  const [display, setDisplay] = useState(settings)
  const [busy, setBusy] = useState(false)
  const [saving, setSaving] = useState(false)
  const [remember, setRemember] = useState(rememberHistory)
  const [saveError, setSaveError] = useState('')
  const [error, setError] = useState('')
  const fileInput = useRef(null), request = useRef(0)
  const changeName = (key, value) => setDraft(p => ({ ...p, [key]: value }))
  async function choose(file) {
    if (!file) return
    const token = ++request.current
    setBusy(true); setError('')
    try {
      const avatar = await prepareAvatar(file)
      if (token === request.current) setDraft(p => ({ ...p, avatar }))
    } catch (e) { if (token === request.current) setError(e.message || 'Unable to read this image.') }
    finally { if (token === request.current) setBusy(false) }
  }
  function reset() {
    request.current++; setBusy(false); setError('')
    setDraft(p => ({ ...p, avatar: '' }))
  }
  async function submit(event) {
    event.preventDefault()
    if (busy || saving || !draft.firstName.trim()) return
    setSaving(true); setSaveError('')
    try { await onSave({ profile: { ...draft, firstName: draft.firstName.trim(), lastName: draft.lastName.trim() },
      mode: defaultModel, settings: display, rememberHistory: remember }) }
    catch (e) { setSaveError(e.message || 'Could not save settings.') }
    finally { setSaving(false) }
  }
  return <form className="studio-dialog-form profile-settings" onSubmit={submit}>
    <section aria-labelledby="profile-heading" className="profile-section">
      <h3 id="profile-heading">Profile</h3>
      <div className="profile-avatar-row">
        <img src={draft.avatar || DEFAULT_AVATAR} alt="Profile avatar preview" width="72" height="72" />
        <div className="profile-avatar-copy">
          <strong>Profile photo</strong>
          <p>PNG, JPEG or WebP · up to 3 MiB</p>
          <div className="profile-avatar-actions">
            <input ref={fileInput} hidden type="file" accept="image/png,image/jpeg,image/webp" aria-label="Choose avatar image"
              onChange={e => { choose(e.target.files[0]); e.target.value = '' }} />
            <button className="studio-dialog-secondary" type="button" onClick={() => fileInput.current.click()}>{busy ? 'Reading…' : 'Upload avatar'}</button>
            {draft.avatar && <button className="studio-dialog-secondary" type="button" onClick={reset}>Reset avatar</button>}
          </div>
          {error && <p className="profile-error" role="alert">{error}</p>}
        </div>
      </div>
      <div className="profile-name-grid">
        <label><span>First name</span><input type="text" required maxLength={72} value={draft.firstName} autoComplete="given-name" onChange={e => changeName('firstName', e.target.value)} /></label>
        <label><span>Last name <span className="profile-optional">(optional)</span></span><input type="text" maxLength={72} value={draft.lastName} autoComplete="family-name" onChange={e => changeName('lastName', e.target.value)} /></label>
      </div>
    </section>
    <section className="profile-section" aria-labelledby="workspace-preferences-heading">
      <h3 id="workspace-preferences-heading">Workspace preferences</h3>
      <div className="studio-dialog-label model-preference-select">Default model for new pipelines
        <WorkbenchDropdown ariaLabel="Default model for new pipelines" inline
          label={<ModelLabel model={defaultModel} />} items={Object.keys(labels).map(key => <ModelLabel key={key} model={key} />)}
          selectedIndex={Object.keys(labels).indexOf(defaultModel)} onSelect={i => setDefaultModel(Object.keys(labels)[i])} />
      </div>
      <div className="profile-preferences">
        {options.map(([key, label]) => <label key={key}>{label}<input type="checkbox" role="switch" checked={display[key]}
          onChange={e => setDisplay(p => ({ ...p, [key]: e.target.checked }))} /></label>)}
      </div>
    </section>
    <section className="profile-section profile-privacy" aria-labelledby="privacy-heading">
      <h3 id="privacy-heading">Privacy</h3>
      <p id={historyNoteId}>Saved runs include file names, extracted values and source excerpts. No document files or review decisions are saved. Enable only on a trusted device.</p>
      <div className="profile-preferences">
        <label>Save run history on this browser<input type="checkbox" role="switch" checked={remember}
          aria-describedby={historyNoteId} onChange={e => setRemember(e.target.checked)} /></label>
      </div>
      <p>Your name, photo and preferences stay in this browser.</p>
      {rememberHistory && !remember && <p className="profile-error">Saving will remove previously saved runs from this browser. Runs in this session stay available until you close or refresh.</p>}
      {saveError && <p className="profile-error" role="alert">{saveError}</p>}
    </section>
    <div className="studio-dialog-actions">
      <button type="button" className="studio-dialog-secondary" onClick={onCancel}>Cancel</button>
      <button type="submit" className="black studio-dialog-primary" disabled={busy || saving || !draft.firstName.trim()}>{saving ? 'Saving…' : 'Save settings'}</button>
    </div>
  </form>
}
