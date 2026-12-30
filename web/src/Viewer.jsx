import { download } from './download'
import React, { useEffect, useId, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Download, FileText, Minus, Plus, PanelLeftOpen, Search, X } from 'lucide-react'
import * as Popover from '@radix-ui/react-popover'
import { getDocument, GlobalWorkerOptions } from 'pdfjs-dist/legacy/build/pdf.mjs'
import worker from 'pdfjs-dist/legacy/build/pdf.worker.min.mjs?url'
GlobalWorkerOptions.workerSrc = worker

// Search the text actually extracted by PDF.js. Keep its whitespace and line
// breaks, then normalize whitespace and case for literal, non-overlapping matches.
const searchable = text => text.toLowerCase().replace(/\s+/g, ' ').trim()
const pageText = items => searchable(items.map(item => typeof item.str === 'string'
  ? item.str + (item.hasEOL ? '\n' : '') : '').join(''))
function matchCount(text, term) {
  if (!term) return 0
  let count = 0, offset = 0, position
  while ((position = text.indexOf(term, offset)) !== -1) {
    count++
    offset = position + term.length
  }
  return count
}
const emptyFind = { term: '', status: 'idle', pages: [], total: 0, textPages: 0, unreadablePages: 0, pageCount: 0 }

function Page({ pdf, num, width, root, quote }) {
  const el = useRef(),
    canvas = useRef()
  const [ratio, setRatio] = useState(792 / 612),
    [visible, show] = useState(false),
    [boxes, mark] = useState([])
  useEffect(() => {
    const watch = new IntersectionObserver(([item]) => show(item.isIntersecting), {
      root: root.current,
      rootMargin: '400px',
    })
    watch.observe(el.current)
    return () => watch.disconnect()
  }, [root])
  useEffect(() => {
    if (!visible || !width) return
    let task,
      closed = false
    async function paint() {
      const page = await pdf.getPage(num)
      if (closed) return
      const view = page.getViewport({ scale: width / page.getViewport({ scale: 1 }).width })
      setRatio(view.height / width)
      const node = canvas.current,
        scale = Math.min(2, window.devicePixelRatio || 1, 2400 / Math.max(view.width, view.height))
      node.width = view.width * scale
      node.height = view.height * scale
      task = page.render({
        canvasContext: node.getContext('2d'),
        viewport: view,
        transform: [scale, 0, 0, scale, 0, 0],
      })
      await task.promise
      if (closed || !quote) return
      const { items } = await page.getTextContent()
      if (closed) return
      const compact = (s) => s.replace(/\s/g, '')
      const all = items.map((i) => compact(i.str)).join(''),
        q = compact(quote)
      let start = all.indexOf(q),
        offset = 0
      if (start < 0 || start !== all.lastIndexOf(q) || view.rotation) return
      const hits = []
      for (const item of items) {
        const end = offset + compact(item.str).length
        if (end > start && offset < start + q.length && item.width) {
          const [x, y] = view.convertToViewportPoint(item.transform[4], item.transform[5])
          hits.push({
            left: x,
            top: y - item.height * view.scale,
            width: item.width * view.scale,
            height: item.height * view.scale * 1.2,
          })
        }
        offset = end
      }
      mark(hits)
    }
    mark([])
    paint().catch((e) => {
      if (!closed) console.warn(e.name)
    })
    return () => {
      closed = true
      task?.cancel()
    }
  }, [visible, pdf, num, width, quote])
  useEffect(() => {
    if (boxes.length) el.current.querySelector('mark')?.scrollIntoView({ block: 'center' })
  }, [boxes])
  return (
    <div className="sheet" ref={el} data-page={num} style={{ width, height: width * ratio }}>
      {visible && <canvas ref={canvas} role="img" aria-label={`PDF page ${num}`} />}
      {boxes.map((b, i) => (
        <mark key={i} style={b} />
      ))}
    </div>
  )
}

export default function Viewer({ file, citation }) {
  const root = useRef(), pageTrigger = useRef(), pageMenu = useRef()
  const pageMenuId = useId()
  const findId = useId(), findInput = useRef(null)
  const textCache = useRef({ pdf: null, pages: new Map() })
  const [pdf, setPDF] = useState(null),
    [txt, setText] = useState(null),
    [error, fail] = useState('')
  const [width, resize] = useState(0),
    [zoom, setZoom] = useState(100),
    [current, setPage] = useState(1),
    [nav, toggle] = useState(false)
  const [findOpen, setFindOpen] = useState(false),
    [findQuery, setFindQuery] = useState(''),
    [findResult, setFindResult] = useState(emptyFind),
    [selectedMatchPage, setSelectedMatchPage] = useState(null)
  useEffect(() => {
    setPDF(null)
    setText(null)
    fail('')
    setPage(1)
    toggle(false)
    setFindOpen(false)
    setFindQuery('')
    setFindResult(emptyFind)
    setSelectedMatchPage(null)
    textCache.current = { pdf: null, pages: new Map() }
    const observer = new ResizeObserver(([e]) => resize(e.contentRect.width))
    observer.observe(root.current)
    let closed = false,
      task
    file
      .arrayBuffer()
      .then(async (data) => {
        if (closed) return
        if (file.name.toLowerCase().endsWith('.pdf')) {
          task = getDocument({ data, isEvalSupported: false })
          const doc = await task.promise
          if (!closed) setPDF(doc)
        } else setText(new TextDecoder('utf-8', { fatal: true }).decode(data))
      })
      .catch(() => {
        if (!closed) fail('Unable to preview this document. Choose an unlocked PDF or UTF-8 text file.')
      })
    return () => {
      closed = true
      observer.disconnect()
      task?.destroy()
    }
  }, [file])
  const count = pdf?.numPages || 1
  const ready = Boolean(pdf) || txt !== null
  const fileType = file.name.toLowerCase().endsWith('.pdf') ? 'PDF' : 'TXT'
  const previewStatus = error ? 'Preview unavailable' : pdf ? `${fileType} · ${count} ${count === 1 ? 'page' : 'pages'}`
    : txt !== null ? 'Text document' : `Opening ${fileType}…`
  const term = searchable(findQuery)
  useEffect(() => {
    if (!findOpen || !ready || !term) {
      setFindResult(emptyFind)
      setSelectedMatchPage(null)
      return
    }
    let cancelled = false
    setFindResult({ ...emptyFind, term, status: 'searching' })
    setSelectedMatchPage(null)
    // Wait briefly for typing to settle. Each awaited PDF.js operation is
    // followed by a cancellation check, so old searches/documents cannot win.
    const timer = window.setTimeout(async () => {
      const pages = [], pageCount = pdf?.numPages || 1
      let total = 0, textPages = 0, unreadablePages = 0
      if (pdf && textCache.current.pdf !== pdf) textCache.current = { pdf, pages: new Map() }
      const cache = textCache.current.pages
      for (let num = 1; num <= pageCount; num++) {
        if (cancelled) return
        let text
        try {
          if (!pdf) text = searchable(txt ?? '')
          else if (cache.has(num)) text = cache.get(num)
          else {
            const page = await pdf.getPage(num)
            if (cancelled) return
            const content = await page.getTextContent()
            if (cancelled) return
            text = pageText(content.items)
            cache.set(num, text)
          }
        } catch {
          if (cancelled) return
          unreadablePages++
          continue
        }
        if (text) textPages++
        const matches = matchCount(text, term)
        if (matches) { pages.push({ page: num, matches }); total += matches }
      }
      if (!cancelled) setFindResult({ term, status: 'complete', pages, total, textPages, unreadablePages, pageCount })
    }, 250)
    return () => { cancelled = true; window.clearTimeout(timer) }
  }, [findOpen, term, ready, pdf, txt, file])
  function jump(page) {
    root.current.querySelector('[data-page="' + page + '"]')?.scrollIntoView({ block: 'start' })
  }
  const result = findResult.term === term ? findResult : { ...emptyFind, status: term ? 'searching' : 'idle' }
  const resultIndex = result.pages.findIndex(hit => hit.page === selectedMatchPage)
  function selectMatchPage(page) {
    setSelectedMatchPage(page)
    jump(page)
  }
  function stepMatchPage(direction) {
    const index = resultIndex < 0 ? direction > 0 ? 0 : result.pages.length - 1 : resultIndex + direction
    const hit = result.pages[index]
    if (hit) selectMatchPage(hit.page)
  }
  const canPreviousMatch = result.pages.length > 0 && resultIndex !== 0
  const canNextMatch = result.pages.length > 0 && resultIndex !== result.pages.length - 1
  const emptyTextPages = result.pageCount - result.textPages - result.unreadablePages
  let findSummary = 'Enter a word or phrase to find matching pages.'
  if (result.status === 'searching' && term) findSummary = 'Searching local document text…'
  else if (result.status === 'complete') {
    if (result.unreadablePages === result.pageCount) findSummary = 'Document text could not be read.'
    else if (!result.textPages) findSummary = 'No searchable text found in the readable pages.'
    else if (!result.total) findSummary = 'No matches in the extracted text.'
    else findSummary = `${result.total} ${result.total === 1 ? 'match' : 'matches'} on ${result.pages.length} ${result.pages.length === 1 ? 'page' : 'pages'}`
  }
  if (resultIndex >= 0) findSummary += ` · Page ${selectedMatchPage} selected`
  function openFind(value) {
    if (value) toggle(false)
    setFindOpen(value)
  }
  function findShortcut(e) {
    // Scope the shortcut to the viewer, not the entire application.
    if (ready && (e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'f') {
      e.preventDefault()
      e.stopPropagation()
      if (findOpen) findInput.current?.focus()
      else openFind(true)
    }
  }
  useEffect(() => {
    if (citation && width) jump(citation.page)
  }, [citation, pdf, width])
  useEffect(() => {
    if (!nav) return
    const closeOutside = e => {
      if (!pageMenu.current?.contains(e.target) && !pageTrigger.current?.contains(e.target)) toggle(false)
    }
    const selected = pageMenu.current?.querySelector('[aria-current="page"]') || pageMenu.current?.querySelector('button')
    selected?.focus({ preventScroll: true })
    document.addEventListener('pointerdown', closeOutside)
    return () => document.removeEventListener('pointerdown', closeOutside)
  }, [nav])
  function closePageMenu() {
    toggle(false)
    pageTrigger.current?.focus({ preventScroll: true })
  }
  function menuKey(e) {
    if (e.key === 'Escape' && nav) {
      e.preventDefault()
      e.stopPropagation()
      closePageMenu()
    }
  }
  function track() {
    const top = root.current.scrollTop + root.current.clientHeight * 0.4
    let n = 1
    for (const node of root.current.children) {
      if (node.offsetTop > top) break
      n = Number(node.dataset.page) || 1
    }
    setPage(n)
  }
  const size = Math.max(220, (width * 0.9 * zoom) / 100)
  return (
    <div className="viewer workbench-viewer" onKeyDown={findShortcut}>
      <header className="viewer-heading">
        <div className="viewer-identity">
          <span className="viewer-file-icon"><FileText aria-hidden="true" /></span>
          <div className="viewer-file-label">
            <h2>Document preview</h2>
            <p title={file.name}>{file.name}</p>
          </div>
        </div>
        <span className={'viewer-preview-status' + (error ? ' is-error' : '')} role="status">{previewStatus}</span>
      </header>
      <div className="scroll" ref={root} onScroll={track} tabIndex={0} role="region" aria-label="Document pages">
        {error ? (
          <p className="viewer-message" role="alert">{error}</p>
        ) : pdf ? (
          Array.from({ length: count }, (_, i) => (
            <Page
              key={i}
              pdf={pdf}
              num={i + 1}
              width={size}
              root={root}
              quote={citation?.page === i + 1 ? citation.snippet : null}
            />
          ))
        ) : txt !== null ? (
          <div data-page="1" className="sheet text" style={{ width: size, fontSize: (16 * zoom) / 100 }}>
            {txt}
          </div>
        ) : (
          <p className="viewer-message">Loading document…</p>
        )}
      </div>
      <div className="viewer-controls-dock" onKeyDown={menuKey}>
        {nav && (
          <div ref={pageMenu} id={pageMenuId} className="jump" role="group" aria-label="Choose page">
            {Array.from({ length: count }, (_, i) => (
              <button type="button" key={i} aria-current={current === i + 1 ? 'page' : undefined}
                onClick={() => { jump(i + 1); closePageMenu() }}>
                Page {i + 1}
              </button>
            ))}
          </div>
        )}
        <div className="floating viewer-toolbar" role="group" aria-label="Document controls">
          <div className="viewer-page-controls" role="group" aria-label="Page navigation">
            <button ref={pageTrigger} type="button" title="Go to page" aria-label="Go to page"
              aria-expanded={nav} aria-controls={nav ? pageMenuId : undefined} disabled={!ready} onClick={() => toggle(!nav)}>
              <PanelLeftOpen aria-hidden="true" />
            </button>
            <button type="button" title="Previous page" aria-label="Previous page" disabled={!ready || current <= 1} onClick={() => jump(current - 1)}>
              <ChevronLeft aria-hidden="true" />
            </button>
            <span className="viewer-page-counter">{ready ? `${current} / ${count}` : '— / —'}</span>
            <button type="button" title="Next page" aria-label="Next page" disabled={!ready || current >= count} onClick={() => jump(current + 1)}>
              <ChevronRight aria-hidden="true" />
            </button>
          </div>
          <div className="viewer-zoom-controls" role="group" aria-label="Zoom controls">
            <button type="button" title="Zoom out" aria-label="Zoom out" disabled={!ready || zoom <= 50} onClick={() => setZoom(zoom - 10)}>
              <Minus aria-hidden="true" />
            </button>
            <button type="button" title="Fit to width" aria-label="Fit to width" className="viewer-zoom-value" disabled={!ready} onClick={() => setZoom(100)}>
              {zoom}%
            </button>
            <button type="button" title="Zoom in" aria-label="Zoom in" disabled={!ready || zoom >= 220} onClick={() => setZoom(zoom + 10)}>
              <Plus aria-hidden="true" />
            </button>
          </div>
          <div className="viewer-file-controls" role="group" aria-label="Document actions">
            <Popover.Root open={findOpen} onOpenChange={openFind} modal={false}>
              <Popover.Trigger asChild>
                <button type="button" title="Find in document" aria-label="Find in document" disabled={!ready}>
                  <Search aria-hidden="true" />
                </button>
              </Popover.Trigger>
              <Popover.Portal>
                <Popover.Content className="viewer-find-popover" aria-label="Find in document" side="top" align="end"
                  sideOffset={8} collisionPadding={12} onOpenAutoFocus={e => { e.preventDefault(); findInput.current?.focus() }}>
                  <div className="viewer-find-heading">
                    <h3>Find in document</h3>
                    <Popover.Close asChild><button type="button" title="Close find" aria-label="Close find"><X aria-hidden="true" /></button></Popover.Close>
                  </div>
                  <label className="viewer-find-field" htmlFor={findId}>
                    <Search aria-hidden="true" />
                    <input ref={findInput} id={findId} type="search" aria-label="Find text" placeholder="Find a word or phrase…"
                      value={findQuery} onChange={e => setFindQuery(e.target.value)} autoComplete="off" spellCheck={false}
                      onKeyDown={e => {
                        if (e.key === 'Enter') {
                          e.preventDefault()
                          if (e.shiftKey ? canPreviousMatch : canNextMatch) stepMatchPage(e.shiftKey ? -1 : 1)
                        }
                      }} />
                  </label>
                  <div className="viewer-find-summary-row">
                    <div className="viewer-find-summary" role="status" aria-live="polite">{findSummary}</div>
                    <div className="viewer-find-navigation" role="group" aria-label="Matching page navigation">
                      <button type="button" title="Previous matching page" aria-label="Previous matching page" disabled={!canPreviousMatch} onClick={() => stepMatchPage(-1)}><ChevronLeft aria-hidden="true" /></button>
                      <button type="button" title="Next matching page" aria-label="Next matching page" disabled={!canNextMatch} onClick={() => stepMatchPage(1)}><ChevronRight aria-hidden="true" /></button>
                    </div>
                  </div>
                  {result.pages.length > 0 && <div className="viewer-find-results" role="group" aria-label="Matching pages">
                    {result.pages.map(hit => <button type="button" key={hit.page} aria-current={selectedMatchPage === hit.page ? 'page' : undefined}
                      onClick={() => selectMatchPage(hit.page)}>
                      <strong>Page {hit.page}</strong><span>{hit.matches} {hit.matches === 1 ? 'match' : 'matches'}</span>
                      <ChevronRight aria-hidden="true" />
                    </button>)}
                  </div>}
                  {result.status === 'complete' && (emptyTextPages > 0 || result.unreadablePages > 0) && <p className="viewer-find-note">
                    {emptyTextPages > 0 && `${emptyTextPages} ${emptyTextPages === 1 ? 'page has' : 'pages have'} no extractable text. `}
                    {result.unreadablePages > 0 && `${result.unreadablePages} ${result.unreadablePages === 1 ? 'page could' : 'pages could'} not be read. `}
                    {pdf && emptyTextPages > 0 && 'Scanned pages require OCR, which is not available in this viewer.'}
                  </p>}
                  <p className="viewer-find-note viewer-find-footer">Search uses extracted text only. Matching pages are listed; amber marks remain evidence citations.</p>
                </Popover.Content>
              </Popover.Portal>
            </Popover.Root>
            <button type="button" title="Download document" aria-label="Download document" onClick={() => download(file, file.name)}>
              <Download aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
