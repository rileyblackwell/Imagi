// Compile React/TypeScript files the way Vite would (with esbuild, which
// Vite uses to strip types and turn JSX into JavaScript), and report what
// fails, before the files reach the app the preview serves. Like Vite, this
// checks syntax only, not types.
//
// Usage: node tsx_check.mjs <node_modules dir>
// stdin:  {"files": [{"path": "...", "source": "..."}]}
// stdout: {"ok": true, "problems": [{"file": "...", "error": "..."}]}
//         {"ok": false, "error": "..."} when esbuild can't be loaded.
import { createRequire } from 'node:module'
import path from 'node:path'

function message(e) {
  return `${(e && e.message) || String(e)}`.split('\n')[0]
}

const LOADERS = { '.tsx': 'tsx', '.jsx': 'jsx', '.ts': 'ts', '.js': 'js' }

async function main() {
  const modules = process.argv[2]
  let esbuild
  try {
    const require = createRequire(path.join(path.dirname(path.resolve(modules)), 'noop.js'))
    esbuild = require('esbuild')
  } catch (e) {
    process.stdout.write(JSON.stringify({ ok: false, error: `esbuild unavailable: ${message(e)}` }))
    return
  }
  let input = ''
  for await (const chunk of process.stdin) input += chunk
  const { files = [] } = JSON.parse(input || '{}')
  const problems = []
  for (const { path: file, source } of files) {
    const loader = LOADERS[path.extname(file)]
    if (!loader) continue
    try {
      await esbuild.transform(source, { loader, jsx: 'automatic', sourcefile: file, logLevel: 'silent' })
    } catch (e) {
      const errors = (e && e.errors) || []
      if (!errors.length) {
        problems.push({ file, error: message(e) })
        continue
      }
      for (const err of errors.slice(0, 5)) {
        const where = err.location ? ` (line ${err.location.line})` : ''
        problems.push({ file, error: `${err.text}${where}` })
      }
    }
  }
  process.stdout.write(JSON.stringify({ ok: true, problems }))
}

main().catch((e) => {
  process.stdout.write(JSON.stringify({ ok: false, error: message(e) }))
})
