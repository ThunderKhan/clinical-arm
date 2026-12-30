import { createApiReference } from '@scalar/api-reference'
import '@scalar/api-reference/style.css'
import '@fontsource-variable/atkinson-hyperlegible-next'
import '@fontsource-variable/atkinson-hyperlegible-mono'
import './api-reference.css'

createApiReference('#api-reference', {
  url: '/openapi.json',
  theme: 'default',
  hideClientButton: true,
  showDeveloperTools: 'never',
  withDefaultFonts: false,
  persistAuth: false,
  telemetry: false,
  agent: { disabled: true },
  proxyUrl: '',
  baseServerURL: window.location.origin,
  trustedLocalOrigins: [window.location.origin],
  servers: [{ url: window.location.origin, description: 'Local Clinical ARM server' }],
  metaData: { title: 'API reference · Clinical ARM' },
})
