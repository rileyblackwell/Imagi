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

// -- element picker -----------------------------------------------------------

/** A page whose document can be picked from: returns what the bridge posts
 *  and a click that lands on the given element while picking. */
function pickerPage() {
  const posted = []
  const listeners = {}
  const docListeners = {}
  const parent = { postMessage: (m) => posted.push(m) }
  const win = { parent, addEventListener: (type, fn) => (listeners[type] = listeners[type] || []).push(fn) }
  const loc = { pathname: '/s/tok/services', search: '', hash: '', reload() {} }
  const doc = {
    querySelector: () => null,
    head: {},
    documentElement: { style: {}, appendChild() {} },
    createElement: () => ({ style: {}, remove() {} }),
    addEventListener: (type, fn) => (docListeners[type] = fn),
    removeEventListener: (type) => delete docListeners[type],
  }
  const cons = { log() {}, info() {}, warn() {}, error() {}, debug() {} }
  const run = new Function('window', 'location', 'console', 'history', 'document', 'MutationObserver', 'performance', 'PopStateEvent', source)
  run(win, loc, cons, { state: {} }, doc, class { observe() {} }, { now: () => 0 }, class {})
  const say = (cmd) => listeners.message.forEach((fn) => fn({ source: parent, origin: 'https://imagi', data: { target: 'imagi-preview', cmd } }))
  say('hello')
  return {
    picked: () => posted.filter((m) => m.type === 'picked'),
    pick(el) {
      say('pick')
      docListeners.click({ target: el, preventDefault() {}, stopPropagation() {} })
    },
    picking: () => !!docListeners.click,
  }
}

function element(tag, text, extra = {}) {
  return { tagName: tag.toUpperCase(), id: '', className: '', innerText: text, parentElement: null, ...extra }
}

test("a pick in a Vue app names the app's own component, not the router's", () => {
  const page = pickerPage()
  const view = { type: { __name: 'ServicesView', __file: '/app/frontend/vuejs/src/apps/home/views/ServicesView.vue' }, parent: null }
  const link = { type: { name: 'RouterLink' }, parent: view }
  page.pick(element('a', 'Book now', { __vueParentComponent: link }))
  const [msg] = page.picked()
  assert.equal(msg.path, '/services')
  assert.equal(msg.element.tag, 'a')
  assert.equal(msg.element.text, 'Book now')
  assert.equal(msg.element.component, 'ServicesView')
  assert.equal(msg.element.file, 'src/apps/home/views/ServicesView.vue')
  assert.equal(page.picking(), false)
})

test("a pick in a React app names the app's own component and its file", () => {
  const page = pickerPage()
  function Link() {}
  function ServiceCard() {}
  const card = { type: ServiceCard, _debugSource: { fileName: '/p/frontend/react/src/components/ServiceCard.jsx' }, return: null }
  const fiber = { type: Link, _debugSource: { fileName: '/p/node_modules/react-router/dist/index.js' }, return: { type: 'div', return: card } }
  page.pick(element('a', 'Haircut', { '__reactFiber$x1': fiber }))
  const [msg] = page.picked()
  assert.equal(msg.element.component, 'ServiceCard')
  assert.equal(msg.element.file, 'src/components/ServiceCard.jsx')
  assert.deepEqual(msg.element.chain, ['Link', 'ServiceCard'])
})

test('a pick in React 19 (no source info) still skips the router link', () => {
  const page = pickerPage()
  function NavLink() {}
  function SiteHeader() {}
  const fiber = { type: NavLink, return: { type: SiteHeader, return: null } }
  page.pick(element('a', 'Gallery', { '__reactFiber$x1': fiber }))
  const [msg] = page.picked()
  assert.equal(msg.element.component, 'SiteHeader')
  assert.equal(msg.element.file, '')
})
