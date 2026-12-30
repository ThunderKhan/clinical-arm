import React, { useEffect, useId, useRef, useState } from 'react'
import { ArrowRight, Check, FileText, RotateCcw, X } from 'lucide-react'
import { dragFileCount, formatFileSize, isFileDrag, readLocalFile, validateFile } from './dropFiles'
import './dropzone.css'

// The sheets are original artwork. The center sheet stays still while the two
// protocol formats fan out slightly when the pointer is actually over the target.
function FileStack() {
  return <svg className="dz-stack" viewBox="0 0 88 54" fill="none" aria-hidden="true" focusable="false">
    <g className="dz-sheet dz-sheet-left" transform="rotate(-13 29 37)">
      <path d="M14 14.5h18l7 7v26H14z" fill="#fff" stroke="#d0d5db" />
      <path d="M32 15v7h6" stroke="#d0d5db" />
      <rect x="12" y="32" width="23" height="10.5" rx="2.5" fill="#f7e5e7" />
      <text x="23.5" y="39.5" textAnchor="middle" fill="#a82e36">PDF</text>
    </g>
    <g className="dz-sheet dz-sheet-right" transform="rotate(13 59 37)">
      <path d="M51 14.5h17l7 7v26H51z" fill="#fff" stroke="#d0d5db" />
      <path d="M68 15v7h6" stroke="#d0d5db" />
      <rect x="56" y="32" width="22" height="10.5" rx="2.5" fill="#e8edf3" />
      <text x="67" y="39.5" textAnchor="middle" fill="#4a6280">TXT</text>
    </g>
    <g className="dz-sheet dz-sheet-center">
      <path d="M32 5.5h18l8 8v31H32z" fill="#fff" stroke="#c7cdd4" />
      <path d="M50 6v8h7" stroke="#c7cdd4" />
      <path d="M44.5 31V20.5m-4 4 4-4 4 4M38 31.5v3h13v-3" stroke="#69727c" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </g>
  </svg>
}

const isBusy = row => row.status === 'queued' || row.status === 'reading'
const isError = row => row.status === 'invalid' || row.status === 'failed'

function FileRow({ row, remove, retry }) {
  const { file, status, bytes, message } = row
  const format = /\.pdf$/i.test(file.name) ? 'PDF' : /\.txt$/i.test(file.name) ? 'TXT' : 'FILE'
  const failed = isError(row)
  let detail = status === 'ready' ? 'Ready · ' + formatFileSize(file.size)
    : status === 'reading' ? 'Reading ' + formatFileSize(bytes) + ' of ' + formatFileSize(file.size)
    : status === 'queued' ? 'Waiting to read' : message
  return <li className={'dz-file' + (failed ? ' dz-file-error' : '')}>
    <div className={'dz-file-glyph dz-format-' + format.toLowerCase()} aria-hidden="true">
      <FileText /><span>{format}</span>
    </div>
    <div className="dz-file-info">
      <div className="dz-file-heading">
        <strong title={file.name}>{file.name}</strong>
        {status === 'ready' && <span className="dz-check" aria-hidden="true"><Check /></span>}
      </div>
      <div className="dz-file-detail">{detail}</div>
      {status === 'reading' && <progress aria-label={'Local read progress for ' + file.name}
        value={Math.min(bytes, file.size)} max={file.size} />}
    </div>
    {status === 'failed' && <button type="button" className="dz-mini" title="Retry reading file"
      aria-label={'Retry ' + file.name} onClick={() => retry(row)}><RotateCcw /></button>}
    <button type="button" className="dz-mini" title="Remove file" aria-label={'Remove ' + file.name}
      onClick={() => remove(row.id)}><X /></button>
  </li>
}

export default function DropZone({ modelSelector, onSample, onOpenFiles }) {
  const [rows, setRows] = useState([])
  const [over, setOver] = useState(false)
  const [dragCount, setDragCount] = useState(0)
  const input = useRef(null)
  const browseTrigger = useRef(null)
  const nextId = useRef(0)
  const pending = useRef([])
  const readers = useRef(new Map())
  const alive = useRef(true)
  const guideId = useId()
  const readyHelpId = useId()

  useEffect(() => {
    alive.current = true
    return () => {
      alive.current = false
      pending.current = []
      for (const controller of readers.current.values()) controller.abort()
      readers.current.clear()
    }
  }, [])

  function update(id, changes) {
    if (alive.current) setRows(current => current.map(row => row.id === id ? { ...row, ...changes } : row))
  }

  function pump() {
    // Bound parallel reads across *all* selections, including rapid repeat drops.
    while (alive.current && pending.current.length && readers.current.size < 2) {
      const { id, file } = pending.current.shift()
      const controller = new AbortController()
      readers.current.set(id, controller)
      const current = () => alive.current && !controller.signal.aborted && readers.current.get(id) === controller
      update(id, { status: 'reading', bytes: 0 })
      Promise.resolve().then(() => readLocalFile(file, {
        signal: controller.signal,
        onProgress: loadedBytes => {
          if (current()) update(id, { bytes: Math.min(file.size, Math.max(0, loadedBytes)) })
        },
      })).then(result => {
        if (current()) update(id, { status: 'ready', bytes: file.size, file: result, message: '' })
      }).catch(error => {
        if (current()) update(id, { status: 'failed', message: error.message || 'Could not read this file.' })
      }).finally(() => {
        if (readers.current.get(id) === controller) readers.current.delete(id)
        pump()
      })
    }
  }

  function stage(files) {
    const added = Array.from(files, file => {
      const message = validateFile(file)
      return { id: ++nextId.current, file, status: message ? 'invalid' : 'queued', bytes: 0, message }
    })
    if (!added.length) return
    setRows(current => [...current, ...added])
    pending.current.push(...added.filter(row => row.status === 'queued'))
    pump()
  }

  function remove(id) {
    pending.current = pending.current.filter(row => row.id !== id)
    readers.current.get(id)?.abort()
    setRows(current => current.filter(row => row.id !== id))
  }

  function clear() {
    pending.current = []
    for (const controller of readers.current.values()) controller.abort()
    setRows([])
  }

  function retry(row) {
    if (row.status !== 'failed' || readers.current.has(row.id) || pending.current.some(r => r.id === row.id)) return
    update(row.id, { status: 'queued', bytes: 0, message: '' })
    pending.current.push(row)
    pump()
  }

  function track(e) {
    if (!isFileDrag(e.dataTransfer)) return
    e.preventDefault()
    e.stopPropagation()
    e.dataTransfer.dropEffect = 'copy'
    setOver(true)
    setDragCount(dragFileCount(e.dataTransfer))
  }
  function leave(e) {
    if (e.relatedTarget instanceof Node && e.currentTarget.contains(e.relatedTarget)) return
    setOver(false)
    setDragCount(0)
  }
  function drop(e) {
    if (!isFileDrag(e.dataTransfer) && !e.dataTransfer.files.length) return
    e.preventDefault()
    e.stopPropagation()
    setOver(false)
    setDragCount(0)
    stage(e.dataTransfer.files)
  }

  const ready = rows.filter(row => row.status === 'ready')
  const busy = rows.some(isBusy)
  const errors = rows.filter(isError).length
  const summary = rows.length
    ? ready.length + ' of ' + rows.length + ' ready' + (errors ? ' · ' + errors + ' need' + (errors === 1 ? 's' : '') + ' attention' : '')
    : 'No files yet'
  const quantity = dragCount > 0 ? dragCount + (dragCount === 1 ? ' file' : ' files') : 'files'

  return <section className="protocol-dropper" aria-label="Protocol files">
    <input ref={input} hidden type="file" multiple accept=".pdf,.txt,application/pdf,text/plain"
      aria-label="Choose protocol files" onCancel={() => browseTrigger.current?.focus({ preventScroll: true })}
      onChange={e => {
        stage(e.currentTarget.files)
        e.currentTarget.value = ''
        browseTrigger.current?.focus({ preventScroll: true })
      }} />
    <button ref={browseTrigger} type="button" className={'dz-target' + (over ? ' is-over' : '')}
      aria-label="Browse protocol files" aria-describedby={guideId}
      onClick={() => input.current?.click()}
      onDragEnter={track} onDragOver={track} onDragLeave={leave} onDrop={drop}>
      <FileStack />
      <span className="dz-prompt">{over ? 'Release to add ' + quantity : <>Drop files here or <span>browse</span></>}</span>
      <span className="dz-guide" id={guideId}>Text-based PDF or UTF-8 TXT · Up to 25 MiB each</span>
    </button>
    {rows.length > 0 && <ul className="dz-files" aria-label="Staged files">
      {rows.map(row => <FileRow key={row.id} row={row} remove={remove} retry={retry} />)}
    </ul>}
    <div className="dz-status-row">
      <div className="dz-status-copy">
        <span className={'dz-summary' + (errors ? ' has-errors' : ready.length ? ' has-ready' : '')}
          role="status" aria-live="polite" aria-atomic="true">{summary}</span>
        {errors > 0 && ready.length > 0 && <span className="dz-ready-note" id={readyHelpId}>Only ready files will open in the pipeline.</span>}
      </div>
      {rows.length > 0 && <button type="button" className="dz-clear" onClick={clear}>Clear</button>}
    </div>
    <div className="dz-controls">
      <div className="dz-model"><span>Model</span>{modelSelector}</div>
      <div className="dz-buttons">
        <button type="button" className="dz-sample" onClick={onSample}>Try a sample</button>
        {rows.length > 0 && <button type="button" className="dz-open" disabled={!ready.length || busy}
          aria-describedby={errors > 0 && ready.length > 0 ? readyHelpId : undefined}
          onClick={() => onOpenFiles(ready.map(row => row.file))}>Open pipeline <ArrowRight /></button>}
      </div>
    </div>
  </section>
}
