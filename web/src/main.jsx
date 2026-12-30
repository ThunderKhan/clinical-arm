import React, { useState, useEffect, useRef } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Search,
  Plus,
  ChevronDown,
  ChevronRight,
  ScanText,
  FileText,
  FolderOpen,
  X,
  UserRound,
  CalendarPlus,
  Workflow,
  List,
  LayoutGrid,
  Ellipsis,
  Play,
  Upload,
  Square,
} from 'lucide-react'
import { download } from './download'
const Viewer = React.lazy(() => import('./Viewer'))
import './style.css'
import Sidebar from './Sidebar'
import DropZone from './DropZone'
import { validateFile, isFileDrag } from './dropFiles'
import Review from './Review'
import ConfigPanel from './ConfigPanel'
import ResultPanel, { ApiCodePanel } from './ResultPanel'
import StudioDialogs from './StudioDialogs'
import { readPreferences, writePreferences, fullName, DEFAULT_AVATAR } from './profile'
import { EmptyState } from './vendor/affectui/empty-state-clean'
import { ThinkingLoader } from './vendor/affectui/thinking-loader-clean'
import { SegmentedControl } from './vendor/affectui/segmented-control-clean'
import { ResizablePanelGroup, ResizablePanel, ResizableHandle } from './vendor/affectui/resizable-clean'
import './workbench.css'
import { WorkbenchDropdown, TooltipButton, WorkspaceTooltipProvider } from './WorkbenchControls'
import './home.css'
import { MODEL_LABELS as labels, ModelLabel } from './ModelBrand'
import { readRunHistory, storeRunHistory, clearRunHistory, combineRunHistory } from './runHistory'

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
function Badge() {
  return (
    <span className="badge">
      <ScanText /> Parse
    </span>
  )
}
function Drop({ label, items, onSelect, plain = false, ariaLabel }) {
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
      <button className={plain ? '' : 'outline'} aria-label={ariaLabel} aria-expanded={open} onClick={() => toggle(!open)}>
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
function App() {
  const [preferences] = useState(readPreferences)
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
  const [settings, setSettings] = useState(preferences.settings),
    [health, setHealth] = useState(null),
    [healthUnavailable, setHealthUnavailable] = useState(false),
    [running, start] = useState(false),
    [error, fail] = useState(''),
    [citation, go] = useState(null)
  const [mode, select] = useState(preferences.mode),
    [field, setField] = useState(''),
    [history, log] = useState([]),
    [rememberHistory, setRememberHistory] = useState(preferences.rememberHistory),
    [historyLoading, setHistoryLoading] = useState(preferences.rememberHistory),
    [historySaveStatus, setHistorySaveStatus] = useState('idle'),
    [profile, setProfile] = useState(preferences.profile)
  const name = fullName(profile)
  const [mobile, flip] = useState(false)
  const picker = useRef(),
    controller = useRef(), historyQueue = useRef(Promise.resolve())
  const active = project?.mode || mode
  function historyTask(task) {
    const next = historyQueue.current.catch(() => {}).then(task)
    historyQueue.current = next
    return next
  }
  useEffect(() => {
    if (!rememberHistory) { setHistoryLoading(false); return }
    let active = true
    setHistoryLoading(true)
    historyTask(readRunHistory).then(rows => {
      if (active) log(current => combineRunHistory(current, rows))
    }).catch(() => { if (active) fail('Could not open saved run history. Runs in this tab are still available.') })
      .finally(() => { if (active) setHistoryLoading(false) })
    return () => { active = false }
  }, [rememberHistory])
  useEffect(() => {
    if (!rememberHistory || historyLoading || !history.length) { setHistorySaveStatus('idle'); return }
    let active = true
    setHistorySaveStatus('saving')
    historyTask(() => storeRunHistory(history)).then(() => { if (active) setHistorySaveStatus('saved') })
      .catch(() => { if (active) { setHistorySaveStatus('error'); fail('Could not save run history. Export your runs before closing this tab.') } })
    return () => { active = false }
  }, [rememberHistory, historyLoading, history])
  async function savePreferences(next) {
    const old = { profile, mode, settings, rememberHistory }
    if (!writePreferences(next)) throw Error('Browser storage is unavailable. Settings were not saved.')
    if (rememberHistory && !next.rememberHistory) {
      try { await historyTask(clearRunHistory) }
      catch { writePreferences(old); throw Error('Could not remove saved runs. Run history remains enabled.') }
    }
    setProfile(next.profile); select(next.mode); setSettings(next.settings)
    setRememberHistory(next.rememberHistory)
    dialog('')
  }
  async function clearHistory() {
    if (running) throw Error('Wait for extraction to finish before clearing history.')
    if (rememberHistory) await historyTask(clearRunHistory)
    log([])
  }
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
      fail('Select a nonempty PDF or UTF-8 TXT file, up to 25 MiB.')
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
      fail('Run extraction to export results as JSON.')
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
      if (e.defaultPrevented) return
      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === 'k') {
        if (document.querySelector('[role=dialog]')) return
        e.preventDefault()
        if (!e.repeat) {
          openProject(null)
          find(true)
          requestAnimationFrame(() => document.querySelector('input[aria-label="Search overview pipelines"]')?.focus())
        }
        return
      }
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
        !['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName) &&
        !document.querySelector('[role=dialog]')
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
            log((list) => [{ id: crypto.randomUUID(), name: doc.file.name, mode: active, time: Date.now(), runs: e.runs }, ...list])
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
      <img className="avatar" src={profile.avatar || DEFAULT_AVATAR} alt="" width="28" height="28" />
      {name}
    </>
  )
  const periods = ['Edited anytime', 'Last 24 hours', 'Last 7 days', 'Last 30 days']
  const chooseFile = () => picker.current.click()
  const plus = () => dialog('Add document')
  const modelStatus = healthUnavailable ? 'Server unavailable' : health?.ready === true ? 'Model loaded'
    : health?.ready === false ? 'Preview only' : health ? 'Model status unknown' : 'Checking model'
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
        avatar={profile.avatar || DEFAULT_AVATAR}
        modelLoaded={healthUnavailable ? null : health?.ready ?? null}
      />
      <div className="main">
        {!project ? (
          <>
            <div className="home research-home">
              <header className="research-heading">
                <h1>Research overview</h1>
                <p>Extract, compare and review source-backed clinical protocol data.</p>
              </header>

              <section className="research-intake" aria-labelledby="protocol-heading">
                <h2 id="protocol-heading">Start an analysis</h2>
                <DropZone
                  modelSelector={<Drop
                    label={<><ModelLabel model={mode} /><ChevronDown /></>}
                    plain
                    items={Object.keys(labels).map(key => <ModelLabel model={key} key={key} />)}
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
                      label={filter ? <ModelLabel model={Object.keys(labels)[filter - 1]} /> : <><Workflow />All models</>}
                      items={['All models', ...Object.keys(labels).map(key => <ModelLabel model={key} key={key} />)]}
                      onSelect={filterBy}
                    />
                  </div>
                  <div className="research-view-controls">
                    <div className="research-search">
                      {searching && (
                        <input
                          autoFocus type="search" aria-label="Search overview pipelines"
                          placeholder="Search pipelines by name"
                          value={query}
                          onChange={(e) => search(e.target.value)}
                        />
                      )}
                      <button
                        className="outline" title={searching ? 'Close search' : 'Search (Ctrl+K)'}
                        aria-keyshortcuts={searching ? undefined : 'Control+K Meta+K'}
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
                          items={p.id === 0 ? ['Open sample'] : ['Open', 'Remove pipeline from session']}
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
            <div className="top workbench-top">
              <nav className="workbench-breadcrumb" aria-label="Pipeline breadcrumb">
                <button onClick={() => openProject(null)}><FolderOpen aria-hidden="true" /> Home</button>
                <ChevronRight aria-hidden="true" />
                <strong aria-current="page" title={project.name}>{project.name}</strong>
              </nav>
              <div className="workbench-header-actions">
                <WorkbenchDropdown
                  plain
                  ariaLabel="Pipeline actions"
                  label={<Ellipsis />}
                  items={['Rename pipeline', 'Run history', 'Open settings']}
                  onSelect={i => dialog(['Rename pipeline', 'Usage', 'Settings'][i])}
                />
                <TooltipButton label="Export original results" disabled={!doc?.result?.done} onClick={save}><Upload /></TooltipButton>
              </div>
            </div>
            <div className="tools workbench-tools">
              <div className="workbench-document-select">
                <WorkbenchDropdown
                  label={<><FileText /><span>{doc.file.name}</span></>}
                  ariaLabel={doc.file.name} selectedIndex={index}
                  items={project.docs.map(d => d.file.name)}
                  onSelect={choose}
                />
                <button className="outline" onClick={plus}><Plus /> Add doc</button>
              </div>
              <div className="spacer" />
              <div className="workbench-run-actions">
                <button className="mobile" onClick={() => flip(!mobile)} aria-pressed={mobile}>
                  {mobile ? 'Analysis' : 'Document'}
                </button>
                {running ? <button className="black" title="Stop receiving extraction results" onClick={run}><Square /> Stop</button>
                  : health?.ready === true ? <button className="black" title="Extract fields from the current document" onClick={run}><Play /> Run</button>
                  : <button disabled title={modelStatus}>{health?.ready === false ? 'Preview only' : modelStatus}</button>}
              </div>
            </div>
            <ResizablePanelGroup direction="horizontal" className={'work workbench-group' + (mobile ? ' showdoc' : '')}>
              <ResizablePanel id="workbench-document" className="workbench-document-panel" defaultSize={55} minSize={30} maxSize={70}>
                <React.Suspense fallback={<EmptyState title="Opening document" text={<ThinkingLoader phases={['Opening document…']} phase={0} variant="plain" />} bare tall />}>
                  <Viewer key={id + '-' + index} file={doc.file} citation={citation} />
                </React.Suspense>
              </ResizablePanel>
              <ResizableHandle className="workbench-handle" withHandle aria-label="Resize document and analysis panels" />
              <ResizablePanel id="workbench-analysis" className="right workbench-analysis-panel" defaultSize={45} minSize={30} maxSize={70}>
                <div className="workbench-tabbar">
                  <SegmentedControl
                    aria-label="Analysis view" kind="tabs" variant="tray" size="md" fullWidth
                    value={tab} onChange={tabTo}
                    options={['Configure', 'Result', 'Review', 'Code'].map(t => ({ value: t, label: t, controls: 'workbench-tab-panel' }))}
                  />
                </div>
                <div id="workbench-tab-panel" className="content workbench-content" role="tabpanel" aria-label={tab} key={tab}>
                  {tab === 'Configure' ? (
                    <ConfigPanel mode={active} change={change} settings={settings} setSettings={setSettings}
                      health={health} field={field} setField={setField} labels={labels} title={title} />
                  ) : tab === 'Review' ? (
                    <Review key={id + '-' + index} doc={doc} fields={health?.fields || []}
                      title={title} go={ev => { go(ev); flip(true) }}
                      setReview={review => update(id, p => ({ ...p,
                        docs: p.docs.map((d, i) => i === index ? { ...d, review } : d)
                      }))} />
                  ) : tab === 'Code' ? (
                    <ApiCodePanel mode={active} field={field} />
                  ) : doc.result ? (
                    <ResultPanel result={doc.result} settings={settings}
                      go={ev => { go(ev); flip(true) }} save={save} review={() => tabTo('Review')}
                      labels={labels} title={title} />
                  ) : (
                    <EmptyState title="No extraction results yet"
                      text="Run extraction to review fields and source evidence."
                      icon={<ScanText />}
                      action={<button className="outline" onClick={() => tabTo('Configure')}>Configure extraction</button>} />
                  )}
                </div>
              </ResizablePanel>
            </ResizablePanelGroup>
          </>
        )}
      </div>
      {modal && <StudioDialogs
        modal={modal} dialog={dialog} chooseFile={chooseFile} add={add}
        name={name} project={project} update={update} id={id}
        profile={profile} mode={mode} settings={settings} rememberHistory={rememberHistory}
        savePreferences={savePreferences} historyLoading={historyLoading} historySaveStatus={historySaveStatus} clearHistory={clearHistory} running={running}
        projects={projects} enter={enter} history={history} labels={labels} date={date}
        download={download} health={health} active={active} change={change}
      />}
      {error && (
        <button className="notice" aria-label={'Dismiss error: ' + error} onClick={() => fail('')}>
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
createRoot(document.querySelector('#root')).render(<WorkspaceTooltipProvider><App /></WorkspaceTooltipProvider>)
