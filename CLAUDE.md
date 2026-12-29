# CLAUDE.md

## Project Overview

Imagi is an open source AI app builder. Each website or web app lives as a
project, and the **Build** workspace is where an agent writes the project's web
application from a chat conversation — scaffolding and editing a real React +
Django codebase and showing it in a live preview. Every new project is a React
(Vite, React Router, Zustand, Tailwind) frontend in `frontend/react/` plus a
Django backend in `backend/django/`; projects made before the switch keep their
Vue frontend in `frontend/vuejs/`, and the pipeline detects which one a project
has (`apps/Imagi/Build/services/frontend_stack.py`). Imagi's own frontend is
still Vue 3. Each project's hub
(`project-manager`) links to Build, and is where any future tools would sit.

## Test logins

Dev and prod test credentials live outside the repo in `~/.config/imagi/test-credentials.env`
— source it and use `$IMAGI_DEV_*` / `$IMAGI_PROD_*`. That file documents the rest.

```bash
set -a; . ~/.config/imagi/test-credentials.env; set +a
```

### Signing in during development

Don't type the password into the sign-in form. Get the dev account's auth token
and seed it into the frontend's storage instead:

```bash
bash .claude/hooks/dev-setup.sh dev-token
```

That prints `{"token": ..., "user": ...}` in exactly the shape `/auth/signin`
returns. Run it from anywhere in the worktree — it resolves its own paths, and
it is pre-approved in `.claude/settings.json` so it won't prompt. It reads the
existing account without touching it, and creates the account from the
credentials file above if the DB was reset. Then, in the preview browser:

```js
localStorage.setItem('token', JSON.stringify({ value: TOKEN, expires: Date.now() + 864e5 }))
localStorage.setItem('user', JSON.stringify(USER))
```

Navigate after setting both — `frontend/vuejs/src/shared/stores/auth.ts` reads
them on store init. The underlying command is
`apps/Auth/management/commands/seed_dev_user.py`; call it directly only to
create or reset an account, and pass `--password "$IMAGI_DEV_PASSWORD"` when you
do, or it will overwrite the documented credentials with its fallback defaults.

## Verification

Don't report work as done until it has been verified two ways.

**1. Run both test suites.** Frontend (Vitest):

```bash
cd frontend/vuejs && npm test
```

Backend (Django test runner):

```bash
cd backend/django && pipenv run python manage.py test
```

Frontend specs sit next to the code they cover, in `src/**/__tests__/*.spec.ts` —
e.g. `src/apps/imagi/build/stores/__tests__/projectStore.spec.ts` and
`src/shared/stores/__tests__/auth.spec.ts`. Backend tests are the per-app
`tests.py` (`apps/Auth/`, `apps/Payments/`, `apps/Imagi/ProjectManager/`, …) plus the
package at `apps/Imagi/Build/tests/`. Add coverage alongside the change in
whichever of those the code belongs to.

**2. Exercise it in the preview browser.** For anything the running app renders
or serves, start the dev servers from `.claude/launch.json` (`frontend-vite`,
`backend-django`) with `preview_start` — never `npm run dev` or `runserver` in a
shell. The harness assigns each a free port, so don't assume 5173/8000. Sign in
with the dev credentials above, drive the actual flow that changed, and read the
browser console, the network requests, and the server logs for errors before
calling it good. Verify it directly and show the result — a screenshot, a
response body, a log line — rather than asking the user to check by hand.

## Design system

Imagi's design system lives in a Design System artifact:
https://claude.ai/artifact/YQXZdAbFDZNJHnDjFwHBzw

It holds the color tokens (light and dark), type styles, spacing, radii,
shadows, component guidelines and the brand book. The code that defines them is
`frontend/vuejs/src/shared/styles/` (`frame.css` first, then `tokens.css`,
`buttons.css`, `nav-glass.css` and `lit-edge.css`) and `ImagiWordmark.vue`. Every page root
carries the class `frame`, which is where the tokens and type come from.

**Three colour looks, on every page, and nothing else:**

1. **Black and white:** white or near-black pages, ink text and buttons, grey
   hairlines.
2. **The daylight colours** (`--fm-art-dawn`, `-sky`, `-peach`, `-lilac` in
   `frame.css`): behind a picture or a live preview (`fm-art fm-art--sky lit-box`),
   behind a page's title on Docs, Settings and not found (`fm-art--words`), and on
   the chat's messages and the Threads summary in the workspace. Never behind a
   form, a list or a card: sign-in, pricing, projects and AI accounts sit on the
   plain page with a lit edge.
3. **The blended line** (peach, lilac, gold): the nav bar's lower edge, the lit
   edge of raised boxes (`lit-box`) and the wordmark's dot. Meters and working
   rings blend the same way (`--day-meter`, `--day-ring`).

A panel inside a painted frame has no lit edge of its own, because the frame has
it. Small marks (finished, needs you, stopped) take one daylight colour each
(`--day-*` and `.day-mark` in `tokens.css`) with their words in ink. The only
other colour is red (`--sl-bad`) for a problem, a delete or live recording, always
in or beside a word or an icon.
Never write a colour value in a component:
`shared/styles/__tests__/threeLooks.spec.ts` fails if one appears. The colours of
the apps people make, and Google's logo, are not Imagi's own.

**Six buttons, on every page, and nothing else** (`shared/styles/buttons.css`):

- **Main** (`btn`): black, white in dark. The one thing to do next.
- **Second** (`btn btn--second`): clear with a thin edge. The other choice.
- **Quiet** (`btn btn--quiet`): words only. Small actions, like Cancel.
- **Delete** (`btn btn--delete` with a bin icon first): a thin edge and red words,
  only where someone confirms deleting. `useConfirm` with `type: 'danger'` draws it.
- **Icon** (`btn btn--icon`): a round tool in a thin circle, with an `aria-label`.
  A bin on its own is red (`btn btn--icon btn--delete`), like the one on each app
  in the projects list.
- **Switch** (`switch` round plain `<button>`s): the view you're on is a
  black pill, white in dark, read from `aria-pressed`, `aria-checked` or `aria-selected`.

Big is for a page's main step; add `btn--sm` in toolbars, rows and cards. A page
places a button (`w-full`, `mt-3`) and never changes its height, padding, colour
or type: `shared/styles/__tests__/buttons.spec.ts` fails if one does. Menu rows,
side lists and links in a sentence are not buttons, but a side list
(`side-list`, the Settings menus) is drawn like a Switch where it becomes a row.

**Before any visual change** (a new page or component, restyling, colors, type,
spacing, copy tone), read the artifact's `project/README.md` with the Artifact
tool (`action: "read"`, `path: "project/README.md"`), plus `project/tokens.json`
or a component's `project/components/<Name>/README.md` when the change touches
them. Build with the existing tokens and classes rather than new literal values.

**After a change that alters the design language itself** (a new or changed
token, a new shared component, a new rule), update the artifact to match, as a
revision of the same URL, following the instructions its type gives when read
(send only the changed `project/` files). Code is the source of truth: if the
artifact and the code disagree, fix the artifact.
