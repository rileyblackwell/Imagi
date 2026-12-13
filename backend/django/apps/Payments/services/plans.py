"""
Subscription plan definitions for usage metering.

The single registry of plans and their rolling-window usage allowances. Plans
are code-defined (like Build's models_service.MODELS) so allowances ship with
the code; the database only stores which plan a user is on (models.Subscription).

Allowances are denominated in **US dollars of metered model spend**, not in
tokens. A run consumes its computed cost (see Build's models_service.
compute_cost_usd), so a pricier model or a heavier reasoning effort — which
produces more billed reasoning tokens — draws down the allowance faster. That
is the whole point of metering by cost: one allowance covers every model
instead of each needing its own token budget.

The allowance is *metered* spend, not a wallet: nothing is charged per run and
the numbers are approximate by design.

A plan is defined by a single **weekly** allowance, and that one rolling window
is all that is tracked, enforced, or shown. The paid plans' monthly price and
monthly compute are carried for display and for the deploy metering still to
come; neither is a usage window, and what a plan costs is set by its Stripe
price.

There was previously a second, 5-hour burst window layered on top of the weekly
one. It was removed: two windows meant two numbers a user had to hold in their
head to predict whether a run would be refused, and the weekly allowance alone
is what actually bounds spend.

Every account has a plan, and every plan has a weekly allowance: there is no
unlimited plan. A user with no Subscription row is on Free. (Free used to be
unlimited during testing behind a FREE_TIER_UNLIMITED setting; that switch is
gone, so no environment variable can lift the allowance.)
"""

DEFAULT_PLAN_ID = 'free'


def _windows(weekly_usd):
    """The rolling-window allowance for a plan. Weekly is the only window."""
    return {'weekly_usd': round(weekly_usd, 2)}


# How many active projects a plan may hold at once; None means no limit.
# Enforced when a project is created (ProjectCreateView). Deleting a project
# frees its slot. A subscriber who drops back to Free keeps the projects they
# already have, but cannot create another until they're under the limit.
UNLIMITED_PROJECTS = None

# Early access: new features ship to Max first. A feature in early access
# gates on has_early_access(user) and opens to everyone else when it
# graduates. Free, Hobby and Pro don't get it.


# Names mirror the tiers on the pricing page (PricingView.vue): Free, Hobby,
# Pro and Max. The ids are stored on every Subscription row and mapped from a
# Stripe price lookup_key, so renaming one needs a data migration for the
# stored rows and an entry in LEGACY_PLAN_IDS: otherwise existing subscribers
# go through get_plan()'s unknown-id fallback and silently drop to Free.
#
# The paid plans are deploy plans. Each costs a monthly price and includes the
# same amount back as monthly compute for the apps it deploys, and they step up
# in how many apps they may deploy (3, 10, unlimited). Deploying and compute
# metering aren't built yet, so those figures are carried here for the pricing
# page and the coming enforcement, not checked anywhere today. The AI usage
# allowance is the same on every plan for now: paying adds deploying, it does
# not shrink or grow building.
#
# Usage is metered at the providers' list prices with no markup, so an
# allowance is real API spend: a user who uses all of it every week costs
# about 4.3x the weekly figure a month.
UNLIMITED_APPS = None

PLANS = {
    # Free builds and doesn't deploy. Its weekly allowance is its only limit.
    'free': {
        'id': 'free',
        'name': 'Free',
        **_windows(20),
        'max_active_projects': UNLIMITED_PROJECTS,
        'monthly_price_usd': 0,
        'monthly_compute_usd': 0,
        'max_deployed_apps': 0,
        'early_access': False,
    },
    'hobby': {
        'id': 'hobby',
        'name': 'Hobby',
        **_windows(20),
        'max_active_projects': UNLIMITED_PROJECTS,
        'monthly_price_usd': 10,
        'monthly_compute_usd': 10,
        'max_deployed_apps': 3,
        'early_access': False,
    },
    'pro': {
        'id': 'pro',
        'name': 'Pro',
        **_windows(20),
        'max_active_projects': UNLIMITED_PROJECTS,
        'monthly_price_usd': 25,
        'monthly_compute_usd': 25,
        'max_deployed_apps': 10,
        'early_access': False,
    },
    'max': {
        'id': 'max',
        'name': 'Max',
        **_windows(20),
        'max_active_projects': UNLIMITED_PROJECTS,
        'monthly_price_usd': 100,
        'monthly_compute_usd': 100,
        'max_deployed_apps': UNLIMITED_APPS,
        'early_access': True,
    },
}

# Stripe price lookup_key -> registry plan id. The pricing page checks out by
# these lookup_keys, and the subscription webhook resolves them back to a plan
# through this map. Only these three are sold.
LOOKUP_KEY_TO_PLAN = {
    'hobby_monthly': 'hobby',
    'pro_monthly': 'pro',
    'max_monthly': 'max',
}

# Retired plan id -> the id that replaced it. Empty on purpose: migration 0006
# moved every stored row to free, and the old Pro/Max ids must not resolve to a
# paid plan someone isn't paying for. Unknown ids fall back to Free.
LEGACY_PLAN_IDS = {}


def plan_id_for_lookup_key(lookup_key):
    """Resolve a Stripe price lookup_key to a registry plan id, or None.

    Prefers the explicit lookup_key map; falls back to treating a lookup_key
    that is itself a plan id as that plan (so a price configured directly with
    a plan-id lookup_key still resolves).
    """
    if lookup_key in LOOKUP_KEY_TO_PLAN:
        return LOOKUP_KEY_TO_PLAN[lookup_key]
    if lookup_key in PLANS:
        return lookup_key
    return None


def get_plan(plan_id):
    """Return the plan definition for an id, falling back to the default plan.

    Unknown ids resolve to 'free' so a stale/renamed plan value in the
    database can never disable metering.
    """
    plan = PLANS.get(LEGACY_PLAN_IDS.get(plan_id, plan_id))
    return plan if plan else PLANS[DEFAULT_PLAN_ID]


def get_plan_for_user(user):
    """Return the plan definition for a user (no Subscription row -> free)."""
    from ..models import Subscription

    subscription = Subscription.objects.filter(user=user).first()
    return get_plan(subscription.plan if subscription else DEFAULT_PLAN_ID)


def check_project_limit(user):
    """Whether the user's plan lets them create another project.

    Returns (allowed, payload): payload is None when allowed, and otherwise
    the error body the create endpoint returns, naming the plan and its limit
    so the message can say what to do about it.
    """
    from apps.Imagi.ProjectManager.models import Project

    plan = get_plan_for_user(user)
    limit = plan.get('max_active_projects')
    if limit is None:
        return True, None
    active = Project.objects.filter(user=user, is_active=True).count()
    if active < limit:
        return True, None
    included = 'one project' if limit == 1 else f'{limit} projects'
    return False, {
        'error': (
            f"The {plan['name']} plan includes {included}. Delete a project "
            "to make room for a new one."
        ),
        'code': 'project_limit',
        'plan': {'id': plan['id'], 'name': plan['name']},
        'max_active_projects': limit,
        'active_projects': active,
    }


def has_early_access(user):
    """Whether the user's plan gets features that are still in early access."""
    return bool(get_plan_for_user(user).get('early_access'))


def list_plans():
    """All plans (id, name, allowances) for the frontend's plan picker."""
    return list(PLANS.values())
