// Studio stages files on this machine. Reading here does not upload, parse, or run a model.
const MIB = 1024 * 1024
const MAX_FILE_BYTES = 25 * MIB
const READ_CHUNK_BYTES = MIB

export function validateFile(file) {
  if (!file || typeof file.name !== 'string' || !/\.(?:pdf|txt)$/i.test(file.name)) {
    return 'Unsupported format. Choose a PDF or TXT file.'
  }
  if (!Number.isSafeInteger(file.size) || file.size < 0) return 'Invalid file size.'
  if (file.size === 0) return 'This file is empty.'
  if (file.size > MAX_FILE_BYTES) return 'Too large. Maximum 25 MiB per file.'
  return null
}

export function formatFileSize(bytes) {
  if (!Number.isFinite(bytes) || bytes < 0) return '—'
  if (bytes < 1024) return Math.floor(bytes) + ' B'
  const [denominator, unit] = bytes < MIB ? [1024, 'KiB'] : [MIB, 'MiB']
  return Number((bytes / denominator).toFixed(1)) + ' ' + unit
}

// Browsers can hide the FileList until drop, while still exposing item kinds or the
// special "Files" type. An unknown number is genuinely unknown: never promise "1 file".
export function dragFileCount(dataTransfer) {
  const items = Array.from(dataTransfer?.items || [])
  return Math.max(items.filter(item => item?.kind === 'file').length, dataTransfer?.files?.length || 0)
}

export function isFileDrag(dataTransfer) {
  return dragFileCount(dataTransfer) > 0 || Array.from(dataTransfer?.types || []).includes('Files')
}

function aborted() {
  return new DOMException('Local file read cancelled.', 'AbortError')
}

// Read bounded chunks without retaining a second full copy of the document in memory.
// Report only observed bytes, not simulated transport, extraction, or ETA. A retry
// creates a fresh reader. The caller keeps the original File to pass to Studio.
export function readLocalFile(file, { onProgress, signal } = {}) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(aborted())
    const invalid = validateFile(file)
    if (invalid) return reject(new Error(invalid))

    const reader = new FileReader()
    const total = file.size
    let offset = 0
    let end = 0
    let last = -1
    let settled = false

    function settle(error) {
      if (settled) return
      settled = true
      signal?.removeEventListener('abort', cancel)
      reader.onload = reader.onprogress = reader.onerror = reader.onabort = null
      if (error) {
        if (reader.readyState === 1) reader.abort()
        reject(error)
      } else {
        resolve(file)
      }
    }

    function cancel() {
      settle(aborted())
    }

    function progress(bytes) {
      if (settled || bytes <= last) return
      last = bytes
      try {
        onProgress?.(bytes, total)
      } catch (error) {
        settle(error)
      }
    }

    function readNext() {
      if (settled) return
      end = Math.min(offset + READ_CHUNK_BYTES, total)
      try {
        reader.readAsArrayBuffer(file.slice(offset, end))
      } catch (error) {
        settle(error)
      }
    }

    reader.onprogress = event => {
      if (Number.isFinite(event.loaded) && event.loaded >= 0) {
        progress(Math.min(offset + event.loaded, end))
      }
    }
    reader.onload = () => {
      offset = end
      progress(offset)
      if (offset === total) settle()
      else readNext()
    }
    reader.onerror = () => settle(reader.error || new Error('Unable to read this file locally.'))
    reader.onabort = cancel
    signal?.addEventListener('abort', cancel, { once: true })
    progress(0)
    readNext()
  })
}
