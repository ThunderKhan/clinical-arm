import { download } from './download'
import React, { useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Download, Minus, Plus, PanelLeftOpen } from 'lucide-react'
import { getDocument, GlobalWorkerOptions } from 'pdfjs-dist/legacy/build/pdf.mjs'
import worker from 'pdfjs-dist/legacy/build/pdf.worker.min.mjs?url'
GlobalWorkerOptions.workerSrc = worker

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
      {visible && <canvas ref={canvas} />}
      {boxes.map((b, i) => (
        <mark key={i} style={b} />
      ))}
    </div>
  )
}

export default function Viewer({ file, citation }) {
  const root = useRef()
  const [pdf, setPDF] = useState(null),
    [txt, setText] = useState(''),
    [error, fail] = useState('')
  const [width, resize] = useState(0),
    [zoom, setZoom] = useState(100),
    [current, setPage] = useState(1),
    [nav, toggle] = useState(false)
  useEffect(() => {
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
  function jump(page) {
    root.current.querySelector('[data-page="' + page + '"]')?.scrollIntoView({ block: 'start' })
  }
  useEffect(() => {
    if (citation && width) jump(citation.page)
  }, [citation, pdf, width])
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
    <div className="viewer">
      <div className="scroll" ref={root} onScroll={track}>
        {error ? (
          <p>{error}</p>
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
        ) : txt ? (
          <div data-page="1" className="sheet text" style={{ width: size, fontSize: (16 * zoom) / 100 }}>
            {txt}
          </div>
        ) : (
          <p>Loading document…</p>
        )}
      </div>
      {nav && (
        <div className="jump">
          {Array.from({ length: count }, (_, i) => (
            <button
              key={i}
              onClick={() => {
                jump(i + 1)
                toggle(false)
              }}
            >
              Page {i + 1}
            </button>
          ))}
        </div>
      )}
      <div className="floating">
        <button title="Go to page" onClick={() => toggle(!nav)}>
          <PanelLeftOpen />
        </button>
        <i />
        <button title="Previous page" disabled={current <= 1} onClick={() => jump(current - 1)}>
          <ChevronLeft />
        </button>
        <span>{current}</span> / {count}
        <button title="Next page" disabled={current >= count} onClick={() => jump(current + 1)}>
          <ChevronRight />
        </button>
        <i />
        <button title="Zoom out" disabled={zoom <= 50} onClick={() => setZoom(zoom - 10)}>
          <Minus />
        </button>
        <button title="Fit to width" onClick={() => setZoom(100)}>
          {zoom}%
        </button>
        <button title="Zoom in" disabled={zoom >= 220} onClick={() => setZoom(zoom + 10)}>
          <Plus />
        </button>
        <i />
        <button title="Download document" onClick={() => download(file, file.name)}>
          <Download />
        </button>
      </div>
    </div>
  )
}
