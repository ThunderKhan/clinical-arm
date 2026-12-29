import React, { useEffect, useState } from 'react'
import { download } from './download'
import './review.css'

const display = (v) => (Array.isArray(v) ? v.join('\n') : String(v))
const clean = (s) => s.trim().replace(/\s+/g, ' ')
const format = 'clinical-arm-review/1'

function validEvent(event, fields, pages) {
  if (
    !event ||
    !fields.includes(event.field) ||
    !['accepted', 'corrected', 'unknown', 'reopened'].includes(event.action) ||
    typeof event.time !== 'string' ||
    typeof event.note !== 'string' ||
    !Array.isArray(event.evidence)
  )
    return false
  if (['unknown', 'reopened'].includes(event.action))
    return event.value === 'unknown' && event.evidence.length === 0
  return (
    typeof event.value === 'string' &&
    !!event.value.trim() &&
    event.value !== 'unknown' &&
    event.evidence.length > 0 &&
    event.evidence.every(
      (e) =>
        Number.isInteger(e.page) &&
        typeof e.snippet === 'string' &&
        !!e.snippet.trim() &&
        pages[e.page - 1]?.includes(e.snippet),
    )
  )
}

export function EncodingWarning({ pages }) {
  if (!pages?.length) return null
  return (
    <p role="alert">
      Unreadable characters on pages {pages.join(', ')}. Check these pages in the original document before accepting values.
    </p>
  )
}

function Editor({ field, item, current, source, commit, title, go, variant, run }) {
  const [value, setValue] = useState(current?.value || display(item.value))
  const [quotes, setQuotes] = useState(current?.evidence || item.evidence)
  const [note, setNote] = useState('')
  const [page, setPage] = useState(quotes[0]?.page || 1)
  const [query, search] = useState('')
  const [quote, select] = useState('')
  const pages = source.pages
  const matches = pages.flatMap((s, i) =>
    s.toLowerCase().includes(query.trim().toLowerCase()) ? [i + 1] : [],
  )
  const text = pages[page - 1] || ''
  const offset = text.toLowerCase().indexOf(query.trim().toLowerCase())
  function decision(action) {
    const empty = ['unknown', 'reopened'].includes(action)
    return {
      field,
      action,
      time: new Date().toISOString(),
      note: note.trim(),
      value: empty ? 'unknown' : value.trim(),
      evidence: empty ? [] : quotes,
      origin: run
        ? {
            variant,
            model: run.model,
            revision: run.revision,
            pipeline: run.pipeline,
            adapter: run.adapter_sha256,
            suggestion: item,
          }
        : null,
    }
  }
  const identical =
    value.trim() === display(item.value) && JSON.stringify(quotes) === JSON.stringify(item.evidence)
  const action = identical ? 'accepted' : 'corrected'
  const allowed = validEvent(decision(action), [field], pages)
  return (
    <div className="editor">
      <strong>{title(field)}</strong>
      <p className="copy">Suggestion · {display(item.value)}</p>
      <small>{item.status.replaceAll('_', ' ')}</small>
      <label>
        Reviewed value
        <textarea rows="3" value={value} onChange={(e) => setValue(e.target.value)} />
      </label>
      {quotes.map((ev, i) => (
        <div className="evidence-line" key={i}>
          <button className="citation" onClick={() => go(ev)}>
            Page {ev.page} · {ev.snippet}
          </button>
          <button
            aria-label={'Remove quote ' + (i + 1)}
            onClick={() => setQuotes(quotes.filter((_, j) => j !== i))}
          >
            ×
          </button>
        </div>
      ))}
      {source.suggestions?.[field]?.length > 0 && (
        <details>
          <summary>Review source fragments ({source.suggestions[field].length})</summary>
          <p>Check numbering, thresholds and page breaks. Fragments can be incomplete. Adding a quote leaves the reviewed value unchanged.</p>
          {source.suggestions[field].map((ev,i) => (
            <div className="evidence-line" key={i}>
              <button className="citation" onClick={() => go(ev)}>Page {ev.page} · {ev.snippet}</button>
              <button disabled={quotes.some(q => q.page === ev.page && q.snippet === ev.snippet)}
                onClick={() => setQuotes([...quotes,ev])}>Add quote</button>
            </div>
          ))}
        </details>
      )}
      <details open={!quotes.length}>
        <summary>Find supporting text</summary>
        <input
          type="search"
          placeholder="Search the document"
          value={query}
          onChange={(e) => {
            const q = e.target.value
            search(q)
            const i = pages.findIndex((p) => p.toLowerCase().includes(q.trim().toLowerCase()))
            if (i >= 0) setPage(i + 1)
            select('')
          }}
        />
        <select
          aria-label="Source page"
          value={page}
          onChange={(e) => {
            setPage(+e.target.value)
            select('')
          }}
        >
          {matches.length ? (
            matches.map((n) => (
              <option key={n} value={n}>
                Page {n}
              </option>
            ))
          ) : (
            <option>No matching pages</option>
          )}
        </select>
        {matches.length > 0 && (
          <>
            <p>
              Select text below or paste an exact quote from this page. Check numbers and symbols against the
              PDF.
            </p>
            <div
              className="source-text"
              key={page + query}
              onMouseUp={() => select(clean(window.getSelection().toString()))}
            >
              {text.slice(0, offset)}
              <mark
                ref={(el) => {
                  if (el && query) el.parentElement.scrollTop = el.offsetTop - 40
                }}
              >
                {text.slice(offset, offset + query.trim().length)}
              </mark>
              {text.slice(offset + query.trim().length)}
            </div>
            <textarea
              aria-label="Source quotation"
              placeholder="Exact quotation"
              value={quote}
              onChange={(e) => select(e.target.value)}
            />
            <button
              className="outline"
              disabled={
                !clean(quote) ||
                !text.includes(clean(quote)) ||
                quotes.some((q) => q.page === page && q.snippet === clean(quote))
              }
              onClick={() => {
                setQuotes([...quotes, { page, snippet: clean(quote) }])
                select('')
              }}
            >
              Attach quote
            </button>
          </>
        )}
      </details>
      <label>
        Review note
        <input
          value={note}
          placeholder="Reason for your decision"
          onChange={(e) => setNote(e.target.value)}
        />
      </label>
      {!allowed && <p>To save a value, supply a value and at least one exact source quote.</p>}
      <div className="actions">
        <button className="black" disabled={!allowed} onClick={() => commit(decision(action))}>
          {identical ? 'Accept value' : 'Save correction'}
        </button>
        <button className="outline" onClick={() => commit(decision('unknown'))}>
          Mark unknown
        </button>
        {current && <button onClick={() => commit(decision('reopened'))}>Reopen</button>}
      </div>
    </div>
  )
}

export default function Review({ doc, fields, title, go, setReview }) {
  const [source, setSource] = useState(null)
  const [error, fail] = useState('')
  const [filter, show] = useState('Pending')
  const [focus, open] = useState(null)
  const [choice, choose] = useState('v3')
  const history = doc.review || []
  const variants = doc.result?.done ? Object.keys(doc.result.runs) : []
  const variant = variants.includes(choice) ? choice : variants[0]
  const run = variant && doc.result.runs[variant]
  const keys = ['nct_id', ...fields]
  const latest = Object.fromEntries(history.map((e) => [e.field, e]))
  const resolved = Object.fromEntries(Object.entries(latest).filter(([, e]) => e.action !== 'reopened'))
  const pending = keys.filter((f) => !resolved[f])
  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      const form = new FormData()
      form.append('file', doc.file)
      const res = await fetch('/source', { method: 'POST', body: form, signal: controller.signal })
      const data = await res.json()
      if (!res.ok) throw Error(data.detail)
      const hash = await crypto.subtle.digest('SHA-256', await doc.file.arrayBuffer())
      setSource({
        ...data,
        hash: Array.from(new Uint8Array(hash), (b) => b.toString(16).padStart(2, '0')).join(''),
      })
    }
    load().catch((e) => {
      if (!controller.signal.aborted) fail(e.message)
    })
    return () => controller.abort()
  }, [doc.file])
  function save() {
    const record = {
      format,
      document: doc.file.name,
      sha256: source.hash,
      pending,
      history,
      reviewed: Object.fromEntries(Object.entries(resolved).map(([f, e]) => [f, e.value])),
    }
    download(
      new Blob([JSON.stringify(record, null, 2)], { type: 'application/json' }),
      doc.file.name + '.review.json',
    )
  }
  async function restore(file) {
    if (!file) return
    try {
      const data = JSON.parse(await file.text())
      if (
        data.format !== format ||
        data.sha256 !== source.hash ||
        !Array.isArray(data.history) ||
        !data.history.every((e) => validEvent(e, keys, source.pages))
      )
        throw Error()
      setReview(data.history)
      fail('')
      open(null)
    } catch {
      fail('Choose a valid review exported for this exact document.')
    }
  }
  if (!source || !fields.length) return <p role="status">{error || 'Reading source pages…'}</p>
  const list = filter === 'Pending' ? pending : filter === 'Reviewed' ? keys.filter((f) => resolved[f]) : keys
  return (
    <section className="review">
      <div className="actions">
        <strong>
          {keys.length - pending.length} of {keys.length} reviewed
        </strong>
        <button className="outline" onClick={save}>
          Export review
        </button>
      </div>
      <progress max={keys.length} value={keys.length - pending.length} />
      <EncodingWarning pages={source.encoding_warning_pages} />
      <p>Session only. Export before leaving. Review decisions stay separate from model output.</p>
      {!history.length && (
        <label>
          Resume saved review
          <input type="file" accept=".json" onChange={(e) => restore(e.target.files[0])} />
        </label>
      )}
      {error && <p role="alert">{error}</p>}
      {variants.length > 1 && (
        <label>
          Suggestions
          <select
            value={variant}
            onChange={(e) => {
              choose(e.target.value)
              open(null)
            }}
          >
            {variants.map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        </label>
      )}
      <div className="actions">
        {['Pending', 'Reviewed', 'All'].map((s) => (
          <button
            key={s}
            className={filter === s ? 'active' : ''}
            onClick={() => {
              show(s)
              open(null)
            }}
          >
            {s}
          </button>
        ))}
      </div>
      {!list.length && (
        <p>{filter === 'Pending' ? 'All decisions recorded. Export your review.' : 'No decisions yet.'}</p>
      )}
      {list.map((f) => {
        const item = run?.details[f] || { value: 'unknown', status: 'not_run', evidence: [] }
        return (
          <div className="review-field" key={f}>
            <button aria-expanded={focus === f} onClick={() => open(focus === f ? null : f)}>
              {title(f)}
              <small>
                {resolved[f]?.action || (item.value === 'unknown' ? 'Needs evidence' : 'Check suggestion')}
              </small>
            </button>
            {focus === f && (
              <Editor
                key={variant + history.length + f}
                {...{ item, field: f, source, title, go, variant, run }}
                current={resolved[f]}
                commit={(e) => {
                  setReview([...history, e])
                  open(null)
                }}
              />
            )}
          </div>
        )
      })}
      {!!history.length && (
        <details>
          <summary>Decision history ({history.length})</summary>
          {[...history].reverse().map((e, i) => (
            <p key={i}>
              {title(e.field)} · {e.action} · {e.time}
              <br />
              {e.value} {e.note}
            </p>
          ))}
        </details>
      )}
    </section>
  )
}
