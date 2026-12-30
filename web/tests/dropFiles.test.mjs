import assert from 'node:assert/strict'
import { test } from 'node:test'
import { validateFile, formatFileSize, dragFileCount, isFileDrag, readLocalFile } from '../src/dropFiles.js'

const MiB = 1024 * 1024
function file(size, name = 'protocol.pdf') {
  return new File([new Uint8Array(size)], name)
}

test('PDF/TXT extension rather than unreliable MIME governs acceptance', () => {
  for (const name of ['sample.PDF', 'study.TxT', 'phase 2.v2.pdf']) {
    assert.equal(validateFile({ name, size: 42, type: '' }), null)
  }
  for (const name of ['notes.docx', 'scan.png', 'protocol.pdf.exe', 'protocol', 'notes.txt ']) {
    assert.match(validateFile({ name, size: 42, type: 'application/pdf' }), /PDF or TXT/)
  }
})

test('strict 25 MiB boundary and no empty, missing, or invalid-sized file', () => {
  assert.equal(validateFile({ name: 'x.txt', size: 25 * MiB }), null)
  assert.match(validateFile({ name: 'x.txt', size: 25 * MiB + 1 }), /25 MiB/)
  assert.match(validateFile({ name: 'x.txt', size: 0 }), /empty/)
  for (const size of [NaN, Infinity, -1, undefined]) assert.match(validateFile({ name: 'x.txt', size }), /size/)
  assert.match(validateFile(null), /PDF or TXT/)
})

test('byte, KiB, and MiB labels have consistent binary units', () => {
  for (const [n, text] of [[0, '0 B'], [1023, '1023 B'], [1024, '1 KiB'],
    [1536, '1.5 KiB'], [MiB, '1 MiB'], [25 * MiB, '25 MiB'], [-1, '—']]) {
    assert.equal(formatFileSize(n), text)
  }
})

test('protected file drag is detected without fabricating an item count', () => {
  assert.equal(isFileDrag({ types: ['Files'], items: [], files: [] }), true)
  assert.equal(dragFileCount({ types: ['Files'], items: [], files: [] }), 0)
  assert.equal(isFileDrag({ types: ['text/plain'], items: [{ kind: 'string' }] }), false)
  assert.equal(isFileDrag(null), false)
  assert.equal(dragFileCount(null), 0)
})

test('drag count ignores string items and falls back to exposed files after drop', () => {
  const dt = { items: [{ kind: 'file' }, { kind: 'string' }, { kind: 'file' }], files: [] }
  assert.equal(dragFileCount(dt), 2)
  assert.equal(isFileDrag(dt), true)
  assert.equal(dragFileCount({ files: [1, 2, 3] }), 3)
})

// Emulates native asynchronous events only in the test; production never invents progress.
function mockReader(t, behavior = 'success') {
  const calls = [], readers = []
  class Reader {
    constructor() { this.readyState = 0; readers.push(this) }
    readAsArrayBuffer(blob) {
      calls.push(blob.size)
      if (behavior === 'throw') throw new DOMException('Not accessible', 'NotReadableError')
      this.readyState = 1
      queueMicrotask(() => {
        if (this.readyState !== 1) return
        this.onprogress?.({ loaded: Math.floor(blob.size / 2) })
        if (this.readyState !== 1) return
        this.readyState = 2
        if (behavior === 'error') {
          this.error = new DOMException('File changed on disk', 'NotReadableError')
          this.onerror?.()
        } else this.onload?.()
      })
    }
    abort() { this.readyState = 2; this.wasAborted = true; this.onabort?.() }
  }
  const previous = Object.getOwnPropertyDescriptor(globalThis, 'FileReader')
  Object.defineProperty(globalThis, 'FileReader', { configurable: true, value: Reader })
  t.after(() => {
    if (previous) Object.defineProperty(globalThis, 'FileReader', previous)
    else delete globalThis.FileReader
  })
  return { calls, readers }
}

test('reading uses bounded chunks, monotonic actual bytes and retains original File identity', async t => {
  const { calls } = mockReader(t)
  const f = file(2 * MiB + 17), updates = []
  assert.equal(await readLocalFile(f, { onProgress: (bytes, total) => updates.push([bytes, total]) }), f)
  assert.deepEqual(calls, [MiB, MiB, 17])
  assert.deepEqual(updates.map(v => v[0]), [0, MiB / 2, MiB, 1.5 * MiB, 2 * MiB, 2 * MiB + 8, f.size])
  assert.ok(updates.every(v => v[1] === f.size))
})

test('already-aborted and invalid files create no reader and make no progress', async t => {
  const { readers } = mockReader(t)
  const a = new AbortController(); a.abort()
  await assert.rejects(readLocalFile(file(4), { signal: a.signal, onProgress: assert.fail }), { name: 'AbortError' })
  await assert.rejects(readLocalFile(file(0)), /empty/)
  assert.equal(readers.length, 0)
})

test('cancellation aborts pending read, stops callbacks, and does not poison a retry', async t => {
  const { readers } = mockReader(t)
  const f = file(1000), a = new AbortController(), progress = []
  await assert.rejects(readLocalFile(f, {
    signal: a.signal,
    onProgress: n => { progress.push(n); if (n > 0) a.abort() },
  }), { name: 'AbortError' })
  assert.equal(readers[0].wasAborted, true)
  assert.deepEqual(progress, [0, 500])
  assert.equal(await readLocalFile(f), f)
  assert.equal(readers.length, 2)
})

test('filesystem read errors reject rather than marking the row ready', async t => {
  mockReader(t, 'error')
  await assert.rejects(readLocalFile(file(10)), { name: 'NotReadableError' })
})

test('synchronous FileReader failures and throwing progress handlers settle cleanly', async t => {
  mockReader(t, 'throw')
  await assert.rejects(readLocalFile(file(10)), { name: 'NotReadableError' })
  await assert.rejects(readLocalFile(file(10), { onProgress: () => { throw Error('cancel render') } }), /cancel render/)
})
