"""
Initial AI build service.

When a user creates a project (their business), the name, description and any
style preferences they provided become the first build prompt for the coding
agent. The build runs in a background thread so project creation stays
fast; by the time the user enters build mode the workspace already has a
tailored starting point instead of the generic scaffold.

It runs the same way every other piece of building work does: the project's
main thread (the 'lead' conversation) opens with the founder's brief and
dispatches it to background subagents ('task' conversations). That gives
the first build the machinery every task already has — each builds in its own
git worktree, so the project the preview serves is never half-written, and
each result is merged in one step when it is finished and sound.

The build is bounded by wall-clock time, not by how much it manages to build:
the founder is waiting on it, so the whole thing — first runs plus any repair
runs — shares one deadline (IMAGI_BUILDER['INITIAL_BUILD_TIME_BUDGET_S'], sized
so the founder waits about half a minute) and ships whatever is finished and
sound when that runs out. This degrades safely because the project already
holds a working scaffold the moment it is created: a build that runs short
means less tailoring, never a broken app.

That deadline is why the pages are built in PARALLEL rather than one after
another. Half a minute is one good write, so a sequential build could only ever
produce a single page. Dispatching one subagent per page instead spends the same
half minute on all of them at once: wall-clock cost is the slowest page, not the
sum. What it does cost is money — three pages is three concurrent agent runs, so
roughly three times the tokens of a single-page build.

Each subagent owns exactly one file (PAGE_BRIEFS below), which is what makes
the parallelism safe on both ends. A self-contained file cannot reference a
component its author never got around to writing, so a run stopped by the clock
still merges; and because no two agents write the same path, the three worktree
merges never conflict. Everything else a web app needs — the React and Django
scaffolding, the auth app, and each page's route — is already on disk before
this runs, so no agent has to create the file that would make its own page
reachable.

"Sound" is enforced, not hoped for: a build cut short by a cap can leave a page
importing a component it never wrote, and Vite serves that as a "Failed to
resolve import" error instead of the app. Before a worktree is merged, the
frontend's import graph is checked; a page with dangling references gets a
follow-up repair run from whatever time is left, and one that still doesn't
resolve is never merged — that page keeps its clean, working scaffold while its
siblings ship.

A third check asks whether the home page still links to the sign-in and
register pages, since a wholesale rewrite can quietly drop them and leave auth
nothing points at. That one earns a repair run but never costs the build: a page
that loads and is hard to sign into still beats the scaffold, so an unrepaired
one is merged anyway.

Sign-in and registration are never built here: every project ships Imagi's
prebuilt auth, which the agents cannot change. Once the home page lands, one
more thread restyles those pages to match it, in the background and outside
this build's deadline (auth_restyle_service).

The pages are presentational and call no API, so each one lands on its own.
The first build stops there: the project keeps its prebuilt Django backend,
not built out, and backend work comes later when the founder asks the
coordinator for it (Riley, 2026-12-15). With IMAGI_BUILDER's
INITIAL_BUILD_BACKEND on, one more thread builds the backend beside the pages
and then connects them to it (backend_build_service).

Build progress is tracked on the existing Project.generation_status field
('generating' -> 'completed'/'failed'). Because each page stands alone, this is
not all-or-nothing: the build counts as completed when at least one page landed,
and every page that did not simply keeps its placeholder.
"""

import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone

from .auth_restyle_service import queue_auth_restyle
from .backend_build_service import queue_backend_build, queue_page_wiring

logger = logging.getLogger(__name__)
# One line per first build saying where the wait for its home page went.
timing_logger = logging.getLogger('imagi.timing')

# Shown in the workspace as the subagents' thread names.
TASK_TITLE = 'Initial build'


class PageBrief:
    """One page of the first build: who writes what, and what it should be.

    ``requirements`` is the page-specific half of the brief; the shared half
    (the clock, the one-file rule, the design direction, the hard rules) lives
    in coding_agent.INITIAL_BUILD_INSTRUCTIONS, which every page subagent runs
    on.
    """

    def __init__(self, slug, title, view_path, route, summary, requirements):
        self.slug = slug
        self.title = title
        self.view_path = view_path
        self.route = route
        self.summary = summary
        self.requirements = requirements

    @property
    def task_title(self):
        return f'{TASK_TITLE} — {self.slug} page'

    @property
    def goal(self):
        """What the thread's card says it is doing, in the owner's words.

        Without one the card falls back to the opening message, which for a
        first build is the whole engineering brief.
        """
        return f'Build {self.summary}.'


# The three pages of a first build, each dispatched to its own subagent. Their
# routes and placeholder views are scaffolded at project creation
# (Build.services.codegen.prebuilt_apps), so every one of these files already
# exists and is already routed before any agent starts.
PAGE_BRIEFS = (
    PageBrief(
        slug='home',
        title='Home page',
        view_path='frontend/react/src/apps/home/views/HomeView.tsx',
        route='/',
        summary='the landing page — the first thing anyone sees',
        requirements="""Build the landing page's content: a hero that says plainly what this business does and for whom, two well-differentiated content sections (what it offers, how it works, proof or testimonials — whichever two this business actually needs), and a closing call to action.

The sign-in pages are prebuilt at '/auth/signin' and '/auth/register', and the shared header already links to both. Make the hero's primary call to action a <Link> (from 'react-router') to '/auth/register' worded for this business ("Start your free trial", "Book a table"). Keep that path exact. Do NOT open, restyle, or modify anything under 'frontend/react/src/apps/auth/'.""",
    ),
    PageBrief(
        slug='about',
        title='About page',
        view_path='frontend/react/src/apps/home/views/AboutView.tsx',
        route='/about',
        summary='the about page — who is behind this business and why it exists',
        requirements="""Build the about page's content: an opening that states what the business stands for, then the story of why it exists, how it works or what it believes, the people or craft behind it, and a few concrete numbers or milestones if they fit — written as this specific business would, concrete and grounded. Close with a call to action pointing at '/contact'. Do not import the auth store.""",
    ),
    PageBrief(
        slug='contact',
        title='Contact page',
        view_path='frontend/react/src/apps/home/views/ContactView.tsx',
        route='/contact',
        summary='the contact page — how a customer reaches this business',
        requirements="""Build the contact page's content: a short line on what to get in touch about, a contact form (name, email, message, plus any field this business needs) laid out properly, and the other ways to reach the business (email, phone, location or hours) alongside it. The form is presentational only: keep its values in local state (useState) and on submit show an inline "thanks, we'll be in touch" confirmation; do NOT post it anywhere and do not add a backend endpoint. Do not import the auth store.""",
    ),
)


def _lead_ack(pages, planning=False) -> str:
    """The lead thread's acknowledgement of the dispatch it just made.

    Written directly rather than generated: the lead's only job here is to hand
    the briefs over, and a model call to produce one fixed sentence would add
    latency and cost to project creation. ``planning`` says the pages after
    home are still being chosen; _more_threads_note follows once they are.
    """
    if planning:
        return (
            "On it. I've started a thread on your home page, and your app opens "
            "as soon as it's ready. Meanwhile I'm working out which other pages "
            "your business needs."
        )
    names = ', '.join(p.slug for p in pages)
    if len(pages) == 1:
        return (
            "On it — I've started a thread to build the first version of "
            "your app. You can watch it work there; I'll let you know when "
            "it's done."
        )
    return (
        f"On it — I've started {len(pages)} threads to build the first "
        f"version of your app, one per page ({names}), all working at the same "
        "time. You can watch them work there; I'll let you know when "
        "they're done."
    )


def _more_threads_note(pages) -> str:
    """The lead's second message: the pages it planned after home."""
    labels = [getattr(p, 'label', None) or p.title.replace(' page', '') for p in pages]
    listed = labels[0] if len(labels) == 1 else ', '.join(labels[:-1]) + f' and {labels[-1]}'
    noun = 'thread' if len(pages) == 1 else 'threads'
    return (
        f"I've also started {len(pages)} {noun} for the rest of your site: {listed}. "
        "They're in your app's navigation already, and each one fills in as soon as it's finished."
    )


def build_founder_brief(
    name: str,
    description: str,
    design_preferences: str = "",
    app_details: str = "",
) -> str:
    """The main thread's opening message: the app, as the founder gave it.

    The founder reads this as their own first message, so it carries what they
    typed at project creation and none of the page briefs' engineering
    instructions, which go to the page threads alone.
    """
    brief = f"Build the first version of my app.\n\nApp name: {name}\n\nWhat it does:\n{description}"
    details = (app_details or "").strip()
    if details:
        brief += f"\n\nHow the app should run:\n{details}"
    design = (design_preferences or "").strip()
    if design:
        brief += f"\n\nDesign & style:\n{design}"
    return brief


def build_initial_prompt(
    name: str,
    description: str,
    design_preferences: str = "",
    page: PageBrief = None,
    app_details: str = "",
    siblings=(),
    current_view: str = "",
) -> str:
    """Compose one page subagent's brief from the founder's inputs.

    Kept intentionally short: the framing, the freedom to build whatever the
    business needs, the design direction, and the guardrails (keep auth, no
    payments) all live in the initial-build system prompt
    (coding_agent.INITIAL_BUILD_INSTRUCTIONS), which every page shares. This
    message hands over the business being built and the one page this subagent
    owns.

    ``page`` defaults to the home page, which is also what the founder sees as
    the opening message of their main thread. ``siblings`` is the whole page
    plan when it is known (it is not yet when the home page starts), so a page
    can mention the others by name without linking to them by hand.
    ``current_view`` is the page file as it stands, handed over so the thread
    can write straight away instead of spending a model turn reading it.
    """
    page = page or PAGE_BRIEFS[0]

    prompt = f"""This is the first build of a brand-new project — build the first version of this business's web app.

Business name: {name}

Business description (written by the founder):
{description}

Read this as the app's functional brief. Before writing code, work out from it the main things the app keeps track of (for example customers, bookings, products) and what visitors can do with them. Build your page to fit that picture, and use the same names for those things as the founder does, so your page matches the pages your siblings are building."""

    details = (app_details or "").strip()
    if details:
        # The non-functional side: how many people, how quick, when it's busy.
        prompt += f"""

How the app should run (from the founder):
{details}

Build for these needs, and keep them out of the page's copy."""

    design = (design_preferences or "").strip()
    if design:
        prompt += f"\n\nDesign & style preferences (from the founder):\n{design}"

    prompt += f"""

Your page: {page.summary}.
Rewrite '{page.view_path}' (routed at '{page.route}'), and no other file. Your siblings are building the other pages at the same time.{_sibling_line(page, siblings)}

{page.requirements}"""
    if current_view.strip():
        prompt += f"\n\nThe file as it stands now (no need to read it):\n```tsx\n{current_view.strip()}\n```"
    return prompt


def _sibling_line(page, siblings) -> str:
    others = [p for p in siblings if p.slug != page.slug]
    if not others:
        return ''
    listed = ', '.join(f"'{p.route}' ({p.summary})" for p in others)
    return f" The site's other pages: {listed}."


def build_repair_prompt(problems, router_problems=(), auth_problems=(), sfc_problems=()) -> str:
    """Ask the subagent to fix what is keeping its build from being applied.

    Covers the three blocking defects — references to files that were never
    created, components that don't compile, and an app router that stopped
    handing its routes to the root router — plus the one advisory defect: a home page that no longer links to
    the prebuilt sign-in and register pages.
    """
    from apps.Imagi.Build.services.frontend_integrity import (
        describe_auth_link_problems,
        describe_router_contract_problems,
        describe_sfc_problems,
        describe_unresolved_imports,
    )

    sections = ["Your build is not finished and cannot be shown to the founder yet."]

    if sfc_problems:
        sections.append(
            "These components don't compile, so Vite answers the page with an "
            f"error instead of showing it:\n\n{describe_sfc_problems(sfc_problems)}"
            "\n\nFix the markup or code at each spot (most often a closing tag "
            "with no matching opening tag, or one left unclosed)."
        )

    if problems:
        sections.append(
            "The frontend references files that do not exist, so the app fails "
            "to load with a \"Failed to resolve import\" error. Fix every one "
            f"of these:\n\n{describe_unresolved_imports(problems)}\n\n"
            "For each: either create the missing file properly, or remove the "
            "reference and whatever depends on it (including its route entry). "
            "If it is an image or media file, remove it — this project has no "
            "image assets and you cannot create them; use a CSS gradient, a "
            "colored block, or an inline <svg> instead."
        )

    if router_problems:
        sections.append(
            "An app's router module no longer hands its routes to the project's "
            "root router, which means every page 404s — including the home page:"
            f"\n\n{describe_router_contract_problems(router_problems)}\n\n"
            "Restore the contract: the app's 'router/index.tsx' must import its "
            "view components and export a plain routes array, like\n"
            "    import type { RouteObject } from 'react-router'\n"
            "    import HomeView from '../views/HomeView'\n"
            "    export const routes: RouteObject[] = [\n"
            "      { path: '/', id: 'home-view', element: <HomeView /> }\n"
            "    ]\n"
            "Do NOT call createBrowserRouter or render a <RouterProvider> in an "
            "app router — 'frontend/react/src/router' already does that and "
            "globs up every app's routes."
        )

    if auth_problems:
        sections.append(
            "Your home page dropped the links to the project's prebuilt "
            "sign-in and register pages, so there is now no way into them:"
            f"\n\n{describe_auth_link_problems(auth_problems)}\n\n"
            "Add them back to the page you wrote, styled to match it: a "
            "'Sign in' <Link> to '/auth/signin' in the header, and a "
            "create-account <Link> to '/auth/register' as the header's "
            "and the hero's call to action (word it for this business). Keep "
            "both paths exact, and leave 'frontend/react/src/apps/auth/' "
            "itself untouched — those pages already work."
        )

    sections.append(
        "Do not start any new pages or features — this run is only to make what "
        "you already built load cleanly. Then summarize what you fixed."
    )
    return "\n\n".join(sections)


def start_home_page_early(project) -> bool:
    """Send the home page's first model call now, before the project is set up.

    That call (the page, written in one go) is nearly all of the founder's
    wait, and it needs nothing but what they typed: the scaffold it rewrites
    is the same for every project. So it goes out as soon as the project row
    exists, and the project's files, the build thread and its worktree are
    set up while the page is being written (head_start). Best-effort, and
    only for a home page on a GPT model.
    """
    from apps.Imagi.Build.services import head_start
    from apps.Imagi.Build.services.base_agent import ANTHROPIC_API_KEY
    from apps.Imagi.Build.services.codegen.prebuilt_apps.home_react import HOME_VIEW_TSX

    if not ANTHROPIC_API_KEY:
        return False
    builder = getattr(settings, 'IMAGI_BUILDER', {})
    home = (_pages_to_build(builder) if builder.get('INITIAL_BUILD_PAGES') else PAGE_BRIEFS)[0]
    if home.slug != 'home':
        return False
    model, service_tier = _page_model(builder, home)
    prompt = build_initial_prompt(
        project.name, project.description, getattr(project, 'design_preferences', ''), home,
        app_details=getattr(project, 'app_details', ''),
        current_view=HOME_VIEW_TSX,
    )
    sent = head_start.begin(project.pk, model, service_tier, prompt)
    if sent and builder.get('INITIAL_BUILD_QUICK_HOME', True):
        from . import quick_home

        user_id = project.user_id
        _quick_copy[project.pk] = quick_home.request_copy(
            model, service_tier, project.name, project.description,
            getattr(project, 'app_details', ''), getattr(project, 'design_preferences', ''),
            meter=lambda m, tier, usage: _meter_quick_home(user_id, m, tier, usage),
        )
    return sent


# The site's shared look (colours, corners, fonts), which every page uses.
THEME_PATH = 'frontend/react/src/apps/home/styles/theme.css'

# The quick home page's words, asked for at Create (quick_home), by project.
_quick_copy = {}


def _meter_quick_home(user_id, model, service_tier, usage):
    """The quick page's words draw on the plan allowance like any run."""
    from django.contrib.auth import get_user_model
    from apps.Imagi.Build.services.base_agent import usage_payload
    from apps.Imagi.Build.services.models_service import pricing_model_id
    from apps.Imagi.Build.services.usage_limits import record_usage

    pricing_id = pricing_model_id(model, service_tier)
    payload = usage_payload(usage, pricing_id)
    if not payload:
        return
    try:
        record_usage(
            get_user_model().objects.get(pk=user_id), pricing_id,
            payload['input_tokens'], payload['output_tokens'],
            cost_usd=payload.get('cost_usd'),
        )
    except Exception as e:
        logger.warning("Could not meter the quick home page: %s", e)
    finally:
        close_old_connections()


def _meter_page_plan(user, model, usage):
    """The first build's page plan draws on the plan allowance like any run.

    Runs on the build's own thread, so unlike _meter_quick_home it leaves the
    thread's database connection alone.
    """
    from apps.Imagi.Build.services.base_agent import usage_payload
    from apps.Imagi.Build.services.usage_limits import record_usage

    payload = usage_payload(usage, model)
    if not payload:
        return
    try:
        record_usage(
            user, model, payload['input_tokens'], payload['output_tokens'],
            cost_usd=payload.get('cost_usd'),
        )
    except Exception as e:
        logger.warning("Could not meter the first build's page plan: %s", e)


def _land_quick_home(project_id, project_name, project_path, home_landed, landed_at):
    """Put the quick home page up while the full one is still being written.

    The hero goes up as soon as its words are in (and opens the project),
    then the page again with every section once the rest have streamed in.
    Gives up quietly if the words don't come, or once the full page got there
    first. Writes straight into the project the preview serves; the full
    page's merge goes over it.
    """
    from apps.Imagi.Build.services.codegen.prebuilt_apps.home import THEME_CSS
    from apps.Imagi.Build.services.codegen.prebuilt_apps.home_react import HOME_VIEW_TSX
    from apps.Imagi.Build.services.app_pictures import app_changed
    from apps.Imagi.Build.services.version_control_service import canonical_repo_lock
    from ..models import Project
    from . import quick_home

    pending = _quick_copy.pop(project_id, None)
    if pending is None:
        return
    view = os.path.join(project_path, PAGE_BRIEFS[0].view_path)
    theme_path = os.path.join(project_path, THEME_PATH)

    def set_theme(copy):
        """Give the shared theme the business's colours, once, if no one
        has changed it yet: every page and the header take theirs from it."""
        with canonical_repo_lock(project_path):
            try:
                with open(theme_path, encoding='utf-8') as f:
                    if f.read() != THEME_CSS:
                        return
            except FileNotFoundError:
                return
            tmp = f'{theme_path}.imagi-quick'
            with open(tmp, 'w', encoding='utf-8') as f:
                f.write(quick_home.theme(copy))
            os.replace(tmp, theme_path)

    def put_up(copy, over):
        """Write the quick page if the view is still ``over`` allows."""
        with canonical_repo_lock(project_path):
            if home_landed:
                return False
            with open(view, encoding='utf-8') as f:
                if not over(f.read()):
                    return False
            tmp = f'{view}.imagi-quick'
            with open(tmp, 'w', encoding='utf-8') as f:
                f.write(quick_home.render(project_name, copy))
            os.replace(tmp, view)
        return True

    try:
        try:
            hero = pending.hero.result(timeout=20)
        except Exception as e:
            logger.warning("No quick home page for project %s: %s", project_id, e)
            return
        set_theme(hero)
        if not put_up(hero, lambda current: current == HOME_VIEW_TSX):
            return
        Project.objects.filter(pk=project_id).update(
            generation_status='completed', last_generated_at=timezone.now(),
        )
        landed_at['quick'] = time.monotonic()
        app_changed(project_id)
        timing_logger.info(
            "first build project=%s quick home up (hero words took %.1fs)",
            project_id, hero.get('_seconds', 0),
        )
        try:
            full = pending.full.result(timeout=20)
        except Exception as e:
            logger.warning("Quick home page for project %s stays a hero: %s", project_id, e)
            return
        if full is not hero and put_up(full, lambda current: quick_home.QUICK_HOME_MARKER in current):
            app_changed(project_id)
    except Exception:
        logger.exception("Could not put up the quick home page for project %s", project_id)
    finally:
        close_old_connections()


def start_initial_build(project, user) -> bool:
    """Kick off the initial AI build for a freshly created project.

    Marks the project as 'generating' synchronously (so the status is
    already correct when the create response returns) and runs the agent
    in a daemon thread. Returns False when no AI provider is configured.
    """
    from apps.Imagi.Build.services.base_agent import ANTHROPIC_API_KEY

    if not ANTHROPIC_API_KEY:
        logger.warning(
            "ANTHROPIC_KEY not configured - skipping initial AI build for project %s",
            project.pk,
        )
        return False

    from ..models import Project

    Project.objects.filter(pk=project.pk).update(generation_status='generating')
    project.generation_status = 'generating'

    thread = threading.Thread(
        target=_run_initial_build,
        args=(project.pk, user.pk),
        name=f"initial-build-{project.pk}",
        daemon=True,
    )
    thread.start()
    logger.info("Initial AI build started in background for project %s", project.pk)
    return True


def _ensure_lead_conversation(service, user, project_id, model):
    """The project's main thread, created if this is its first use.

    The workspace converges on the same row (its create endpoint returns an
    existing live lead rather than making a second one), so opening it here
    means the founder finds the first build already in their main thread
    instead of an empty workspace.
    """
    from apps.Imagi.Build.models import AgentConversation

    lead = AgentConversation.objects.filter(
        user=user, project_id=project_id, kind='lead', archived_at__isnull=True
    ).order_by('created_at').first()
    if lead is not None:
        return lead
    return service.create_conversation(
        user, model, project_id=project_id, title='Main thread', kind='lead'
    )


def _open_lead_thread(service, lead, prompt, tasks, planning=False):
    """Record the dispatch in the main thread, the way a real one reads.

    The founder's brief becomes the opening user message and the lead's
    acknowledgement carries a reference to every subagent thread it started, so
    the transcript and its "watch the subagent" links match every later
    dispatch.
    """
    from apps.Imagi.Build.services.base_agent import (
        build_message_metadata,
        dispatch_task_refs,
    )

    service.add_user_message(lead, prompt)
    service.add_assistant_message(
        lead,
        _lead_ack([t.page for t in tasks], planning=planning),
        build_message_metadata(
            dispatched_tasks=dispatch_task_refs(
                [{'conversation_id': t.id, 'title': t.title} for t in tasks]
            )
        ),
    )


def _record_more_threads(service, lead, tasks):
    """Add the threads planned after home to the main thread, linked the same
    way as the first dispatch."""
    from apps.Imagi.Build.services.base_agent import (
        build_message_metadata,
        dispatch_task_refs,
    )

    service.add_assistant_message(
        lead,
        _more_threads_note([t.page for t in tasks]),
        build_message_metadata(
            dispatched_tasks=dispatch_task_refs(
                [{'conversation_id': t.id, 'title': t.title} for t in tasks]
            )
        ),
    )


def _create_build_task(user, lead, project_id, model, prompt, page):
    """Create the subagent conversation one page of the first build runs in.

    An ordinary kind='task' child of the lead: it gets a git worktree of its
    own, auto-applies when it finishes cleanly, and reports back through the
    lead's check-in queue — all of it existing machinery. Siblings differ only
    in their title and the page brief they were queued with.
    """
    from apps.Imagi.Build.models import AgentConversation, SystemPrompt
    from apps.Imagi.Build.services.coding_agent import INITIAL_BUILD_INSTRUCTIONS

    task = AgentConversation.objects.create(
        user=user,
        model_name=model,
        project_id=project_id,
        mode='agent',
        title=page.task_title,
        goal=page.goal,
        kind='task',
        parent=lead,
        review_status='active',
        queued_prompt=prompt,
        # Claimed for this build's own runner from the start: the thread
        # scheduler starts any staged thread nobody is running, and this one
        # is about to be run right here.
        run_started_at=timezone.now(),
    )
    SystemPrompt.objects.create(
        conversation=task, content=INITIAL_BUILD_INSTRUCTIONS
    )
    # Carried in memory only, so the runner knows which page this task owns
    # without re-deriving it from the title.
    task.page = page
    return task


def _fallback_model(builder):
    """The model a first-build page is rebuilt on when its GPT run can't go."""
    return (
        builder.get('INITIAL_BUILD_FALLBACK_MODEL')
        or builder.get('DEFAULT_MODEL')
        or 'claude-opus-5-6'
    )


def _page_model(builder, page):
    """The model and OpenAI service tier one page of the first build runs on.

    Every page runs on INITIAL_BUILD_MODEL in INITIAL_BUILD_SERVICE_TIER (GPT
    6 Luna on Fast; Riley, 2026-10-16), unless INITIAL_BUILD_HOME_MODEL puts
    the home page, which the project waits on, on a model and tier of its
    own. Without an OpenAI key a GPT page runs on the fallback model instead,
    rather than failing the pages the founder is waiting on.
    """
    model = builder.get('INITIAL_BUILD_MODEL') or builder.get('DEFAULT_MODEL')
    service_tier = builder.get('INITIAL_BUILD_SERVICE_TIER') or None
    if page.slug == 'home' and builder.get('INITIAL_BUILD_HOME_MODEL'):
        model = builder['INITIAL_BUILD_HOME_MODEL']
        service_tier = builder.get('INITIAL_BUILD_HOME_SERVICE_TIER') or None
    from apps.Imagi.Build.services.api_keys import read_api_key
    from apps.Imagi.Build.services.models_service import get_model_provider

    if get_model_provider(model) == 'openai' and not read_api_key('OPENAI_KEY'):
        fallback = _fallback_model(builder)
        logger.warning(
            "OPENAI_KEY is not set, so the first build's %s page runs on %s instead of %s",
            page.slug, fallback, model,
        )
        return fallback, None
    return model, service_tier


def _run_one_page(page, task, user_id, project_id, prompt, builder, deadline_at,
                  on_page_written=None) -> bool:
    """Worker body: build one page and land it, on its own thread.

    Gets its own agent service and its own database connection — neither is
    safe to share across threads — and returns whether this page's work reached
    the project. Never raises: one page failing must not take its siblings
    down with it.
    """
    close_old_connections()
    try:
        from django.contrib.auth import get_user_model
        from apps.Imagi.Build.services.base_agent import ImagiAgentService

        user = get_user_model().objects.get(pk=user_id)
        model, service_tier = _page_model(builder, page)

        def service_on(model, service_tier=None):
            service = ImagiAgentService(
                model=model, agent_kind='initial_build', service_tier=service_tier
            )
            service.on_page_written = on_page_written
            return service

        # A page on a GPT model is rebuilt on the fallback model when that
        # run fails outright, e.g. an exhausted OpenAI balance, rather than
        # leaving the founder on a placeholder.
        fallback_model = _fallback_model(builder)
        fallback = (lambda: service_on(fallback_model)) if model != fallback_model else None
        return _build_and_apply(
            service_on(model, service_tier), task, user, project_id, prompt, builder,
            deadline_at, fallback=fallback,
        )
    except Exception:
        logger.exception(
            "Initial AI build of the %s page crashed for project %s",
            page.slug,
            project_id,
        )
        return False
    finally:
        close_old_connections()


def _run_initial_build(project_id: int, user_id: int) -> None:
    """Thread body: build the home page first, plan the rest, land each page.

    The home page starts the moment the project exists, on its own model and
    deadline (_page_model), and the project opens as soon as it lands. While
    it runs, the pages after it are planned for this business
    (initial_page_plan) and routed, then built alongside it, up to
    INITIAL_BUILD_MAX_PARALLEL_PAGES at once. Each
    page merges itself as it finishes (the merge takes an exclusive lock on
    the project's git repo, so simultaneous finishes serialize safely) and
    joins the site's navigation, which the preview hot-reloads.
    """
    close_old_connections()
    from ..models import Project
    from . import initial_page_plan

    try:
        from django.contrib.auth import get_user_model
        from apps.Imagi.Build.services.base_agent import ImagiAgentService

        thread_started = time.monotonic()
        project = Project.objects.get(pk=project_id)
        user = get_user_model().objects.get(pk=user_id)
        # How long the project waited for this thread, from its creation.
        queued_s = (timezone.now() - project.created_at).total_seconds()

        builder = getattr(settings, 'IMAGI_BUILDER', {})
        model = builder.get('INITIAL_BUILD_MODEL') or builder.get('DEFAULT_MODEL')
        design = getattr(project, 'design_preferences', '')
        app_details = getattr(project, 'app_details', '')

        def prompt_for(page, siblings=()):
            return build_initial_prompt(
                project.name, project.description, design, page,
                app_details=app_details, siblings=siblings,
                current_view=_read_view(project.project_path, page.view_path),
            )

        # agent_kind pins the first-build persona (its prompt and design
        # direction) onto what is otherwise a plain background task.
        service = ImagiAgentService(model=model, agent_kind='initial_build')

        # A fixed page list in settings skips the plan (and is what the
        # fallback below uses when no plan can be made).
        fixed = builder.get('INITIAL_BUILD_PAGES')
        pages = _pages_to_build(builder) if fixed else [PAGE_BRIEFS[0]]
        home = pages[0]

        # The main thread outlives the build — it is where the founder keeps
        # chatting — so it runs on the everyday default, not the build model.
        lead = _ensure_lead_conversation(
            service, user, project_id, builder.get('DEFAULT_MODEL') or model
        )
        founder_brief = build_founder_brief(
            project.name, project.description, design, app_details=app_details,
        )

        max_parallel = max(1, builder.get('INITIAL_BUILD_MAX_PARALLEL_PAGES') or 6)
        # Home alone races the clock; every other page gets its own budget,
        # counted from when it starts (_build_and_apply), not a shared one.
        time_budget = builder.get('INITIAL_BUILD_TIME_BUDGET_S', 60)
        home_deadline = time.monotonic() + time_budget if time_budget else None

        applied = {}
        with ThreadPoolExecutor(
            max_workers=max_parallel, thread_name_prefix=f'initial-build-{project_id}'
        ) as pool:
            def submit(task, deadline_at=None, on_page_written=None):
                return pool.submit(
                    _run_one_page, task.page, task, user_id, project_id,
                    task.queued_prompt, builder, deadline_at, on_page_written,
                )

            # The home page's first request may already be out (sent when
            # Create was clicked); its run must ask with the same prompt.
            from apps.Imagi.Build.services import head_start

            home_task = _create_build_task(
                user, lead, project_id, _page_model(builder, home)[0],
                head_start.prompt_for(project_id) or prompt_for(home), home,
            )
            home_landed = {}

            def land(context, path):
                try:
                    if _land_page_early(project_id, project.project_path, context, path):
                        home_landed['at'] = time.monotonic()
                finally:
                    close_old_connections()

            def land_home(context, path):
                # Called from inside the run's event loop, where the ORM
                # refuses to run, so on a thread of its own.
                landing = threading.Thread(
                    target=land, args=(context, path), name=f'initial-build-{project_id}-land',
                )
                landing.start()
                landing.join()
            _open_lead_thread(
                service, lead, founder_brief, [home_task], planning=not fixed,
            )
            futures = {submit(home_task, home_deadline, land_home): home_task}
            home_submitted = time.monotonic()
            quick_landed = {}
            if project_id in _quick_copy:
                threading.Thread(
                    target=_land_quick_home,
                    args=(project_id, project.name, project.project_path, home_landed, quick_landed),
                    name=f'initial-build-{project_id}-quick', daemon=True,
                ).start()

            # Plan the rest while the home page builds.
            if fixed:
                rest = pages[1:]
            else:
                rest = initial_page_plan.plan_pages(
                    project.name, project.description, app_details, design,
                    builder=builder, page_brief_cls=PageBrief,
                    meter=lambda m, usage: _meter_page_plan(user, m, usage),
                ) or list(PAGE_BRIEFS[1:])
            plan = [home] + rest
            if not fixed:
                # Every planned page goes in the navigation now; the ones
                # still building say so if a visitor gets there first.
                initial_page_plan.scaffold_pages(project.project_path, plan, plan)

            rest_tasks = [
                _create_build_task(
                    user, lead, project_id, _page_model(builder, page)[0],
                    prompt_for(page, plan), page,
                )
                for page in rest
            ]
            if rest_tasks:
                _record_more_threads(service, lead, rest_tasks)
            for task in rest_tasks:
                futures[submit(task)] = task

            # Off by default: the first build is pages only. When switched
            # on, the app's server side is built while the pages are
            # written, then connected to them (backend_build_service).
            backend_task = None
            if builder.get('INITIAL_BUILD_BACKEND', False):
                backend_task = queue_backend_build(project_id, user_id, plan)

            for future in as_completed(futures):
                page = futures[future].page
                applied[page.slug] = future.result()
                if page.slug == home.slug and home_landed:
                    # Opened the moment it was written (_land_page_early);
                    # its merge has caught up now.
                    applied[page.slug] = True
                    _log_home_timing(
                        project_id, queued_s, thread_started, home_submitted,
                        futures[future], ready_at=home_landed['at'],
                    )
                    _resync_project_files(project_id)
                    queue_auth_restyle(project_id, user_id)
                    continue
                if not applied[page.slug]:
                    continue
                if page.slug == home.slug:
                    # Open the project now rather than when the slowest page
                    # finishes: the founder lands on the home page, and the
                    # others merge into the running preview as they finish.
                    # The founder is waiting on this flag, so it goes first;
                    # the mirror catches up right after.
                    Project.objects.filter(pk=project_id).update(
                        generation_status='completed',
                        last_generated_at=timezone.now(),
                    )
                    _log_home_timing(
                        project_id, queued_s, thread_started, home_submitted,
                        futures[future],
                    )
                    _resync_project_files(project_id)
                    logger.info(
                        "Initial AI build of project %s: home page applied, project ready",
                        project_id,
                    )
                    # The prebuilt sign-in pages are restyled to match the
                    # home page as soon as it lands, in the background
                    # (auth_restyle_service).
                    queue_auth_restyle(project_id, user_id)

        missed_pages = [p for p in plan if p is not home and not applied.get(p.slug)]
        if missed_pages and not fixed:
            initial_page_plan.settle_unbuilt_pages(
                project.project_path,
                [p for p in plan if p is home or applied.get(p.slug)],
                missed_pages,
            )
        _resync_project_files(project_id)
        if backend_task is not None:
            queue_page_wiring(
                project_id, user_id, backend_task, [p for p in plan if applied.get(p.slug)],
            )

        landed = [slug for slug, ok in applied.items() if ok]
        missed = [slug for slug, ok in applied.items() if not ok]

        if landed:
            Project.objects.filter(pk=project_id).update(
                generation_status='completed',
                last_generated_at=timezone.now(),
            )
            logger.info(
                "Initial AI build completed for project %s: applied %s%s",
                project_id,
                ', '.join(landed),
                f"; {', '.join(missed)} kept their scaffold" if missed else '',
            )
        else:
            # The project still holds its complete, working scaffold — the
            # unmerged builds sit in the workspace for the user to look at.
            Project.objects.filter(pk=project_id).update(generation_status='failed')
            logger.error(
                "No page of the initial AI build for project %s was applied; "
                "project kept its scaffold",
                project_id,
            )
    except Exception:
        logger.exception("Initial AI build crashed for project %s", project_id)
        try:
            Project.objects.filter(pk=project_id).update(generation_status='failed')
        except Exception:
            pass
    finally:
        close_old_connections()


def _log_home_timing(project_id, queued_s, thread_started, home_submitted, task,
                     ready_at=None):
    """Log where the wait for the home page went, as one imagi.timing line.

    Times are seconds from the project's creation: when the build thread
    started, when the home page's run was handed to its worker, then per run
    (a repair is a second run) its set-up, each model turn with its tokens in
    and out, and the merge and checks after it, and finally the moment the
    project opened. Never raises.
    """
    try:
        now = ready_at or time.monotonic()
        at = lambda t: queued_s + (t - thread_started)  # noqa: E731
        runs = []
        for timing in getattr(task, 'run_timings', []):
            early = timing.get('head_start')
            if early is not None:
                runs.append(
                    f'[sent early at {at(early.sent_at):.1f}, answered at '
                    f'{at(early.answered_at) if early.answered_at else float("nan"):.1f}]'
                )
            started = timing.get('started')
            prepared = timing.get('prepared', started)
            ran = timing.get('ran', prepared)
            turns = ' '.join(
                f'{s:.1f}s/{tokens_in}in/{tokens_out}out'
                for s, tokens_in, tokens_out in timing.get('turns') or []
            )
            runs.append(
                f'[start {at(started):.1f} setup {prepared - started:.2f}s '
                f'turns {turns or "-"} merge {timing.get("finished", ran) - ran:.2f}s]'
            )
        timing_logger.info(
            "first build project=%s home ready %.1fs after create%s: thread %.1f, "
            "home queued %.1f, runs %s",
            project_id, at(now), ' (landed at its write)' if ready_at else '',
            queued_s, at(home_submitted), ' '.join(runs) or '-',
        )
    except Exception:  # pragma: no cover - logging must never break the build
        logger.debug("Could not log first-build timing", exc_info=True)


def _land_page_early(project_id, project_path, context, path) -> bool:
    """Put the home page into the project as soon as it is written.

    The run still commits and merges it afterwards, the same as always, but
    the founder doesn't wait on that: the page is copied into the project the
    preview serves, and the project opens. Only when it passes the same
    checks the merge makes (its imports resolve, which the run has just
    checked, it compiles, the app routers still export their routes, and the
    page still links to the auth pages). Returns whether it landed.
    """
    from apps.Imagi.Build.services.app_pictures import app_changed
    from apps.Imagi.Build.services.frontend_integrity import (
        find_auth_link_problems,
        find_router_contract_problems,
        find_sfc_problems,
    )
    from apps.Imagi.Build.services.version_control_service import canonical_repo_lock
    from ..models import Project

    worktree = getattr(context, 'effective_project_path', None)
    if not worktree or not project_path or not path:
        return False
    if find_router_contract_problems(worktree) or find_auth_link_problems(worktree):
        return False
    if find_sfc_problems(worktree, [path], fallback_roots=[project_path]):
        return False
    source = os.path.join(worktree, path)
    target = os.path.join(project_path, path)
    with open(source, 'rb') as f:
        content = f.read()
    with canonical_repo_lock(project_path):
        tmp = f'{target}.imagi-early'
        with open(tmp, 'wb') as f:
            f.write(content)
        os.replace(tmp, target)
    Project.objects.filter(pk=project_id).update(
        generation_status='completed', last_generated_at=timezone.now(),
    )
    app_changed(project_id)
    logger.info("Initial AI build of project %s: home page landed at its write", project_id)
    return True


def _read_view(project_path, view_path) -> str:
    """A page's view file as it is on disk, or '' when it can't be read."""
    try:
        with open(os.path.join(project_path or '', view_path), encoding='utf-8') as f:
            return f.read()
    except OSError:
        return ''


def _pages_to_build(builder):
    """The pages this build covers, narrowed by settings if configured.

    IMAGI_BUILDER['INITIAL_BUILD_PAGES'] takes a list of slugs; an unset or
    empty value builds all of them. Unknown slugs are ignored rather than
    failing the build, and an empty result falls back to the home page — the
    first build should never end up dispatching nothing.
    """
    wanted = builder.get('INITIAL_BUILD_PAGES')
    if not wanted:
        return list(PAGE_BRIEFS)
    by_slug = {p.slug: p for p in PAGE_BRIEFS}
    unknown = [slug for slug in wanted if slug not in by_slug]
    if unknown:
        logger.warning(
            "Ignoring unknown INITIAL_BUILD_PAGES entries: %s", ', '.join(unknown)
        )
    pages = [by_slug[slug] for slug in wanted if slug in by_slug]
    return pages or [PAGE_BRIEFS[0]]


def _resync_project_files(project_id: int) -> None:
    """Settle the database mirror once every page has merged.

    Each merge re-syncs the mirror itself, but those syncs run concurrently
    here: a sync that walked disk before a sibling's merge landed can prune the
    rows that sibling just wrote. Disk is the source of truth and is correct
    either way, so rather than serialize the merges, the mirror is simply
    rebuilt once at the end, when nothing else is writing. Best-effort — a
    stale mirror is a debugging inconvenience, not a broken project.
    """
    from ..models import Project

    try:
        from apps.Imagi.Build.services.project_files_service import (
            import_project_from_disk,
        )

        project = Project.objects.get(pk=project_id)
        if project.project_path:
            import_project_from_disk(project)
    except Exception as e:
        logger.warning(
            "Could not re-sync the file mirror for project %s after the initial "
            "build: %s",
            project_id,
            e,
        )


def _apply_despite_lost_auth_links(service, task, user, project_id, auth_problems) -> bool:
    """Merge a build whose only remaining defect is a lost link to auth.

    The auth-link gate blocks the automatic merge for one reason: to buy a
    repair run while the worktree still exists. It is not a verdict on the
    build. Once the repairs are spent, a home page tailored to the founder's
    business but missing its 'Sign in' link is plainly worth more to them than
    the untouched scaffold, and getting the link back is one sentence to their
    main thread. The blocking checks have already passed by the time this
    runs, so what merges here is a page that loads.

    Returns whether the merge landed; a refusal leaves the project on its
    scaffold exactly as before.
    """
    from apps.Imagi.Build.api.views import (
        _apply_task_worktree,
        _conversation_project,
    )

    # The merge rewrites the canonical tree, so it must not race a chat or lead
    # run editing it — the same guard the automatic path applies.
    if service._project_has_live_canonical_run(user, project_id):
        logger.warning(
            "Not applying the initial build for project %s: another run holds "
            "the canonical tree",
            project_id,
        )
        return False

    project = _conversation_project(task)
    if project is None:
        return False

    outcome = _apply_task_worktree(task, project)
    if not outcome.get('ok'):
        logger.error(
            "Could not apply the initial build for project %s: %s",
            project_id,
            outcome.get('detail') or outcome.get('error'),
        )
        return False

    logger.warning(
        "Applied the initial build for project %s even though its home page no "
        "longer links to %s — a tailored page beats the scaffold, and the links "
        "are one request away",
        project_id,
        " or ".join(p['path'] for p in auth_problems),
    )
    return True


def _build_and_apply(service, task, user, project_id, prompt, builder, deadline_at=None,
                     fallback=None):
    """Run one page's build, repairing what stands between it and the project.

    Each run ends in the usual task finalization, which merges the worktree
    only when its frontend actually resolves, its app routers still export
    their routes, and its home page still reaches the prebuilt auth pages. So
    "was it applied?" is read back off the conversation, and anything left
    unmerged gets a targeted repair run. Returns whether the work landed in
    the project.

    The three defects are not weighted the same when the repairs run out. A
    dangling import or a broken router means a page that does not load, so
    that page is abandoned and keeps its scaffold. A missing auth link only
    means a page that loads and is harder to sign into, so that one ships
    anyway.

    The founder's wait is the binding constraint, so every run here shares ONE
    deadline rather than getting a fresh budget — and when the pages are built
    in parallel that deadline is shared across all of them too, passed in by
    the caller so the clock starts once for the whole build rather than per
    page. A build plus its repairs is held to INITIAL_BUILD_TIME_BUDGET_S in
    total. When too little time is left for a repair to plausibly finish, it is
    skipped — starting one that gets killed mid-edit tends to leave more
    dangling references than it fixes.

    ``fallback`` makes the service for another model: a run that fails
    outright (the provider refused it) is retried once on it.
    """
    from apps.Imagi.Build.services.frontend_integrity import (
        find_auth_link_problems,
        find_router_contract_problems,
        find_sfc_problems,
        find_unresolved_imports,
    )
    from apps.Imagi.Build.services.version_control_service import VersionControlService

    attempts = builder.get('INITIAL_BUILD_REPAIR_ATTEMPTS', 2)
    min_repair_seconds = builder.get('INITIAL_BUILD_MIN_REPAIR_SECONDS', 12)
    if deadline_at is None:
        time_budget = builder.get(
            'INITIAL_BUILD_PAGE_TIME_BUDGET_S',
            builder.get('INITIAL_BUILD_TIME_BUDGET_S', 60),
        )
        deadline_at = time.monotonic() + time_budget if time_budget else None

    user_input = prompt
    max_turns = builder.get('INITIAL_BUILD_MAX_TURNS')
    cost_budget = builder.get('INITIAL_BUILD_COST_BUDGET_USD')

    for attempt in range(attempts + 1):
        result = service.process(
            user_input=user_input,
            user=user,
            project_id=project_id,
            conversation_id=task.id,
            max_turns=max_turns,
            cost_budget_usd=cost_budget,
            deadline_at=deadline_at,
        )
        run_timing = getattr(service, 'last_run_timing', None)
        if run_timing:
            run_timing['finished'] = time.monotonic()
            task.run_timings = getattr(task, 'run_timings', []) + [run_timing]
        if not result.get('success') and fallback is not None:
            failed_model = getattr(service, 'model', None)
            service, fallback = fallback(), None
            logger.warning(
                "Initial AI build run on %s failed for project %s (%s); trying %s",
                failed_model, project_id, result.get('error'), getattr(service, 'model', None),
            )
            result = service.process(
                user_input=user_input,
                user=user,
                project_id=project_id,
                conversation_id=task.id,
                max_turns=max_turns,
                cost_budget_usd=cost_budget,
                deadline_at=deadline_at,
            )
        if not result.get('success'):
            logger.error(
                "Initial AI build run failed for project %s: %s",
                project_id,
                result.get('error'),
            )
            return False

        task.refresh_from_db()
        if task.review_status == 'accepted':
            return True

        # Not applied. A dangling reference, a broken app-router contract, or a
        # home page that lost its way into the auth pages are the causes worth
        # another run; anything else (a merge conflict, a git failure) needs
        # the user.
        problems = find_unresolved_imports(task.worktree_path)
        router_problems = find_router_contract_problems(task.worktree_path)
        auth_problems = find_auth_link_problems(task.worktree_path)
        sfc_problems = find_sfc_problems(
            task.worktree_path,
            VersionControlService().task_changed_files(task.worktree_path, task.id),
        )
        found = len(problems) + len(router_problems) + len(auth_problems) + len(sfc_problems)
        if not found:
            logger.error(
                "Initial AI build for project %s finished but could not be applied "
                "(review status %r)",
                project_id,
                task.review_status,
            )
            return False

        remaining = deadline_at - time.monotonic() if deadline_at else None
        out_of_attempts = attempt >= attempts
        out_of_time = remaining is not None and remaining < min_repair_seconds
        if out_of_attempts or out_of_time:
            # Only the blocking defects are worth losing the build over.
            if auth_problems and not problems and not router_problems and not sfc_problems:
                return _apply_despite_lost_auth_links(
                    service, task, user, project_id, auth_problems
                )
            if out_of_attempts:
                logger.error(
                    "Initial AI build for project %s still has %d unresolved "
                    "import(s), %d router problem(s) and %d compile error(s) "
                    "after %d repair attempt(s)",
                    project_id,
                    len(problems),
                    len(router_problems),
                    len(sfc_problems),
                    attempts,
                )
            else:
                logger.warning(
                    "Initial AI build for project %s left %d problem(s) with only "
                    "%.1fs of its time budget left; skipping repair so the project "
                    "keeps its working scaffold",
                    project_id,
                    found,
                    remaining,
                )
            return False

        logger.warning(
            "Initial AI build for project %s left %d unresolved import(s), %d "
            "router problem(s) and %d lost auth link(s); starting repair run "
            "%d/%d with %s of time budget left",
            project_id,
            len(problems),
            len(router_problems),
            len(auth_problems),
            attempt + 1,
            attempts,
            f"{remaining:.1f}s" if remaining is not None else "no limit",
        )
        user_input = build_repair_prompt(problems, router_problems, auth_problems, sfc_problems)
        max_turns = builder.get('INITIAL_BUILD_REPAIR_MAX_TURNS')
        cost_budget = builder.get('INITIAL_BUILD_REPAIR_COST_BUDGET_USD')

    return False
