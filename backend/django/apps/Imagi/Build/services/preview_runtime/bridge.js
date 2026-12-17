// Imagi preview bridge. Injected into the app's pages by the preview's Vite
// wrapper config (dev server only; it never reaches the app's own build).
// It tells the Imagi workspace around the iframe where the app is and what
// it logs, and takes a few commands back. Both directions are origin-checked:
// it answers only a parent whose origin matches __IMAGI_PARENT_RE__, and only
// after that parent has said hello.
;(function () {
  if (window.__imagiBridge || window.parent === window) return
  var PARENT_RE = new RegExp(__IMAGI_PARENT_RE__)
  var BASE = __IMAGI_BASE__ // "/s/<token>" with no trailing slash
  var parentOrigin = null
  var queue = []
  var MAX_QUEUE = 200
  var MAX_TEXT = 2000

  function post(msg) {
    msg.source = 'imagi-preview'
    if (!parentOrigin) {
      if (queue.length < MAX_QUEUE) queue.push(msg)
      return
    }
    try {
      window.parent.postMessage(msg, parentOrigin)
    } catch (e) {}
  }

  function clip(text) {
    text = String(text)
    return text.length > MAX_TEXT ? text.slice(0, MAX_TEXT) + '…' : text
  }

  function fmt(arg) {
    if (arg instanceof Error) return arg.stack || arg.message
    if (typeof arg === 'string') return arg
    try {
      return JSON.stringify(arg)
    } catch (e) {
      return String(arg)
    }
  }

  // The app's own path, without the preview's /s/<token> prefix.
  function appPath() {
    var p = location.pathname
    if (p.indexOf(BASE) === 0) p = p.slice(BASE.length) || '/'
    return p + location.search + location.hash
  }

  function nav() {
    var st = history.state || {}
    post({
      type: 'nav',
      path: appPath(),
      title: document.title,
      canGoBack: st.back != null,
      canGoForward: st.forward != null,
    })
  }

  // -- navigation ---------------------------------------------------------
  ;['pushState', 'replaceState'].forEach(function (name) {
    var orig = history[name]
    history[name] = function () {
      var out = orig.apply(this, arguments)
      setTimeout(nav, 0)
      return out
    }
  })
  window.addEventListener('popstate', function () { setTimeout(nav, 0) })
  window.addEventListener('hashchange', nav)
  new MutationObserver(function () { nav() }).observe(document.querySelector('title') || document.head, {
    childList: true, subtree: true, characterData: true,
  })

  // -- hot updates cut short -------------------------------------------------
  // While agents write files, Vite hot-swaps each one. When the page reloads
  // (a full reload, the build finishing, the dev server restarting) while an
  // update is still loading, the browser drops it and Vite logs "Failed to
  // reload <file>" after the browser's own import error ("Importing a module
  // script failed." in Safari, "Failed to fetch dynamically imported module"
  // in Chrome). The file itself is fine, so those are not app errors. Each is
  // held for a moment and checked: if the page is going away, or the file
  // loads now, it stays a warning (and the page reloads once to pick up the
  // latest code). Only a file that really fails to load is reported.
  var HMR_FAILED_RE = /^\[(?:vite|hmr)\] Failed to reload (\S+?)\.? This could be/
  var IMPORT_FAILED_RE = /Importing a module script failed|Failed to fetch dynamically imported module|error loading dynamically imported module/i
  var origFetchForCheck = window.fetch
  var leaving = false
  var held = []
  var heldTimer = null
  var recoverTimer = null
  function markLeaving() { leaving = true }
  window.addEventListener('pagehide', markLeaving)
  window.addEventListener('beforeunload', markLeaving)

  function asWarning(entry, why) {
    post({ type: 'console', level: 'warn', text: clip(entry.text + ' (' + why + ')'), ts: entry.ts })
  }
  function releaseHeld(failedPath) {
    var batch = held
    held = []
    if (heldTimer) { clearTimeout(heldTimer); heldTimer = null }
    if (!batch.length) return
    if (!failedPath) {
      // A lone import error with no hot update behind it is the app's own
      // (a lazy route that fails to load, say): report it as it is.
      for (var i = 0; i < batch.length; i++) post(batch[i])
      return
    }
    if (leaving) {
      for (var j = 0; j < batch.length; j++) asWarning(batch[j], 'page was reloading')
      return
    }
    checkFile(failedPath, batch, 0)
  }
  function checkFile(path, batch, attempt) {
    if (!origFetchForCheck) {
      for (var i = 0; i < batch.length; i++) post(batch[i])
      return
    }
    origFetchForCheck.call(window, BASE + path, { cache: 'no-store' }).then(function (r) {
      if (leaving || r.ok) {
        for (var i = 0; i < batch.length; i++) asWarning(batch[i], leaving ? 'page was reloading' : 'the file loads fine now')
        if (!leaving) recover()
      } else {
        for (var k = 0; k < batch.length; k++) post(batch[k])
      }
    }, function () {
      // The dev server may be restarting: look once more before reporting.
      if (leaving) {
        for (var i = 0; i < batch.length; i++) asWarning(batch[i], 'page was reloading')
      } else if (attempt < 2) {
        setTimeout(function () { checkFile(path, batch, attempt + 1) }, 2000)
      } else {
        for (var k = 0; k < batch.length; k++) post(batch[k])
      }
    })
  }
  function recover() {
    // The update that was dropped never reached the page: reload once to
    // show the latest code.
    if (recoverTimer) return
    recoverTimer = setTimeout(function () { leaving = true; location.reload() }, 600)
  }

  function onError(entry) {
    var m = HMR_FAILED_RE.exec(entry.text)
    if (m) {
      held.push(entry)
      releaseHeld(m[1])
      return true
    }
    if (IMPORT_FAILED_RE.test(entry.text)) {
      held.push(entry)
      if (!heldTimer) heldTimer = setTimeout(function () { heldTimer = null; releaseHeld(null) }, 1500)
      return true
    }
    return false
  }

  // -- console and errors ---------------------------------------------------
  ;['log', 'info', 'warn', 'error', 'debug'].forEach(function (level) {
    var orig = console[level]
    console[level] = function () {
      try {
        var text = Array.prototype.map.call(arguments, fmt).join(' ')
        var entry = { type: 'console', level: level === 'debug' ? 'log' : level, text: clip(text), ts: Date.now() }
        if (!(level === 'error' && onError(entry))) post(entry)
      } catch (e) {}
      return orig.apply(this, arguments)
    }
  })
  window.addEventListener('error', function (e) {
    var text = e.error ? fmt(e.error) : e.message
    if (!text && e.target && e.target !== window) {
      text = 'Failed to load ' + (e.target.src || e.target.href || e.target.tagName)
    }
    post({ type: 'console', level: 'error', text: clip(text || 'Unknown error'), ts: Date.now() })
  }, true)
  window.addEventListener('unhandledrejection', function (e) {
    post({ type: 'console', level: 'error', text: clip('Unhandled promise rejection: ' + fmt(e.reason)), ts: Date.now() })
  })

  // -- network --------------------------------------------------------------
  function shortUrl(u) {
    try {
      var url = new URL(u, location.href)
      if (url.origin !== location.origin) return url.href
      var p = url.pathname
      if (p.indexOf(BASE) === 0) p = p.slice(BASE.length) || '/'
      return p + url.search
    } catch (e) {
      return String(u)
    }
  }
  function isNoise(u) {
    // Vite's own module and HMR traffic is not the app's network activity.
    return /\/(@vite|@id|@fs|node_modules|src)\//.test(u) || /\.(vue|tsx?|jsx?|css)(\?|$)/.test(u)
  }
  var nextId = 1
  if (window.fetch) {
    var origFetch = window.fetch
    window.fetch = function (input, init) {
      var url = typeof input === 'string' ? input : (input && input.url) || String(input)
      var method = ((init && init.method) || (input && input.method) || 'GET').toUpperCase()
      var id = nextId++
      var started = performance.now()
      var promise = origFetch.apply(this, arguments)
      if (!isNoise(url)) {
        promise.then(function (r) {
          post({ type: 'net', id: id, method: method, url: shortUrl(url), status: r.status, ms: Math.round(performance.now() - started) })
        }, function () {
          post({ type: 'net', id: id, method: method, url: shortUrl(url), status: 0, ms: Math.round(performance.now() - started) })
        })
      }
      return promise
    }
  }
  var XHR = window.XMLHttpRequest
  if (XHR) {
    var open = XHR.prototype.open
    var send = XHR.prototype.send
    XHR.prototype.open = function (method, url) {
      this.__imagi = { method: String(method || 'GET').toUpperCase(), url: String(url) }
      return open.apply(this, arguments)
    }
    XHR.prototype.send = function () {
      var info = this.__imagi
      if (info && !isNoise(info.url)) {
        var id = nextId++
        var started = performance.now()
        var xhr = this
        xhr.addEventListener('loadend', function () {
          post({ type: 'net', id: id, method: info.method, url: shortUrl(info.url), status: xhr.status, ms: Math.round(performance.now() - started) })
        })
      }
      return send.apply(this, arguments)
    }
  }

  // -- element picker -----------------------------------------------------
  var picking = false
  var box = null
  function reactFiber(el) {
    for (var node = el; node; node = node.parentElement) {
      for (var key in node) {
        if (key.indexOf('__reactFiber$') === 0) return node[key]
      }
    }
    return null
  }
  // Components a router or the framework itself supplies: naming one of
  // these ("RouterLink", "Link") tells the agent nothing about where the
  // picked element lives, so the first of the app's own components is named.
  var LIBRARY = /^(RouterLink|RouterView|Link|NavLink|Outlet|Routes?|\w*Router|RouterProvider|KeepAlive|Transition|TransitionGroup|Teleport|Suspense|Fragment|StrictMode|Provider|Consumer)$/
  function ownFile(file) {
    return !!file && file.indexOf('/node_modules/') === -1
  }
  function reactComponentInfo(fiber) {
    // React apps: walk up the fiber tree, naming the function components.
    // React 18 dev builds say where each was written (_debugSource); 19 does
    // not, so there the app's own component is told by its name alone.
    var chain = []
    var own = ''
    var file = ''
    while (fiber && chain.length < 8) {
      var type = fiber.type
      if (typeof type === 'function') {
        var name = type.displayName || type.name || ''
        var src = fiber._debugSource && fiber._debugSource.fileName
        if (name && chain[chain.length - 1] !== name) chain.push(name)
        if (!own && name && !LIBRARY.test(name) && (!src || ownFile(src))) {
          own = name
          if (src) file = src
        }
      }
      fiber = fiber.return
    }
    return { component: own || chain[0] || '', chain: chain.slice(0, 6), file: file }
  }
  function componentInfo(el) {
    var fiber = reactFiber(el)
    if (fiber) return reactComponentInfo(fiber)
    var node = el
    while (node && !node.__vueParentComponent) node = node.parentElement
    var inst = node && node.__vueParentComponent
    var chain = []
    var own = ''
    var file = ''
    while (inst && chain.length < 8) {
      var type = inst.type || {}
      var name = type.name || type.__name || (type.__file ? type.__file.split('/').pop().replace(/\.vue$/, '') : '')
      if (name) chain.push(name)
      // The app's own single-file components carry __file in development;
      // the router's and the framework's do not (or sit in node_modules).
      if (!own && ownFile(type.__file) && !LIBRARY.test(name)) {
        own = name
        file = type.__file
      }
      inst = inst.parent
    }
    return { component: own || chain[0] || '', chain: chain.slice(0, 6), file: file }
  }
  function describe(el) {
    var text = (el.innerText || el.textContent || '').trim().replace(/\s+/g, ' ')
    var info = componentInfo(el)
    var cls = typeof el.className === 'string' ? el.className.trim().split(/\s+/).slice(0, 4).join('.') : ''
    return {
      tag: el.tagName.toLowerCase(),
      id: el.id || '',
      classes: cls,
      text: clip(text).slice(0, 160),
      component: info.component,
      chain: info.chain,
      file: info.file.replace(/^.*?\/(src\/)/, '$1'),
    }
  }
  function onMove(e) {
    if (!box) {
      box = document.createElement('div')
      box.style.cssText = 'position:fixed;z-index:2147483647;pointer-events:none;border:2px solid #4f8cff;background:rgba(79,140,255,.12);border-radius:3px;transition:all .05s'
      document.documentElement.appendChild(box)
    }
    var r = e.target.getBoundingClientRect()
    box.style.left = r.left + 'px'
    box.style.top = r.top + 'px'
    box.style.width = r.width + 'px'
    box.style.height = r.height + 'px'
  }
  function stopPicking() {
    picking = false
    document.removeEventListener('mousemove', onMove, true)
    document.removeEventListener('click', onPick, true)
    document.removeEventListener('keydown', onKey, true)
    if (box) { box.remove(); box = null }
    document.documentElement.style.cursor = ''
  }
  function onPick(e) {
    e.preventDefault()
    e.stopPropagation()
    var el = e.target
    stopPicking()
    post({ type: 'picked', element: describe(el), path: appPath() })
  }
  function onKey(e) {
    if (e.key === 'Escape') {
      stopPicking()
      post({ type: 'picked', element: null })
    }
  }
  function startPicking() {
    if (picking) return
    picking = true
    document.documentElement.style.cursor = 'crosshair'
    document.addEventListener('mousemove', onMove, true)
    document.addEventListener('click', onPick, true)
    document.addEventListener('keydown', onKey, true)
  }

  // -- commands from the workspace -------------------------------------------
  function router() {
    var el = document.querySelector('[data-v-app]') || document.getElementById('app')
    var app = el && el.__vue_app__
    return app && app.config && app.config.globalProperties && app.config.globalProperties.$router
  }
  function goto(p) {
    if (typeof p !== 'string' || p.charAt(0) !== '/' || p.charAt(1) === '/' || p.indexOf('\\') !== -1) return
    var r = router()
    if (r) r.push(p).catch(function () {})
    else if (document.getElementById('root') && reactFiber(document.getElementById('root').firstElementChild)) {
      // React Router follows the browser's history, so a push plus a
      // popstate moves it without a full reload.
      history.pushState(null, '', BASE + p)
      window.dispatchEvent(new PopStateEvent('popstate', { state: null }))
    } else location.assign(BASE + p)
  }

  window.addEventListener('message', function (e) {
    if (e.source !== window.parent || typeof e.origin !== 'string' || !PARENT_RE.test(e.origin)) return
    var d = e.data
    if (!d || typeof d !== 'object' || d.target !== 'imagi-preview' || typeof d.cmd !== 'string') return
    if (d.cmd === 'hello') {
      parentOrigin = e.origin
      var pending = queue
      queue = []
      post({ type: 'ready', path: appPath(), title: document.title })
      for (var i = 0; i < pending.length; i++) post(pending[i])
      nav()
      return
    }
    if (e.origin !== parentOrigin) return
    if (d.cmd === 'back') history.back()
    else if (d.cmd === 'forward') history.forward()
    else if (d.cmd === 'reload') { leaving = true; location.reload() }
    else if (d.cmd === 'navigate') goto(d.path)
    else if (d.cmd === 'pick') startPicking()
    else if (d.cmd === 'cancel-pick') stopPicking()
  })

  // The workspace's shortcuts keep working while focus is inside the app.
  window.addEventListener('keydown', function (e) {
    if (!(e.metaKey || e.ctrlKey) || e.altKey) return
    var k = String(e.key || '').toLowerCase()
    if (k === 'l' || k === 'j' || k === 'r' || (k === 'c' && e.shiftKey)) {
      e.preventDefault()
      post({ type: 'shortcut', key: k, shift: e.shiftKey })
    }
  }, true)

  window.__imagiBridge = { post: post, leaving: markLeaving }
  post({ type: 'loading', path: appPath() })
})()
