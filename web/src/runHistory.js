// Local, explicitly enabled run history. Source files and human review data
// are never written here; the exported extraction can contain source excerpts.
const DB = 'clinical-arm-run-history-v1'
const STORE = 'runs'

function openDatabase() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB, 1)
    request.onupgradeneeded = () => request.result.createObjectStore(STORE, { keyPath: 'id' })
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error || Error('Browser storage unavailable'))
    request.onblocked = () => reject(Error('Run history storage is in use. Close other Studio tabs and retry.'))
  })
}

async function transaction(mode, action) {
  const db = await openDatabase()
  try {
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE, mode)
      const req = action(tx.objectStore(STORE))
      tx.oncomplete = () => resolve(req?.result)
      tx.onerror = tx.onabort = () => reject(tx.error || Error('Run history storage failed'))
    })
  } finally { db.close() }
}

export function readRunHistory() {
  return transaction('readonly', store => store.getAll()).then(rows => rows.filter(row =>
    typeof row?.id === 'string' && typeof row.name === 'string' && Number.isFinite(row.time) &&
    ['base', 'v3', 'both'].includes(row.mode) && row.runs && typeof row.runs === 'object'))
}

export function storeRunHistory(rows) {
  return transaction('readwrite', store => {
    for (const { id, name, mode, time, runs } of rows) store.put({ id, name, mode, time, runs })
  })
}

export function clearRunHistory() {
  return transaction('readwrite', store => store.clear())
}

export function combineRunHistory(current, stored) {
  const entries = new Map([...stored, ...current].map(row => [row.id, row]))
  return [...entries.values()].sort((a, b) => b.time - a.time)
}
