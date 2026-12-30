const KEY = 'clinical-arm.profile.v1'
export const DEFAULT_AVATAR = '/workspace-avatar.svg'
export const DEFAULT_PROFILE = { firstName: 'Research', lastName: '', avatar: '' }
export const DEFAULT_DISPLAY = { evidence: true, unknown: true, summary: true }
const allowedModels = new Set(['v3', 'base', 'both'])
const cleanName = (value, fallback = '') => typeof value === 'string' ? value.trim().slice(0, 72) || fallback : fallback
const validAvatar = value => typeof value === 'string' && value.length <= 350000 && /^data:image\/png;base64,[A-Za-z0-9+/=]+$/.test(value)

export function readPreferences(storage) {
  try {
    const data = JSON.parse((storage ?? globalThis.localStorage).getItem(KEY) || '{}') || {}
    return {
      profile: { firstName: cleanName(data.profile?.firstName, DEFAULT_PROFILE.firstName),
        lastName: cleanName(data.profile?.lastName), avatar: validAvatar(data.profile?.avatar) ? data.profile.avatar : '' },
      mode: allowedModels.has(data.mode) ? data.mode : 'v3',
      rememberHistory: data.rememberHistory === true,
      settings: Object.fromEntries(Object.entries(DEFAULT_DISPLAY).map(([key, initial]) =>
        [key, typeof data.settings?.[key] === 'boolean' ? data.settings[key] : initial])),
    }
  } catch {
    return { profile: { ...DEFAULT_PROFILE }, mode: 'v3', settings: { ...DEFAULT_DISPLAY }, rememberHistory: false }
  }
}

export function writePreferences(preferences, storage) {
  try { (storage ?? globalThis.localStorage).setItem(KEY, JSON.stringify(preferences)); return true } catch { return false }
}

export function fullName(profile) {
  return [profile.firstName, profile.lastName].filter(Boolean).join(' ') || DEFAULT_PROFILE.firstName
}

export async function prepareAvatar(file) {
  if (!file || !['image/png', 'image/jpeg', 'image/webp'].includes(file.type) || file.size > 3 * 1024 * 1024 || file.size === 0) {
    throw Error('Choose a PNG, JPEG, or WebP image up to 3 MiB.')
  }
  const url = URL.createObjectURL(file)
  try {
    const image = new Image()
    image.src = url
    await image.decode()
    const w = image.naturalWidth, h = image.naturalHeight
    if (!w || !h || w * h > 24000000) throw Error('Choose an image smaller than 24 megapixels.')
    const side = Math.min(w, h), canvas = document.createElement('canvas')
    canvas.width = canvas.height = 160
    const context = canvas.getContext('2d')
    context.drawImage(image, (w - side) / 2, (h - side) / 2, side, side, 0, 0, 160, 160)
    const data = canvas.toDataURL('image/png')
    if (!validAvatar(data)) throw Error('Unable to prepare this avatar.')
    return data
  } finally { URL.revokeObjectURL(url) }
}
