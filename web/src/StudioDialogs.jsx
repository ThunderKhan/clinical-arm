import React, { useId, useRef } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import { Check, ChevronRight, ClipboardList, Cpu, Download, FileText, FileUp, History, X } from 'lucide-react'
import { EmptyState } from './vendor/affectui/empty-state-clean'
import './studio-dialogs.css'
import ProfileSettings from './ProfileSettings'
import { ModelLabel, ModelMark } from './ModelBrand'

const plural = (count, word) => count + ' ' + word + (count === 1 ? '' : 's')

const descriptions = {
  'Add document': 'Select a protocol file or paste its text for local review.',
  'Settings': 'Manage your local profile and workspace preferences.',
  'Rename pipeline': 'Change how this pipeline is named in your workspace.',
  'Documents': 'Open a pipeline to view its documents and source-backed results.',
  'Usage': 'Review completed extraction runs from this session.',
  'Models': 'Select the model for the current pipeline or the next analysis.',
}

const modelDescription = {
  v3: 'Fine-tuned for clinical protocols with source evidence.',
  base: 'Original instruction model without fine-tuning.',
  both: 'Compare the original and fine-tuned outputs on the same document.',
}

function SessionNote() {
  return <p className="studio-session-note">
    Workspace files and results stay in this tab until you refresh or close it. Export results first.
  </p>
}

function DialogFrame({ modal, dialog, chooseFile, add, name, project, update, id, projects, profile, mode, settings, savePreferences,
  enter, history, labels, date, download, health, active, change, onOpenAutoFocus, onCloseAutoFocus }) {
  const inputId = useId()
  const hintId = useId()

  function openPipeline(pipeline) {
    enter(pipeline)
  }

  function submitProtocol(e) {
    e.preventDefault()
    const field = e.currentTarget.elements.namedItem('protocol')
    const value = field.value.trim()
    if (!value) {
      field.setCustomValidity('Enter protocol text before adding.')
      field.reportValidity()
      return
    }
    add(new File([value], 'Pasted protocol.txt', { type: 'text/plain' }))
  }

  function submitName(e) {
    e.preventDefault()
    const field = e.currentTarget.elements.namedItem('label')
    const value = field.value.trim()
    if (!value) {
      field.setCustomValidity('Enter a name before saving.')
      field.reportValidity()
      return
    }
    update(id, p => ({ ...p, name: value }))
    dialog('')
  }

  const loaded = health?.ready === true
  const preview = health?.ready === false
  const modelStatus = loaded ? 'Model loaded' : preview ? 'Preview only' : 'Model status unknown'
  const modelState = loaded ? 'loaded' : preview ? 'preview' : 'unknown'

  return (
    <Dialog.Portal>
      <Dialog.Overlay className="overlay studio-dialog-overlay">
        <Dialog.Content className="modal studio-dialog" aria-modal="true" aria-label={modal}
          onOpenAutoFocus={onOpenAutoFocus} onCloseAutoFocus={onCloseAutoFocus}>
          <div className="studio-dialog-header">
            <div>
              <Dialog.Title>{modal}</Dialog.Title>
              <Dialog.Description>{descriptions[modal]}</Dialog.Description>
            </div>
            <Dialog.Close className="studio-dialog-close" type="button" title="Close" aria-label="Close">
              <X aria-hidden="true" />
            </Dialog.Close>
          </div>
        <div className="studio-dialog-body">
          {modal === 'Add document' && (
            <>
              <div className="studio-file-choice">
                <div className="studio-dialog-glyph"><FileUp aria-hidden="true" /></div>
                <div><strong>Choose a protocol file</strong><p>PDF or UTF-8 TXT, up to 25 MiB.</p></div>
                <button className="studio-dialog-secondary" type="button" onClick={chooseFile}>Upload PDF or TXT</button>
              </div>
              <p className="studio-privacy-note" id={hintId}>Use only authorized, non-identifiable documents.</p>
              <form className="studio-dialog-form" onSubmit={submitProtocol}>
                <label className="studio-dialog-label" htmlFor={inputId}>Protocol text</label>
                <textarea className="studio-dialog-input" id={inputId} name="protocol" required
                  placeholder="Paste protocol text…" aria-describedby={hintId}
                  onInput={e => e.currentTarget.setCustomValidity('')} />
                <div className="studio-dialog-actions">
                  <button type="submit" className="black studio-dialog-primary">Add document</button>
                </div>
              </form>
            </>
          )}
          {modal === 'Settings' && <ProfileSettings {...{ profile, mode, settings, labels }} onSave={savePreferences} onCancel={() => dialog('')} />}
          {modal === 'Rename pipeline' && (
            <form className="studio-dialog-form" onSubmit={submitName}>
              <label className="studio-dialog-label" htmlFor={inputId}>Pipeline name</label>
              <input className="studio-dialog-input" id={inputId} name="label" required maxLength={72}
                defaultValue={project?.name || ''}
                onInput={e => e.currentTarget.setCustomValidity('')} />
              <SessionNote />
              <div className="studio-dialog-actions">
                <button type="button" className="studio-dialog-secondary" onClick={() => dialog('')}>Cancel</button>
                <button type="submit" className="black studio-dialog-primary">Save</button>
              </div>
            </form>
          )}
          {modal === 'Documents' && (
            <>
              <p className="studio-dialog-count">{plural(projects.length, 'pipeline')} · {plural(projects.reduce((sum, p) => sum + p.docs.length, 0), 'file')} in this session</p>
              {!projects.length ? (
                <EmptyState className="studio-empty-state" title="No documents yet"
                  text="Add a protocol to open and review its source." icon={<FileText />}
                  action={<button className="studio-dialog-secondary" onClick={() => dialog('Add document')}>Add document</button>} />
              ) : (
                <div className="studio-dialog-list">
                  {projects.map(p => (
                    <button type="button" className="studio-dialog-entry" key={p.id} aria-label={p.name} onClick={() => openPipeline(p)}>
                      <span className="studio-dialog-glyph"><FileText aria-hidden="true" /></span>
                      <span className="studio-dialog-entry-copy">
                        <span className="studio-dialog-entry-title">{p.name}{p.id === 0 && <span className="studio-dialog-tag">Sample</span>}</span>
                        <span className="studio-dialog-entry-meta">
                          {plural(p.docs.length, 'file')} staged
                          {p.id === 0 && p.docs.length === 0 ? ' · Sample available to open' : <> · <ModelLabel model={p.mode} /></>}
                        </span>
                      </span>
                      <ChevronRight className="studio-dialog-row-action" aria-hidden="true" />
                    </button>
                  ))}
                </div>
              )}
              <SessionNote />
            </>
          )}
          {modal === 'Usage' && (
            <>
              <p className="studio-dialog-count">{history.length} completed runs this session. {history.length > 0 && 'Select a run to download its JSON.'}</p>
              {!history.length ? (
                <EmptyState className="studio-empty-state" title="No completed runs yet"
                  text="Finished extraction runs will appear here with downloadable JSON." icon={<History />} />
              ) : (
                <div className="studio-dialog-list">
                  {history.map((h, i) => (
                    <button type="button" className="studio-dialog-entry" key={i}
                      aria-label={h.name + ' · ' + labels[h.mode] + ' · ' + date(h.time)}
                      title="Download run JSON"
                      onClick={() => download(new Blob([JSON.stringify(h.runs, null, 2)]), 'run.json')}>
                      <span className="studio-dialog-glyph"><ClipboardList aria-hidden="true" /></span>
                      <span className="studio-dialog-entry-copy">
                        <span className="studio-dialog-entry-title">{h.name}</span>
                        <span className="studio-dialog-entry-meta"><ModelLabel model={h.mode} /> · {date(h.time)}</span>
                      </span>
                      <Download className="studio-dialog-row-action" aria-hidden="true" />
                    </button>
                  ))}
                </div>
              )}
              <SessionNote />
            </>
          )}
          {modal === 'Models' && (
            <>
              <div className="studio-model-card">
                <div>
                  <strong>Local inference</strong>
                  {health?.model && <p><ModelLabel model="base">{health.model}</ModelLabel></p>}
                </div>
                <span className={'studio-model-status ' + modelState}>
                  <span aria-hidden="true" />{modelStatus}
                </span>
              </div>
              {preview && <p className="studio-dialog-hint">Preview only. Restart with the adapter to run extraction.</p>}
              <div className="studio-dialog-list" role="group" aria-label="Model selection">
                {Object.entries(labels).map(([v, l]) => (
                  <button type="button" key={v} className={'studio-dialog-entry' + (v === active ? ' is-selected' : '')}
                    aria-label={l} aria-pressed={v === active} onClick={() => { change(v); dialog('') }}>
                    <span className="studio-dialog-glyph"><ModelMark model={v} /></span>
                    <span className="studio-dialog-entry-copy">
                      <span className="studio-dialog-entry-title">{l}</span>
                      <span className="studio-dialog-entry-meta">{modelDescription[v]}</span>
                    </span>
                    {v === active && <Check className="studio-dialog-row-action studio-model-check" aria-hidden="true" />}
                  </button>
                ))}
              </div>
              <p className="studio-privacy-note">Research prototype. Check all results against the protocol before use.</p>
            </>
          )}
          </div>
        </Dialog.Content>
      </Dialog.Overlay>
    </Dialog.Portal>
  )
}

export default function StudioDialogs(props) {
  const previous = useRef(null)

  function onOpenAutoFocus() {
    // The workspace uses external triggers (including the N shortcut), not
    // Radix Trigger elements. Capture the existing active control before the
    // primitive places focus in its modal scope.
    const focused = document.activeElement
    if (focused instanceof HTMLElement && focused !== document.body &&
        !focused.closest('.studio-dialog')) previous.current = focused
  }

  function onCloseAutoFocus(event) {
    event.preventDefault()
    // Don't interrupt a replacement dialog or a new view that took focus.
    if (document.querySelector('.studio-dialog[role="dialog"]')) return
    const target = previous.current
    previous.current = null
    if (target?.isConnected && document.activeElement === document.body) {
      target.focus({ preventScroll: true })
    }
  }

  return (
    <Dialog.Root open={Boolean(props.modal)} onOpenChange={open => { if (!open) props.dialog('') }}>
      {props.modal && <DialogFrame key={props.modal} {...props}
        onOpenAutoFocus={onOpenAutoFocus} onCloseAutoFocus={onCloseAutoFocus} />}
    </Dialog.Root>
  )
}
