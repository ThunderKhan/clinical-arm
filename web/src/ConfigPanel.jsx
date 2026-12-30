import React, { useId, useState } from 'react'
import {
  Braces,
  ChevronDown,
  ChevronRight,
  Cpu,
  GitCompare,
  Info,
  ListFilter,
  Search,
  Settings2,
  SlidersHorizontal,
} from 'lucide-react'
import './config-panel.css'
import { ModelMark, ModelLabel } from './ModelBrand'

function ConfigSection({ label, icon: Icon, initialOpen = false, hint, children }) {
  const [open, setOpen] = useState(initialOpen)
  return (
    <details className="cp-section" open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cp-summary">
        <Icon className="cp-section-icon" aria-hidden="true" />
        <span className="cp-section-title">{label}</span>
        {hint && <span className="cp-section-hint" aria-hidden="true">{hint}</span>}
        <ChevronRight className="cp-chevron" aria-hidden="true" />
      </summary>
      <div className="cp-section-body">{children}</div>
    </details>
  )
}

function ModelOption({ label, description, value, checked, onChange }) {
  const id = useId()
  return (
    <label className={'cp-model-option' + (checked ? ' is-selected' : '')}>
      <input type="radio" name="model" value={value} checked={checked}
        onChange={() => onChange(value)} aria-labelledby={id + '-label'}
        aria-describedby={id + '-description'} />
      <ModelMark model={value} />
      <span className="cp-option-copy">
        <span className="cp-option-heading">
          <span id={id + '-label'}>{label}</span>
          {value === 'v3' && <span className="cp-model-tag">LoRA</span>}
        </span>
        <span className="cp-description" id={id + '-description'}>{description}</span>
      </span>
    </label>
  )
}

function SwitchRow({ label, description, checked, onChange }) {
  const id = useId()
  return (
    <label className="cp-switch-row">
      <span className="cp-option-copy">
        <span className="cp-option-heading" id={id + '-label'}>{label}</span>
        <span className="cp-description" id={id + '-description'}>{description}</span>
      </span>
      <input className="cp-switch" type="checkbox" role="switch"
        checked={checked} onChange={onChange} aria-labelledby={id + '-label'}
        aria-describedby={id + '-description'} />
    </label>
  )
}

export default function ConfigPanel({ mode, change, settings, setSettings, health, field, setField, labels, title }) {
  const options = [
    ['evidence', 'Show citations', 'Display links to supporting protocol text and page numbers.'],
    ['unknown', 'Show missing fields', 'Display fields that are missing, ambiguous or unsupported by the document.'],
    ['summary', 'Study summary', 'Display a readable summary alongside the structured results.'],
  ]
  const selectedField = field ? title(field) : 'All fields'
  const modelStatus = health?.ready === true ? 'Model loaded' : health?.ready === false ? 'Preview only' : 'Status unavailable'

  return (
    <section className="config-panel" aria-label="Configure extraction">
      <div className="cp-heading">
        <h2>Configure extraction</h2>
        <p>Choose a model, select extraction fields and set your result display preferences.</p>
      </div>

      <ConfigSection label="Model" icon={Cpu} initialOpen hint={<ModelLabel model={mode}>{labels[mode]}</ModelLabel>}>
        <fieldset className="cp-model-options">
          <legend className="cp-sr-only">Choose an extraction model</legend>
          <ModelOption
            value="base" label={labels.base} checked={mode === 'base'}
            onChange={change} description="Original instruction model without fine-tuning."
          />
          <ModelOption
            value="v3" label={labels.v3} checked={mode === 'v3'}
            onChange={change} description="Fine-tuned for clinical protocols with source evidence."
          />
        </fieldset>
        {mode === 'both' && (
          <p className="cp-context-note"><Info aria-hidden="true" /> Both models are selected for comparison. Choose one above to run a single model.</p>
        )}
      </ConfigSection>

      <ConfigSection label="Extraction features" icon={SlidersHorizontal} initialOpen>
        <p className="cp-helper">These switches change the result display, not the model inference.</p>
        <div className="cp-switch-list">
          {options.map(([key, label, description]) => (
            <SwitchRow key={key} label={label} description={description}
              checked={Boolean(settings[key])}
              onChange={() => setSettings({ ...settings, [key]: !settings[key] })}
            />
          ))}
        </div>
      </ConfigSection>

      <ConfigSection label="Compare models" icon={GitCompare} initialOpen={mode === 'both'} hint={mode === 'both' ? 'On' : 'Off'}>
        <SwitchRow label="Run both models" description="Compare the original and fine-tuned outputs on the same document."
          checked={mode === 'both'} onChange={() => change(mode === 'both' ? 'v3' : 'both')} />
      </ConfigSection>

      <ConfigSection label="Extraction fields" icon={ListFilter} hint={selectedField}>
        <label className="cp-field-label">
          <span>Field</span>
          <span className="cp-select-shell">
            <select value={field} onChange={(event) => setField(event.target.value)} aria-label="Field">
              <option value="">All fields</option>
              {health?.fields?.map((f) => <option key={f} value={f}>{title(f)}</option>)}
            </select>
            <ChevronDown aria-hidden="true" />
          </span>
        </label>
        <p className="cp-helper">Select one field for a faster run on CPU.</p>
      </ConfigSection>

      <ConfigSection label="Retrieval" icon={Search}>
        <p className="cp-helper">Section retrieval with fallback to ranked passages. Check all suggestions against the source.</p>
      </ConfigSection>

      <ConfigSection label="Formatting" icon={Braces}>
        <p className="cp-helper">Export JSON with validated excerpts. Missing values use “unknown”.</p>
      </ConfigSection>

      <ConfigSection label="Settings" icon={Settings2} hint={modelStatus}>
        <dl className="cp-metadata">
          <div><dt>Local model</dt><dd>{modelStatus}</dd></div>
          <div><dt>Model</dt><dd>{health?.model || 'Not reported'}</dd></div>
          <div><dt>Revision</dt><dd className="cp-identifier">{health?.revision || 'Not reported'}</dd></div>
          <div><dt>Inference</dt><dd>Local CPU · 256 new tokens per field</dd></div>
        </dl>
      </ConfigSection>
    </section>
  )
}
