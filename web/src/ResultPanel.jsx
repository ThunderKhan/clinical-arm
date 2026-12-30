import React, { useState } from 'react'
import {
  ArrowUpRight, Braces, ChevronRight, ClipboardCheck, Download,
  FileText, AlertTriangle, ScanText, Terminal,
} from 'lucide-react'
import { EncodingWarning } from './Review'
import { CodeBlock } from './vendor/affectui/code-block-clean'
import { EmptyState } from './vendor/affectui/empty-state-clean'
import { ThinkingLoader } from './vendor/affectui/thinking-loader-clean'
import { SegmentedControl } from './vendor/affectui/segmented-control-clean'
import './result-panel.css'
import { ModelMark, ModelLabel } from './ModelBrand'

const sourceNotes = {
  source_phase: 'Source rule · verify context',
  source_estimated_sample_size: 'Source rule · verify context',
  cover_title: 'From the cover page',
  source_design: 'From the study design section',
  design_duration: 'Design label only. Verify the full visit schedule.',
  section_items: 'From the protocol section. Check list boundaries.',
  repaired_json: 'Reformatted model output, checked against source',
  source_list: 'Recovered from numbered list',
  participant_duration: 'Per participant only',
  source_duration: 'From duration section',
  population_quote: 'Qualified by study population',
}

const labelFor = (field) => field === 'nct_id'
  ? 'NCT ID'
  : field.replaceAll('_', ' ').replace(/^./, (c) => c.toUpperCase())

function FieldCard({ field, item, settings, go, title }) {
  const unknown = item.value === 'unknown'
  const note = sourceNotes[item.status]
  const evidence = item.evidence || []
  return (
    <article className="rp-field">
      <div className="rp-field-heading">
        <h3>{title(field)}</h3>
        {unknown && <span className="rp-unknown">Unknown</span>}
      </div>
      <p className={'rp-value' + (field === 'nct_id' ? ' rp-identifier' : '') + (unknown ? ' is-unknown' : '')}>
        {Array.isArray(item.value) ? item.value.join('\n') : item.value}
      </p>
      {(note || unknown) && <div className="rp-field-notes">
        {note && <span className="rp-source-rule">{note}</span>}
        {unknown && <span className="rp-missing-reason">{item.status?.replaceAll('_', ' ')}</span>}
      </div>}
      {settings.evidence && evidence.length > 0 && (
        <div className="rp-sources">
          <div className="rp-source-label"><FileText aria-hidden="true" /> Source evidence</div>
          {evidence.map((ev, i) => (
            <button className="rp-citation" type="button" key={i} onClick={() => go({ ...ev })}
              aria-label={`Page ${ev.page} · ${ev.snippet}`}>
              <span className="rp-citation-top">
                <span>Page {ev.page}</span><ArrowUpRight aria-hidden="true" />
              </span>
              <span className="rp-citation-quote">{ev.snippet}</span>
            </button>
          ))}
        </div>
      )}
    </article>
  )
}

function StudySummary({ run, fields, settings, go, title }) {
  const values = Object.entries(run.extraction || Object.fromEntries(fields.map(([key, item]) => [key, item.value])))
  const supported = values.filter(([, value]) => value !== 'unknown' && value != null &&
    (!Array.isArray(value) || value.length > 0) && value !== '')
  const unknown = values.filter(([, value]) => value === 'unknown').length
  return <details open className="rp-summary">
    <summary><ChevronRight aria-hidden="true" /> Study summary</summary>
    {supported.length ? <>
      <p className="rp-summary-caption">{supported.length} extracted · {unknown} unknown. Verify the values against the protocol.</p>
      <dl className="rp-summary-list">
        {supported.map(([field, value]) => {
          const item = run.details?.[field]
          const pages = [...new Map((item?.evidence || []).map(ev => [ev.page, ev])).values()]
          return <div className="rp-summary-row" key={field}>
            <dt>{title(field)}</dt>
            <dd>
              {Array.isArray(value) ? <ul>{value.map((entry, index) => <li key={index}>{entry}</li>)}</ul>
                : <span className={field === 'nct_id' ? 'rp-identifier' : undefined}>{String(value)}</span>}
              {settings.evidence && pages.length > 0 && <div className="rp-summary-pages" aria-label="Source pages">
                {pages.map(ev => <button type="button" key={ev.page} onClick={() => go({ ...ev })}
                  aria-label={`${title(field)} summary source page ${ev.page}`}>Page {ev.page}<ArrowUpRight aria-hidden="true" /></button>)}
              </div>}
            </dd>
          </div>
        })}
      </dl>
      {run.summary && <details className="rp-summary-original">
        <summary>Original summary text</summary><p>{run.summary}</p>
      </details>}
    </> : <p>{run.summary || 'No supported fields found.'}</p>}
  </details>
}

function RunProgress({ result }) {
  if (result.error) return null
  const hasTotal = Number.isFinite(result.total) && result.total > 0
  const count = result.count || 0
  const phase = !hasTotal ? 0 : count >= result.total ? 2 : 1
  return <div className="rp-progress">
    <ThinkingLoader phases={['Reading document', 'Extracting fields', 'Finishing extraction']}
      phase={phase} variant="pill" done={Boolean(result.done)} doneLabel="Extraction complete" />
    {!result.done && <>
      <progress aria-label="Extraction progress" max={hasTotal ? result.total : 1}
        value={hasTotal ? count : undefined} />
      <p>{hasTotal ? `${count} of ${result.total} fields processed` : 'Reading document…'}</p>
    </>}
  </div>
}

export function ResultEmpty({ onConfigure, canRun }) {
  return <section className="result-panel" aria-label="Extraction results">
    <div className="rp-heading">
      <h2>Extraction results</h2>
      <p>Review the extracted trial fields and their source evidence.</p>
    </div>
    <EmptyState title="No extraction results yet" icon={<ScanText />}
      text={canRun === false
        ? 'This server is in preview mode. Extraction requires a local model-enabled server.'
        : 'Configure the extraction, then run it to see the fields from your document.'}
      action={onConfigure && <button className="rp-action rp-secondary" type="button" onClick={onConfigure}>Configure extraction</button>} />
  </section>
}

export default function ResultPanel({ result, settings, go, save, review, labels = {}, title = labelFor }) {
  const [choice, select] = useState('v3')
  const [json, view] = useState(false)
  const variants = Object.keys(result.runs)
  const variant = variants.includes(choice) ? choice : variants[0]
  const run = result.runs[variant]
  const fields = Object.entries(run?.details || {})
  const visibleFields = fields.filter(([, item]) => settings.unknown || item.value !== 'unknown')
  const warningPages = run?.encoding_warning_pages ?? result.encoding_warning_pages

  return <section className="result-panel" aria-label="Extraction results">
    <div className="rp-heading">
      <h2>Extraction results</h2>
      <p>Model output is a suggestion. Check it against the source document.</p>
    </div>
    <div className="rp-toolbar">
      {variants.length > 1 ? <SegmentedControl options={variants.map(key => ({ value: key, label: labels[key] || key, icon: <ModelMark model={key} /> }))}
        value={variant} onChange={select} aria-label="Model results" variant="tray" size="lg" fullWidth />
        : variant && <span className="rp-variant"><ModelLabel model={variant}>{labels[variant] || variant}</ModelLabel></span>}
      <div className="rp-toolbar-actions">
        <button className={'rp-action rp-secondary' + (json ? ' is-selected' : '')} type="button"
          title="Toggle JSON" aria-pressed={json} onClick={() => view(!json)}><Braces aria-hidden="true" /> JSON</button>
        {result.done && <button className="rp-action rp-secondary" type="button" title="Export original results"
          aria-label="Export original results" onClick={save}><Download aria-hidden="true" /> Export</button>}
      </div>
    </div>

    <EncodingWarning pages={warningPages} />
    {result.error && <div className="rp-error" role="alert">
      <AlertTriangle aria-hidden="true" /><div><strong>Extraction interrupted</strong><p>{result.error}</p>
        {run && <p>Partial output is shown below. The run is not complete.</p>}</div>
    </div>}
    <RunProgress result={result} />

    {run && <>
      {result.done && <>
        <div className="rp-run-meta">
          <dl>
            <div><dt>Inference time</dt><dd>{run.inference_seconds}s</dd></div>
            <div><dt>Model</dt><dd><ModelLabel model="base">{run.model}</ModelLabel></dd></div>
            <div><dt>Revision</dt><dd className="rp-identifier" title={run.revision}>{run.revision?.slice(0, 8)}</dd></div>
            <div><dt>Variant</dt><dd>{run.adapted ? 'Fine-tuned' : 'Original'}</dd></div>
          </dl>
        </div>
        <div className="rp-review-call">
          <div><strong>Unreviewed output</strong><p>{run.unknown_fields?.length ?? fields.filter(([, item]) => item.value === 'unknown').length} unknown</p></div>
          <button className="rp-action rp-primary" type="button" onClick={review}><ClipboardCheck aria-hidden="true" /> Review fields</button>
        </div>
      </>}

      {json ? <CodeBlock code={JSON.stringify(run.extraction || run.details, null, 2)}
        language="json" filename="JSON output" wrap maxHeight="58vh" /> : <>
        {settings.summary && result.done && <StudySummary {...{ run, fields, settings, go, title }} />}
        {visibleFields.length > 0 ? <div className="rp-fields">
          <div className="rp-section-title"><h3>Extracted fields</h3><span>{visibleFields.length} of {fields.length} shown</span></div>
          {visibleFields.map(([field, item]) => <FieldCard key={field} {...{ field, item, settings, go, title }} />)}
        </div> : fields.length > 0 && <EmptyState title="No fields to display" text="Missing fields are currently hidden. Enable Show missing fields in Configure to see them." icon={<FileText />} />}
      </>}
    </>}
  </section>
}

export function ApiCodePanel({ mode, field }) {
  // Preserve the same multipart command and the current local origin exactly.
  const code = 'curl -F "file=@protocol.pdf" -F "variant=' + mode + '" ' +
    (field ? '-F "field=' + field + '" ' : '') + window.location.origin + '/extract'
  return <section className="result-panel" aria-label="Local API">
    <div className="rp-heading">
      <h2>Local API</h2>
      <p>Run protocol extraction from your own terminal using the current model and field selection.</p>
    </div>
    <div className="rp-endpoint"><Terminal aria-hidden="true" /><span>POST</span><code>/extract</code></div>
    <CodeBlock code={code} language="bash" filename="curl command" wrap />
    <p className="rp-code-note">Replace <code>protocol.pdf</code> with the path to your local document.</p>
    <a className="rp-docs" href="/docs" target="_blank" rel="noopener noreferrer">Open API documentation <ArrowUpRight aria-hidden="true" /></a>
  </section>
}
