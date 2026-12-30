import React from 'react'
import * as DropdownMenu from '@radix-ui/react-dropdown-menu'
import * as Tooltip from '@radix-ui/react-tooltip'
import { Check, ChevronDown } from 'lucide-react'
import './workbench-controls.css'

export function WorkspaceTooltipProvider({ children }) {
  return <Tooltip.Provider delayDuration={350} skipDelayDuration={250}>{children}</Tooltip.Provider>
}

export function TooltipButton({ label, children, disabled = false, ...props }) {
  const button = <button type="button" aria-label={label} disabled={disabled} {...props}>{children}</button>
  return disabled ? <button type="button" aria-label={label} title={label} disabled {...props}>{children}</button> : (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>{button}</Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content className="workbench-tooltip" sideOffset={7}>
          {label}<Tooltip.Arrow className="workbench-tooltip-arrow" />
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  )
}

export function WorkbenchDropdown({ label, items, onSelect, ariaLabel, plain = false, selectedIndex, inline = false }) {
  const Portal = inline ? React.Fragment : DropdownMenu.Portal
  const radio = Number.isInteger(selectedIndex)
  return (
    <div className="drop workbench-dropdown">
      <DropdownMenu.Root modal={false}>
        <DropdownMenu.Trigger asChild>
          <button type="button" className={plain ? '' : 'outline'} aria-label={ariaLabel}>
            {label}{!plain && <ChevronDown aria-hidden="true" />}
          </button>
        </DropdownMenu.Trigger>
        <Portal>
          <DropdownMenu.Content className="workbench-menu-content" sideOffset={6}
            align={plain ? 'end' : 'start'} collisionPadding={12}>
            {radio ? (
              <DropdownMenu.RadioGroup value={String(selectedIndex)} onValueChange={value => onSelect(Number(value))}>
                {items.map((item, i) => <DropdownMenu.RadioItem className="workbench-menu-item" key={i} value={String(i)}>
                  <span className="workbench-menu-item-label">{item}</span>
                  <DropdownMenu.ItemIndicator className="workbench-menu-indicator"><Check aria-hidden="true" /></DropdownMenu.ItemIndicator>
                </DropdownMenu.RadioItem>)}
              </DropdownMenu.RadioGroup>
            ) : items.map((item, i) => (
              <DropdownMenu.Item className="workbench-menu-item" key={i} onSelect={() => onSelect(i)}>
                <span className="workbench-menu-item-label">{item}</span>
              </DropdownMenu.Item>
            ))}
          </DropdownMenu.Content>
        </Portal>
      </DropdownMenu.Root>
    </div>
  )
}
