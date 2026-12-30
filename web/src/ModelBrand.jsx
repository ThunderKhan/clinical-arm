import React from 'react'
import './model-brand.css'

export const MODEL_LABELS = { v3: 'Clinical ARM v3', base: 'Qwen2.5-0.5B', both: 'Compare both' }
const marks = { v3: '/models/clinical-arm-v3.svg', base: '/models/qwen.svg' }

export function ModelMark({ model }) {
  const keys = model === 'both' ? ['base', 'v3'] : marks[model] ? [model] : []
  if (!keys.length) return null
  return <span className={'model-mark' + (keys.length > 1 ? ' model-mark-pair' : '')} aria-hidden="true" data-model-mark={model}>
    {keys.map(key => <img key={key} src={marks[key]} alt="" width="18" height="18" />)}
  </span>
}

export function ModelLabel({ model, children }) {
  return <span className="model-label"><ModelMark model={model} /><span>{children ?? MODEL_LABELS[model] ?? model}</span></span>
}
