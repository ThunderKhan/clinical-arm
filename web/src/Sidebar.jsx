import React, { useLayoutEffect, useRef } from 'react'
import SolarIcon from './SolarIcon'
import './sidebar.css'
import { ModelLabel } from './ModelBrand'

const destinations = [
  ['home', 'Home'],
  ['usage', 'Usage'],
  ['documents', 'Documents'],
  ['models', 'Models'],
  ['api', 'API reference'],
  ['settings', 'Settings'],
]
const destinationGroups = [
  { label: 'General', start: 0, end: 3 },
  { label: 'Research tools', start: 3, end: destinations.length },
]

export default function Sidebar({
  expanded, onToggle, onCollapse, onHome, onSearch, onSearchFocus, onSearchChange,
  onSearchSubmit, searchValue, onAdd, onNavigate, onSample, onDismiss, onAccount,
  hasProject, activeDialog, showPromo, name, avatar = "/workspace-avatar.svg", modelLoaded = null,
}) {
  const toggleRef = useRef(null)
  const restoreToggleFocus = useRef(false)
  useLayoutEffect(() => {
    if (restoreToggleFocus.current) {
      restoreToggleFocus.current = false
      toggleRef.current?.focus({ preventScroll: true })
    }
  }, [expanded])
  const changeSidebar = () => {
    restoreToggleFocus.current = true
    onToggle()
  }
  const closeSidebar = () => {
    restoreToggleFocus.current = true
    onCollapse()
  }
  const hasModelStatus = modelLoaded === true || modelLoaded === false
  const modelStatusText = modelLoaded ? 'Model loaded' : 'Preview only (model not loaded)'
  const row = (icon, label, action, options = {}) => (
    <button type="button" className={'side-row' + (options.active ? ' is-active' : '')}
      title={label} aria-label={label} onClick={action}
      aria-current={options.current ? 'page' : undefined}
      aria-describedby={options.model && hasModelStatus ? 'sidebar-model-status' : undefined}
      aria-haspopup={options.dialog ? 'dialog' : undefined}>
      <SolarIcon name={icon} />
      {expanded && <span className="side-label">{label}</span>}
      {options.model && hasModelStatus && <span id="sidebar-model-status" title={modelStatusText}
        className={'side-status' + (modelLoaded ? ' is-loaded' : ' is-preview')}>
        <span className="side-status-text">{modelStatusText}</span>
      </span>}
    </button>
  )
  return (
    <div className={'sidebar-slot' + (expanded ? ' is-expanded' : '')}>
      {expanded && <div className="scrim side-scrim" aria-hidden="true" onClick={closeSidebar} />}
      <aside id="clinical-arm-sidebar" className={'studio-sidebar' + (expanded ? ' is-expanded' : '')} aria-label="Clinical ARM sidebar"
        onKeyDown={e => {
          // The app-level listener toggles the sidebar. Retain focus if the
          // shortcut originated here; don't steal focus from the workbench.
          if (e.ctrlKey && e.shiftKey && !e.altKey && !e.metaKey && !e.repeat &&
              (e.code === 'KeyS' || e.key.toLowerCase() === 's')) {
            restoreToggleFocus.current = true
          }
          if (e.key === 'Escape' && expanded && !activeDialog && window.matchMedia('(max-width: 960px)').matches) {
            closeSidebar()
          }
        }}>
        <div className="side-brand">
          {expanded ? <>
            <button type="button" className="side-brand-home" onClick={onHome} title="Home">
              <span className="side-brand-mark">
                <img className="side-meridian" src="/favicon.svg" alt="" width="28" height="28" />
              </span>
              <span className="side-wordmark">
                <strong>Clinical ARM</strong>
                <span className="side-brand-caption">Research Studio</span>
              </span>
            </button>
            <button ref={toggleRef} type="button" className="side-collapse-toggle"
              title="Collapse sidebar (Ctrl+Shift+S)" aria-label="Collapse sidebar"
              aria-expanded="true" aria-controls="clinical-arm-sidebar"
              aria-keyshortcuts="Control+Shift+S" onClick={changeSidebar}>
              <SolarIcon name="collapse" />
            </button>
          </> : <button ref={toggleRef} type="button" className="side-brand-mark side-brand-toggle"
            title="Expand sidebar (Ctrl+Shift+S)" aria-label="Expand sidebar"
            aria-expanded="false" aria-controls="clinical-arm-sidebar"
            aria-keyshortcuts="Control+Shift+S" onClick={changeSidebar}>
            <img className="side-meridian" src="/favicon.svg" alt="" width="28" height="28" />
            <SolarIcon className="side-toggle-icon" name="expand" />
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
              aria-label="Search pipelines" aria-keyshortcuts="Control+K Meta+K" title="Search pipelines (Ctrl+K)" onClick={onSearch}><SolarIcon name="search" /></button>
          )}
        </div>
        <nav id="sidebar-destinations" className="side-nav" aria-label="General">
          {destinationGroups.map(group => (
            <div className="side-nav-group" role="group" aria-label={group.label} key={group.label}>
              {expanded && <div className="side-section-label" aria-hidden="true">{group.label}</div>}
              {destinations.slice(group.start, group.end).map(([icon, label], offset) => {
                const i = group.start + offset
                return <React.Fragment key={label}>
                  {row(icon, label, () => onNavigate(i), {
                    active: activeDialog === label || (i === 0 && !hasProject && !activeDialog),
                    current: i === 0 && !hasProject && !activeDialog,
                    dialog: i !== 0 && i !== 4,
                    model: i === 3,
                  })}
                </React.Fragment>
              })}
            </div>
          ))}
        </nav>
        <div className="side-add-action">
          {row('add', 'Add document', onAdd, { dialog: true })}
        </div>
        <div className="side-bottom">
          {showPromo && (expanded ? (
            <section className="side-promo" aria-label="Introducing ARM v3">
              <div className="side-promo-top"><span className="side-model-tag"><ModelLabel model="v3">ARM v3</ModelLabel></span>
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
            <img className="side-avatar" src={avatar} alt="" width="28" height="28" />
            {expanded && <><span className="side-label">{name} Workspace</span><SolarIcon name="chevron" /></>}
          </button>
        </div>
      </aside>
    </div>
  )
}
