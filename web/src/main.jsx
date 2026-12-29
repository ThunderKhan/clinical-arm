import React, { useState, useEffect, useRef } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Search,
  Plus,
  ChevronDown,
  ChevronRight,
  ScanText,
  FileUp,
  FileText,
  FolderOpen,
  Braces,
  X,
  UserRound,
  CalendarPlus,
  Workflow,
  List,
  LayoutGrid,
  Ellipsis,
  Play,
  Upload,
  Cpu,
  Clipboard,
  Check,
  Download,
  Square,
  History,
} from 'lucide-react'
import { download } from './download'
const Viewer = React.lazy(() => import('./Viewer'))
import './style.css'
import Sidebar from './Sidebar'
import DropZone from './DropZone'
import { validateFile, isFileDrag } from './dropFiles'
import Review, { EncodingWarning } from './Review'
import './home.css'

const labels = { v3: 'Clinical ARM v3', base: 'Qwen2.5-0.5B', both: 'Compare both' }
const title = (s) =>
  s === 'nct_id' ? 'NCT ID' : s.replaceAll('_', ' ').replace(/^./, (c) => c.toUpperCase())
const sample = { id: 0, name: 'Healthcare Parse', docs: [], edited: Date.now(), mode: 'v3' }
const date = (t) => {
  const m = Math.floor((Date.now() - t) / 60000)
  return m < 1
    ? 'Now'
    : m < 60
      ? m + 'm'
      : m < 1440
        ? Math.floor(m / 60) + 'h'
        : new Date(t).toLocaleDateString()
}
const initial = { evidence: true, unknown: true, summary: true }
function Badge() {
  return (
    <span className="badge">
      <ScanText /> Parse
    </span>
  )
}
function Drop({ label, items, onSelect, plain = false }) {
  const [open, toggle] = useState(false)
  const ref = useRef()
  useEffect(() => {
    function close(e) {
      if (!ref.current?.contains(e.target) || e.key === 'Escape') toggle(false)
    }
    document.addEventListener('pointerdown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('pointerdown', close)
      document.removeEventListener('keydown', close)
    }
  }, [])
  return (
    <div ref={ref} className="drop">
      <button className={plain ? '' : 'outline'} onClick={() => toggle(!open)}>
        {label}
        {!plain && <ChevronDown />}
      </button>
      {open && (
        <div className="menu">
          {items.map((item, i) => (
            <button
              key={i}
              onClick={() => {
                toggle(false)
                onSelect(i)
              }}
            >
              {item}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
function Section({ label, children, expanded = false }) {
  return (
    <details open={expanded}>
      <summary>
        <ChevronRight />
        {label}
      </summary>
      <div className="section">{children}</div>
    </details>
  )
}
function Config({ mode, change, settings, setSettings, health, field, setField }) {
  const options = [
    [
      'evidence',
      'Show citations',
      'Link extracted values to supporting text and page numbers in the protocol.',
    ],
    [
      'unknown',
      'Show missing fields',
      'Identify information that is missing, ambiguous or unsupported by the document.',
    ],
    ['summary', 'Study summary', 'Include a readable summary alongside the structured results.'],
  ]
  return (
    <>
      <Section label="Model" expanded>
        {['base', 'v3'].map((v) => (
          <label className="model" key={v}>
            <input type="radio" name="model" checked={mode === v} onChange={() => change(v)} />
            <div>
              {labels[v]} {v === 'v3' && <small>LoRA</small>}
              <p>
                {v === 'base'
                  ? 'Original instruction model without fine-tuning.'
                  : 'Fine-tuned for clinical protocols with source evidence.'}
              </p>
            </div>
          </label>
        ))}
      </Section>
      <Section label="Extraction features" expanded>
        {options.map(([key, label, desc]) => (
          <label key={key} className="feature">
            <div>
              {label}
              <p>{desc}</p>
            </div>
            <input
              type="checkbox"
              role="switch"
              checked={settings[key]}
              onChange={() => setSettings({ ...settings, [key]: !settings[key] })}
            />
          </label>
        ))}
      </Section>
      <Section label="Compare models">
        <label className="feature">
          <div>
            Run both models<p>Compare the original and fine-tuned outputs on the same document.</p>
          </div>
          <input
            type="checkbox"
            role="switch"
            checked={mode === 'both'}
            onChange={() => change(mode === 'both' ? 'v3' : 'both')}
          />
        </label>
      </Section>
      <Section label="Extraction fields">
        <select aria-label="Field" value={field} onChange={(e) => setField(e.target.value)}>
          <option value="">All fields</option>
          {health?.fields?.map((f) => (
            <option value={f} key={f}>
              {title(f)}
            </option>
          ))}
        </select>
        <p>Select one field for a faster run on CPU.</p>
      </Section>
      <Section label="Retrieval">
        <p>Section retrieval with fallback to ranked passages. Check all suggestions against the source.</p>
      </Section>
      <Section label="Formatting">
        <p>Export JSON with validated excerpts. Missing values use “unknown”.</p>
      </Section>
      <Section label="Settings">
        <p>Local CPU inference · 256 new tokens per field</p>
        <p>
          {health?.model} {health?.revision}
        </p>
      </Section>
    </>
  )
}
function Result({ result, settings, go, save, review }) {
  const [choice, select] = useState('v3'),
    [json, view] = useState(false)
  const variants = Object.keys(result.runs)
  const v = variants.includes(choice) ? choice : variants[0],
    run = result.runs[v]
  return (
    <div className="results">
      <div className="row">
        {variants.map((k) => (
          <button className={v === k ? 'active' : ''} key={k} onClick={() => select(k)}>
            {labels[k]}
          </button>
        ))}
        <button title="Toggle JSON" onClick={() => view(!json)}>
          <Braces />
        </button>
        {result.done && (
          <button title="Export original results" onClick={save}>
            <Download />
          </button>
        )}
      </div>
      <EncodingWarning pages={run?.encoding_warning_pages ?? result.encoding_warning_pages} />
      {result.error && <p role="alert">{result.error}</p>}
      {!result.done && !result.error && (
        <>
          <progress max={result.total || 1} value={result.count} />
          <p>
            {result.total ? result.count + ' of ' + result.total + ' fields processed' : 'Reading document…'}
          </p>
        </>
      )}
      {run && (
        <>
          {result.done && (
            <p>
              {run.inference_seconds}s · {run.model} · {run.revision.slice(0, 8)} ·{' '}
              {run.adapted ? 'Fine-tuned' : 'Original'}
            </p>
          )}
          {result.done && <div className="review-call">
            <span>Unreviewed output · {run.unknown_fields.length} unknown</span>
            <button className="outline" onClick={review}>Review fields</button>
          </div>}
          {json ? (
            <pre>{JSON.stringify(run.extraction || run.details, null, 2)}</pre>
          ) : (
            <>
              {settings.summary && run.summary && (
                <details open>
                  <summary>
                    <ChevronRight />
                    Study summary
                  </summary>
                  <p className="copy">{run.summary}</p>
                </details>
              )}
              {Object.entries(run.details).map(([f, item]) =>
                !settings.unknown && item.value === 'unknown' ? null : (
                  <article key={f}>
                    <strong>{title(f)}</strong>
                    <p className={f === 'nct_id' ? 'copy identifier' : 'copy'}>{Array.isArray(item.value) ? item.value.join('\n') : item.value}</p>
                    {['source_phase', 'source_estimated_sample_size'].includes(item.status) &&
                      <small>Source rule · verify context</small>}
                    {item.status === 'source_list' && <small>Recovered from numbered list</small>}
                    {item.status === 'participant_duration' && <small>Per participant only</small>}
                    {item.status === 'source_duration' && <small>From duration section</small>}
                    {item.status === 'population_quote' && <small>Qualified by study population</small>}
                    {item.value === 'unknown' && <small>{item.status.replaceAll('_', ' ')}</small>}
                    {settings.evidence &&
                      item.evidence.map((ev, i) => (
                        <button className="citation" key={i} onClick={() => go({ ...ev })}>
                          Page {ev.page} · {ev.snippet}
                        </button>
                      ))}
                  </article>
                ),
              )}
            </>
          )}
        </>
      )}
    </div>
  )
}
function Code({ mode, field }) {
  const [copied, set] = useState(false)
  const code =
    'curl -F "file=@protocol.pdf" -F "variant=' +
    mode +
    '" ' +
    (field ? '-F "field=' + field + '" ' : '') +
    window.location.origin + '/extract'
  return (
    <div className="results">
      <strong>Local API</strong>
      <pre>{code}</pre>
      <button
        className="outline"
        onClick={async () => {
          await navigator.clipboard.writeText(code)
          set(true)
        }}
      >
        {copied ? <Check /> : <Clipboard />} {copied ? 'Copied' : 'Copy command'}
      </button>
      <p>
        <a href="/docs" target="_blank">
          Open API documentation
        </a>
      </p>
    </div>
  )
}
function App() {
  const [projects, setProjects] = useState([sample]),
    [id, setId] = useState(null),
    [index, pick] = useState(0)
  const project = projects.find((p) => p.id === id),
    doc = project?.docs[index]
  const [sidebar, side] = useState(false),
    [card, showCard] = useState(true),
    [modal, dialog] = useState(''),
    [tab, tabTo] = useState('Configure')
  const [query, search] = useState(''),
    [grid, layout] = useState(false),
    [filter, filterBy] = useState(0),
    [period, limit] = useState(0),
    [searching, find] = useState(false)
  const [settings, setSettings] = useState(initial),
    [health, setHealth] = useState(null),
    [healthUnavailable, setHealthUnavailable] = useState(false),
    [running, start] = useState(false),
    [error, fail] = useState(''),
    [citation, go] = useState(null)
  const [mode, select] = useState('v3'),
    [field, setField] = useState(''),
    [history, log] = useState([]),
    [name, rename] = useState('Research')
  const [mobile, flip] = useState(false)
  const picker = useRef(),
    controller = useRef()
  const active = project?.mode || mode
  function update(key, fn) {
    setProjects((prev) => prev.map((p) => (p.id === key ? fn(p) : p)))
  }
  function change(m) {
    if (project) update(id, (p) => ({ ...p, mode: m }))
    else select(m)
  }
  function choose(n) {
    pick(n)
    go(null)
    tabTo('Configure')
    flip(false)
  }
  function openProject(p, keepSidebar = false) {
    setId(p?.id ?? null)
    choose(0)
    setField('')
    dialog('')
    fail('')
    if (innerWidth < 961 && !keepSidebar) side(false)
  }
  async function example() {
    const response = await fetch('/sample.pdf')
    if (!response.ok) throw Error('Sample unavailable. Start the local server.')
    return new File([await response.blob()], 'healthcare-parse.pdf', { type: 'application/pdf' })
  }
  async function enter(p) {
    try {
      if (p.id === 0 && !p.docs.length) {
        const file = await example()
        update(0, (x) => (x.docs.length ? x : { ...x, mode, docs: [{ file }] }))
      }
      openProject(p)
    } catch (e) {
      fail(e.message)
    }
  }
  function addFiles(files) {
    if (!files.length) return
    if (files.some(file => validateFile(file))) {
      fail('Choose nonempty PDF or TXT files up to 25 MiB each.')
      return
    }
    fail('')
    dialog('')
    const docs = files.map(file => ({ file }))
    if (project) {
      update(id, p => ({ ...p, docs: [...p.docs, ...docs], edited: Date.now() }))
      choose(project.docs.length)
    } else {
      const p = {
        id: crypto.randomUUID(),
        name: files[0].name.replace(/\.[^.]+$/, ''),
        docs,
        mode,
        edited: Date.now(),
      }
      setProjects(list => [p, ...list])
      openProject(p)
    }
  }
  function add(file) {
    if (file) addFiles([file])
  }
  function save() {
    if (!doc?.result?.done) {
      fail('Complete a run to export results.')
      return
    }
    download(
      new Blob([JSON.stringify(doc.result.runs, null, 2)], { type: 'application/json' }),
      project.name + '.json',
    )
  }
  useEffect(() => {
    const narrow = matchMedia('(max-width:960px)')
    const resize = () => { if (narrow.matches) side(false) }
    narrow.addEventListener('change', resize)
    fetch('/health')
      .then((r) => {
        if (!r.ok) throw Error('Local server unavailable.')
        return r.json()
      })
      .then(setHealth)
      .catch(() => { setHealthUnavailable(true); fail('Local server unavailable.') })
    function key(e) {
      if (e.ctrlKey && e.shiftKey && !e.altKey && !e.metaKey && (e.code === 'KeyS' || e.key.toLowerCase() === 's')) {
        e.preventDefault()
        if (!e.repeat) side(value => !value)
        return
      }
      if (e.key === 'Escape') {
        dialog('')
        fail('')
      }
      if (
        e.key === 'n' &&
        !e.ctrlKey &&
        !e.metaKey &&
        !e.altKey &&
        !['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)
      )
        dialog('Add document')
    }
    // Do not import or highlight files dropped outside the dedicated drop zone.
    // Prevent a browser-level file navigation without interfering with text drags.
    function preventOutsideFileNavigation(e) {
      if (!e.defaultPrevented && isFileDrag(e.dataTransfer)) {
        e.preventDefault()
        if (e.type === 'dragover') e.dataTransfer.dropEffect = 'none'
      }
    }
    document.addEventListener('keydown', key)
    document.addEventListener('dragover', preventOutsideFileNavigation)
    document.addEventListener('drop', preventOutsideFileNavigation)
    return () => {
      document.removeEventListener('keydown', key)
      document.removeEventListener('dragover', preventOutsideFileNavigation)
      document.removeEventListener('drop', preventOutsideFileNavigation)
      narrow.removeEventListener('change', resize)
    }
  }, [])
  useEffect(() => {
    if (!projects.some(p => p.docs.some(d => d.review?.length))) return
    function warn(e) { e.preventDefault(); e.returnValue = '' }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [projects])
  async function run() {
    if (running) {
      controller.current.abort()
      return
    }
    start(true)
    fail('')
    go(null)
    tabTo('Result')
    flip(false)
    const abort = new AbortController()
    controller.current = abort
    const form = new FormData()
    form.append('file', doc.file)
    form.append('variant', active)
    if (field) form.append('field', field)
    let result = { runs: {}, count: 0 }
    function commit(next) {
      result = next
      update(id, (p) => ({
        ...p,
        edited: Date.now(),
        docs: p.docs.map((d, i) => (i === index ? { ...d, result: next } : d)),
      }))
    }
    commit(result)
    try {
      const response = await fetch('/extract?stream=true', {
        method: 'POST',
        body: form,
        signal: abort.signal,
      })
      if (!response.ok) {
        const body = await response.json()
        throw Error(typeof body.detail === 'string' ? body.detail : 'Check your document and try again.')
      }
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
      let buffer = ''
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        const lines = (buffer + value).split('\n')
        buffer = lines.pop()
        for (const line of lines) {
          if (!line.trim()) continue
          const e = JSON.parse(line)
          if (e.event === 'start') commit({ ...result, total: e.total, encoding_warning_pages: e.encoding_warning_pages })
          if (e.event === 'error') throw Error(e.message)
          if (e.event === 'field') {
            const details = { ...result.runs[e.variant]?.details, [e.field]: e.result }
            commit({ ...result, count: result.count + 1, runs: { ...result.runs, [e.variant]: { details } } })
          }
          if (e.event === 'complete') {
            commit({ done: true, runs: e.runs })
            log((list) => [{ name: doc.file.name, mode: active, time: Date.now(), runs: e.runs }, ...list])
          }
        }
      }
      if (!result.done) throw Error('Connection ended before extraction finished.')
    } catch (e) {
      if (!result.done)
        commit({
          ...result,
          error: abort.signal.aborted ? 'Stopped. The model may finish its current field.' : e.message,
        })
    } finally {
      start(false)
    }
  }
  const filtered = projects.filter(
    (p) =>
      p.name.toLowerCase().includes(query.toLowerCase()) &&
      (!filter || p.mode === Object.keys(labels)[filter - 1]) &&
      (!period || Date.now() - p.edited < 86400000 * [0, 1, 7, 30][period]),
  )
  const author = (
    <>
      <img className="avatar" src="/workspace-avatar.svg" alt="" width="28" height="28" />
      {name}
    </>
  )
  const periods = ['Edited anytime', 'Last 24 hours', 'Last 7 days', 'Last 30 days']
  const chooseFile = () => picker.current.click()
  const plus = () => dialog('Add document')
  const modelStatus = healthUnavailable ? 'Server unavailable' : health?.ready === true ? 'Model loaded'
    : health?.ready === false ? 'Preview only' : health ? 'Model status unknown' : 'Checking model'
  const modelState = healthUnavailable ? 'unavailable' : health?.ready === true ? 'loaded'
    : health?.ready === false ? 'preview' : 'unknown'
  return (
    <main>
      <input
        hidden
        type="file"
        accept=".txt,.pdf"
        ref={picker}
        onChange={(e) => {
          add(e.target.files[0])
          e.target.value = ''
        }}
      />
      <Sidebar
        expanded={sidebar}
        onToggle={() => side(value => !value)}
        onCollapse={() => side(false)}
        onHome={() => openProject(null)}
        onSearch={() => { openProject(null); find(true) }}
        onSearchFocus={() => { if (project) openProject(null, true); find(false) }}
        onSearchChange={search}
        onSearchSubmit={() => { if (innerWidth < 961) side(false) }}
        searchValue={query}
        onAdd={plus}
        onNavigate={index => {
          if (index === 0) openProject(null)
          else if (index === 4) window.open('/docs', '_blank', 'noopener')
          else dialog(['Home', 'Usage', 'Documents', 'Models', 'API reference', 'Settings'][index])
        }}
        onSample={() => enter(projects.find(p => p.id === 0))}
        onDismiss={() => showCard(false)}
        onAccount={() => dialog('Settings')}
        hasProject={Boolean(project)}
        activeDialog={modal}
        showPromo={card}
        name={name}
        modelLoaded={healthUnavailable ? null : health?.ready ?? null}
      />
      <div className="main">
        {!project ? (
          <>
            <div className="homebar research-bar">
              <div className="research-bar-inner">
                <nav className="research-breadcrumb" aria-label="Breadcrumb">
                  <span><FolderOpen aria-hidden="true" /> Research workspace</span>
                  <ChevronRight aria-hidden="true" />
                  <span aria-current="page">Overview</span>
                </nav>
                <span className={'research-model-status ' + modelState} role="status">
                  <span aria-hidden="true" />{modelStatus}
                </span>
              </div>
            </div>
            <div className="home research-home">
              <header className="research-heading">
                <h1>Research overview</h1>
                <p>Extract, compare and review source-backed clinical protocol data.</p>
              </header>

              <section className="research-intake" aria-labelledby="protocol-heading">
                <h2 id="protocol-heading">Start an analysis</h2>
                <DropZone
                  modelSelector={<Drop
                    label={<>{labels[mode]}<ChevronDown /></>}
                    plain
                    items={Object.values(labels)}
                    onSelect={i => select(Object.keys(labels)[i])}
                  />}
                  onSample={() => enter(sampleRow())}
                  onOpenFiles={addFiles}
                />
              </section>

              <section className="research-pipelines" aria-labelledby="pipelines-heading">
                <div className="research-section-heading">
                  <h2 id="pipelines-heading">
                    Pipelines
                    <span className="research-count" aria-label={filtered.length + ' of ' + projects.length + ' pipelines'}>
                      {filtered.length === projects.length ? projects.length : filtered.length + ' of ' + projects.length}
                    </span>
                  </h2>
                  <button className="black home-create" onClick={plus}>
                    <Plus /> Create pipeline <kbd>n</kbd>
                  </button>
                </div>
                <div className="filters research-filters">
                  <div className="research-filter-group">
                    <Drop
                      label={<><UserRound />{name} (You)</>}
                      items={['Edit profile']}
                      onSelect={() => dialog('Settings')}
                    />
                    <Drop
                      label={<><CalendarPlus />{periods[period]}</>}
                      items={periods}
                      onSelect={limit}
                    />
                    <Drop
                      label={<><Workflow />{filter ? Object.values(labels)[filter - 1] : 'All models'}</>}
                      items={['All models', ...Object.values(labels)]}
                      onSelect={filterBy}
                    />
                  </div>
                  <div className="research-view-controls">
                    <div className="research-search">
                      {searching && (
                        <input
                          autoFocus type="search" aria-label="Search overview pipelines"
                          placeholder="Search pipelines"
                          value={query}
                          onChange={(e) => search(e.target.value)}
                        />
                      )}
                      <button
                        className="outline" title={searching ? 'Close search' : 'Search'}
                        aria-label={searching ? 'Close search' : 'Search'}
                        aria-expanded={searching}
                        onClick={() => {
                          find(!searching)
                          search('')
                        }}
                      >
                        {searching ? <X /> : <Search />}
                        {!searching && <span>Search</span>}
                      </button>
                    </div>
                    <div className="layout" role="group" aria-label="Pipeline view">
                      <button title="List view" aria-label="List view" aria-pressed={!grid} className={!grid ? 'chosen' : ''} onClick={() => layout(false)}>
                        <List />
                      </button>
                      <button title="Grid view" aria-label="Grid view" aria-pressed={grid} className={grid ? 'chosen' : ''} onClick={() => layout(true)}>
                        <LayoutGrid />
                      </button>
                    </div>
                  </div>
                </div>
                <div className={'research-projects ' + (grid ? 'grid' : 'table')}>
                  {!grid && (
                    <div className="tr head">
                      <span>Pipeline</span>
                      <span>Steps</span>
                      <span>Author</span>
                      <span>Files</span>
                      <span>Edited</span>
                      <span className="research-sr-only">Actions</span>
                    </div>
                  )}
                  {filtered.map((p) => (
                    <div className="tr record" key={p.id} onClick={() => enter(p)}>
                      <button className="research-record-name" aria-label={p.name}
                        aria-describedby={p.id === 0 ? "pipeline-sample-label" : undefined} title={p.name}>
                        <FileText aria-hidden="true" />
                        <span>{p.name}</span>
                        {p.id === 0 && <small className="research-sample" id="pipeline-sample-label">Sample</small>}
                      </button>
                      <span className="research-record-step">
                        <Badge />
                      </span>
                      <span className="who">{author}</span>
                      <span className="research-record-files" title={p.id === 0 && !p.docs.length ? 'No files staged; sample available' : undefined}>
                        {p.docs.length}<small className="research-grid-label"> {p.docs.length === 1 ? 'file' : 'files'}</small>
                      </span>
                      <span className="research-record-edited">
                        <small className="research-grid-label">Edited </small>{date(p.edited)}
                      </span>
                      <div className="research-record-menu" onClick={(e) => e.stopPropagation()}>
                        <Drop
                          label={<><Ellipsis aria-hidden="true" /><span className="research-sr-only">Actions for {p.name}</span></>}
                          plain
                          items={p.id === 0 ? ['Open sample'] : ['Open', 'Remove from session']}
                          onSelect={(i) =>
                            i ? setProjects((items) => items.filter((x) => x !== p)) : enter(p)
                          }
                        />
                      </div>
                    </div>
                  ))}
                  {!filtered.length && <p className="research-empty">No matching pipelines.</p>}
                </div>
              </section>
            </div>
          </>
        ) : (
          <>
            <div className="top">
              <button onClick={() => openProject(null)}>Home</button>
              <ChevronRight />
              <strong>{project.name}</strong>
              <div className="steps">
                <button className="active" onClick={() => tabTo('Configure')}>
                  <ScanText />
                  Parse
                  <b className="dot" />
                </button>
                <ChevronRight />
                <button className="outline" onClick={plus}>
                  <Plus />
                  Add
                </button>
              </div>
              <div className="spacer" />
              <Drop
                plain
                label={<Ellipsis />}
                items={['Rename pipeline', 'Run history', 'Open settings']}
                onSelect={(i) => dialog(['Rename pipeline', 'Usage', 'Settings'][i])}
              />
              <button title="Export original results" onClick={save}>
                <Upload />
              </button>
            </div>
            <div className="tools">
              <Drop
                label={
                  <>
                    <FileText />
                    <span>{doc.file.name}</span>
                  </>
                }
                items={project.docs.map((d) => d.file.name)}
                onSelect={choose}
              />
              <button className="outline" onClick={plus}>
                <Plus />
                Add doc
              </button>
              <div className="spacer" />
              <button className="mobile" onClick={() => flip(!mobile)}>
                {mobile ? 'Settings' : 'Document'}
              </button>
              {health?.ready === false ? (
                <button disabled>Preview only</button>
              ) : (
                <button className="black" onClick={run}>
                  {running ? (
                    <>
                      <Square />
                      Stop
                    </>
                  ) : (
                    <>
                      <Play />
                      Run
                    </>
                  )}
                </button>
              )}
            </div>
            <div className={'work ' + (mobile ? 'showdoc' : '')}>
              <React.Suspense fallback={<p>Opening document…</p>}>
                <Viewer key={id + '-' + index} file={doc.file} citation={citation} />
              </React.Suspense>
              <div className="right">
                <div className="tabs">
                  {['Configure', 'Result', 'Review', 'Code'].map((t) => (
                    <button key={t} className={tab === t ? 'active' : ''} onClick={() => tabTo(t)}>
                      {t}
                    </button>
                  ))}
                  <div className="spacer" />
                  <button title="View API code" onClick={() => tabTo('Code')}>
                    <Braces />
                  </button>
                </div>
                <div key={tab} className="content">
                  {tab === 'Configure' ? (
                    <Config
                      mode={active}
                      change={change}
                      settings={settings}
                      setSettings={setSettings}
                      health={health}
                      field={field}
                      setField={setField}
                    />
                  ) : tab === 'Review' ? (
                    <Review key={id + '-' + index} doc={doc} fields={health?.fields || []}
                      title={title} go={(ev) => { go(ev); flip(true) }}
                      setReview={(review) => update(id, (p) => ({ ...p,
                        docs: p.docs.map((d, i) => i === index ? { ...d, review } : d)
                      }))} />
                  ) : tab === 'Code' ? (
                    <Code mode={active} field={field} />
                  ) : doc.result ? (
                    <Result
                      result={doc.result}
                      settings={settings}
                      go={(ev) => {
                        go(ev)
                        flip(true)
                      }}
                      save={save} review={() => tabTo('Review')}
                    />
                  ) : (
                    <p>Run extraction to review fields and source evidence.</p>
                  )}
                </div>
              </div>
            </div>
          </>
        )}
      </div>
      {modal && (
        <div
          className="overlay"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) dialog('')
          }}
        >
          <div className="modal" role="dialog" aria-label={modal}>
            <div className="row">
              <h2>{modal}</h2>
              <button title="Close" onClick={() => dialog('')}>
                <X />
              </button>
            </div>
            {modal === 'Add document' && (
              <>
                <button className="outline" onClick={chooseFile}>
                  <FileUp /> Upload PDF or TXT
                </button>
                <p>Or paste protocol text below. Use only authorized, non-identifiable documents.</p>
                <form
                  onSubmit={(e) => {
                    e.preventDefault()
                    const t = e.target.protocol.value.trim()
                    if (t) add(new File([t], 'Pasted protocol.txt', { type: 'text/plain' }))
                  }}
                >
                  <textarea name="protocol" required placeholder="Paste protocol text…" />
                  <button className="black">Add document</button>
                </form>
              </>
            )}
            {modal === 'Settings' || modal === 'Rename pipeline' ? (
              <form
                onSubmit={(e) => {
                  e.preventDefault()
                  const value = e.target.label.value.trim()
                  if (!value) return
                  if (modal === 'Settings') rename(value)
                  else update(id, (p) => ({ ...p, name: value }))
                  dialog('')
                }}
              >
                <p>{modal === 'Settings' ? 'Display name' : 'Pipeline name'}</p>
                <input
                  name="label"
                  required
                  maxLength="72"
                  defaultValue={modal === 'Settings' ? name : project.name}
                />
                <p>
                  Workspace files and results stay in this tab until you refresh or close it. Export results
                  first.
                </p>
                <button className="black">Save</button>
              </form>
            ) : null}
            {modal === 'Documents' &&
              projects.map((p) => (
                <button className="entry" key={p.id} onClick={() => enter(p)}>
                  <FileText />
                  {p.name}
                </button>
              ))}
            {modal === 'Usage' && (
              <>
                <p>{history.length} completed runs this session. Select a run to download its JSON.</p>
                {history.map((h, i) => (
                  <button
                    key={i}
                    className="entry"
                    onClick={() => download(new Blob([JSON.stringify(h.runs, null, 2)]), 'run.json')}
                  >
                    <History />
                    {h.name} · {labels[h.mode]} · {date(h.time)}
                  </button>
                ))}
              </>
            )}
            {modal === 'Models' && (
              <>
                <p>Local inference · {health?.model}</p>
                {Object.entries(labels).map(([v, l]) => (
                  <button
                    key={v}
                    className="entry"
                    onClick={() => {
                      change(v)
                      dialog('')
                    }}
                  >
                    {v === active ? <Check /> : <Cpu />}
                    {l}
                  </button>
                ))}
                <p>Research prototype. Check all results against the protocol before use.</p>
              </>
            )}
          </div>
        </div>
      )}
      {error && (
        <button className="notice" onClick={() => fail('')}>
          {error}
          <X />
        </button>
      )}
    </main>
  )
  function sampleRow() {
    return projects.find((p) => p.id === 0)
  }
}
createRoot(document.querySelector('#root')).render(<App />)
