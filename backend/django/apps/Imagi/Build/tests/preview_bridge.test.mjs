// Tests for the preview bridge (services/preview_runtime/bridge.js): hot
// updates that a page reload cuts short are not reported as app errors.
// Run by test_live_preview.py through `node --test`, or directly:
//   node --test apps/Imagi/Build/tests/preview_bridge.test.mjs
import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const source = fs
  .readFileSync(path.join(here, '../services/preview_runtime/bridge.js'), 'utf8')
  .replaceAll('__IMAGI_PARENT_RE__', '"^https://imagi$"')
  .replaceAll('__IMAGI_BASE__', '"/s/tok"')

function load(fileStatus) {
  const posted = []
  const listeners = {}
  const page = { reloads: 0, fetched: [] }
  const parent = { postMessage: (m) => posted.push(m) }
  const win = {
    parent,
    addEventListener: (type, fn) => (listeners[type] = listeners[type] || []).push(fn),
    fetch: (url) => {
      page.fetched.push(url)
      return fileStatus === 'down' ? Promise.reject(new TypeError('Load failed')) : Promise.resolve({ ok: fileStatus === 200, status: fileStatus })
    },
  }
  const loc = { pathname: '/s/tok/', search: '', hash: '', reload: () => page.reloads++ }
  const cons = { log() {}, info() {}, warn() {}, error() {}, debug() {} }
  const run = new Function('window', 'location', 'console', 'history', 'document', 'MutationObserver', 'performance', 'PopStateEvent', source)
  run(win, loc, cons, { state: {} }, { querySelector: () => null, head: {} }, class { observe() {} }, { now: () => 0 }, class {})
  for (const fn of listeners.message) fn({ source: parent, origin: 'https://imagi', data: { target: 'imagi-preview', cmd: 'hello' } })
  const levels = () => posted.filter((m) => m.type === 'console').map((m) => m.level)
  return { console: cons, listeners, page, levels }
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

function failHotUpdate(page) {
  page.console.error(new TypeError('Importing a module script failed.'))
  page.console.error('[vite] Failed to reload /src/apps/auth/styles/auth.css. This could be due to syntax errors or importing non-existent modules. (see errors above)')
}

test('a dropped update to a file that loads fine is a warning, and the page reloads once', async () => {
  const page = load(200)
  failHotUpdate(page)
  await sleep(800)
  assert.deepEqual(page.levels(), ['warn', 'warn'])
  assert.deepEqual(page.page.fetched, ['/s/tok/src/apps/auth/styles/auth.css'])
  assert.equal(page.page.reloads, 1)
})

test('an update dropped while the page is reloading is a warning', async () => {
  const page = load(200)
  page.listeners.pagehide[0]()
  failHotUpdate(page)
  await sleep(50)
  assert.deepEqual(page.levels(), ['warn', 'warn'])
  assert.equal(page.page.reloads, 0)
})

test('a file that really fails to load is reported as an error', async () => {
  const page = load(404)
  failHotUpdate(page)
  await sleep(100)
  assert.deepEqual(page.levels(), ['error', 'error'])
})

test("an app's own failed lazy import is still an error", async () => {
  const page = load(200)
  page.console.error(new TypeError('Failed to fetch dynamically imported module: /s/tok/src/views/Missing.tsx'))
  await sleep(1700)
  assert.deepEqual(page.levels(), ['error'])
})

test('other errors pass straight through', () => {
  const page = load(200)
  page.console.error('Uncaught ReferenceError: x is not defined')
  assert.deepEqual(page.levels(), ['error'])
})
