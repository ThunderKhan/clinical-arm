import React from 'react'
import SolarIcon from './SolarIcon'
import './sidebar.css'

const destinations = [
  ['home', 'Home'],
  ['usage', 'Usage'],
  ['documents', 'Documents'],
  ['models', 'Models'],
  ['api', 'API reference'],
  ['settings', 'Settings'],
]

export default function Sidebar({
  expanded, onToggle, onCollapse, onHome, onSearch, onSearchFocus, onSearchChange,
  onSearchSubmit, searchValue, onAdd, onNavigate, onSample, onDismiss, onAccount,
  hasProject, activeDialog, showPromo, name,
}) {
  const toggleLabel = expanded ? 'Collapse sidebar' : 'Expand sidebar'
  const row = (icon, label, action, options = {}) => (
    <button type="button" className={'side-row' + (options.active ? ' is-active' : '')}
      title={label} aria-label={label} onClick={action}
      aria-current={options.current ? 'page' : undefined}
      aria-haspopup={options.dialog ? 'dialog' : undefined}>
      <SolarIcon name={icon} />
      {expanded && <span className="side-label">{label}</span>}
      {options.model && <span className="side-status" aria-hidden="true" />}
    </button>
  )
  return (
    <div className={'sidebar-slot' + (expanded ? ' is-expanded' : '')}>
      {expanded && <div className="scrim side-scrim" aria-hidden="true" onClick={onCollapse} />}
      <aside id="clinical-arm-sidebar" className={'studio-sidebar' + (expanded ? ' is-expanded' : '')} aria-label="Clinical ARM sidebar"
        onKeyDown={e => {
          if (e.key === 'Escape' && expanded && !activeDialog && window.matchMedia('(max-width: 960px)').matches) {
            onCollapse()
            e.currentTarget.querySelector('.side-brand-toggle')?.focus()
          }
        }}>
        <div className="side-brand">
          <button type="button" className="side-brand-toggle"
            title={toggleLabel + ' (Ctrl+Shift+S)'} aria-label={toggleLabel}
            aria-expanded={expanded} aria-controls="clinical-arm-sidebar"
            aria-keyshortcuts="Control+Shift+S" onClick={onToggle}>
            <img className="side-meridian" src="/favicon.svg" alt="" width="28" height="28" />
            <SolarIcon className="side-toggle-icon" name={expanded ? 'collapse' : 'expand'} />
          </button>
          {expanded && <button type="button" className="side-wordmark" onClick={onHome} title="Home">
            <strong>Clinical ARM</strong>
            <span className="side-brand-caption">Research Studio</span>
          </button>}
        </div>
        <hr className="side-divider" />
        <div className="side-actions">
          {expanded ? (
            <label className="side-search">
              <SolarIcon name="search" />
              <input type="search" placeholder="Search pipelines" aria-label="Search pipelines"
                value={searchValue} onFocus={onSearchFocus}
                onChange={e => onSearchChange(e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter') onSearchSubmit() }} />
            </label>
          ) : (
            <button type="button" className="side-search side-search-trigger" title="Search pipelines"
              aria-label="Search pipelines" onClick={onSearch}><SolarIcon name="search" /></button>
          )}
        </div>
        <nav id="sidebar-destinations" className="side-nav" aria-label="General">
          {expanded && <div className="side-section-label">General</div>}
          {destinations.map(([icon, label], i) => <React.Fragment key={label}>
            {row(icon, label, () => onNavigate(i), {
              active: activeDialog === label || (i === 0 && !hasProject && !activeDialog),
              current: i === 0 && !hasProject && !activeDialog,
              dialog: i !== 0 && i !== 4,
              model: i === 3,
            })}
          </React.Fragment>)}
        </nav>
        <div className="side-add-action">
          {row('add', 'Add document', onAdd, { dialog: true })}
        </div>
        <div className="side-bottom">
          {showPromo && (expanded ? (
            <section className="side-promo" aria-label="Introducing ARM v3">
              <div className="side-promo-top"><span className="side-model-tag">ARM v3</span>
                <button type="button" title="Dismiss" aria-label="Dismiss" onClick={onDismiss}>
                  <SolarIcon name="close" />
                </button></div>
              <strong>Introducing ARM v3</strong>
              <p>Extract study details from clinical protocols and review the evidence on each page.</p>
              <button type="button" className="side-sample" onClick={onSample}>
                <SolarIcon name="sample" /> Try a sample
              </button>
            </section>
          ) : row('sample', 'Try a sample', onSample))}
          <hr className="side-divider side-divider-bottom" />
          <button type="button" className="side-account" title={name + ' Workspace'}
            aria-label={name + ' Workspace'} onClick={onAccount} aria-haspopup="dialog">
            <span className="side-avatar">{name[0]}</span>
            {expanded && <><span className="side-label">{name} Workspace</span><SolarIcon name="chevron" /></>}
          </button>
        </div>
      </aside>
    </div>
  )
}
