"""
Cost-based usage metering and rolling-window plan allowances.

Records one UsageEvent per agent run whose usage was captured, and computes the
weekly rolling window against the user's plan allowance. The Build app enforces
the allowance at its run entrypoints and records usage after each run; this
module owns the arithmetic.

Everything here is denominated in US dollars of metered model spend. Tokens are
still stored per event for reporting, but they are never what a window is
measured against — a run's *cost* is, so choosing a pricier model or a heavier
reasoning effort draws the allowance down faster.
"""

import logging
from datetime import timedelta
from decimal import Decimal

from django.db.models import Min, Sum
from django.utils import timezone

from ..models import UsageEvent
from apps.Imagi.Build.services.models_service import (
    MODELS,
    get_model_by_id,
    split_pricing_id,
)

from .plans import get_plan_for_user

logger = logging.getLogger(__name__)

WEEKLY_WINDOW = timedelta(days=7)

# Per-million-token prices used only when a run's cost could not be computed
# (an unpriced or unknown model). Read off the priciest model in Build's
# registry, so an unpriced model meters conservatively instead of metering as
# free — unknown must never be the cheap path — and the fallback can't fall
# behind when a pricier model joins the lineup (it once sat at $6/$30 after
# Astra arrived at $10/$50).
FALLBACK_INPUT_PRICE_PER_M = Decimal(str(max(
    model['input_price_per_m_tokens'] for model in MODELS.values()
)))
FALLBACK_OUTPUT_PRICE_PER_M = Decimal(str(max(
    model['output_price_per_m_tokens'] for model in MODELS.values()
)))


def _fallback_cost(input_tokens, output_tokens):
    """Conservative cost for a run whose model pricing was unavailable."""
    return (
        Decimal(input_tokens) * FALLBACK_INPUT_PRICE_PER_M
        + Decimal(output_tokens) * FALLBACK_OUTPUT_PRICE_PER_M
    ) / Decimal('1000000')


def record_usage(
    user,
    model_name,
    input_tokens,
    output_tokens,
    cost_usd=None,
    conversation_id=None,
):
    """Record one run's usage as an append-only UsageEvent.

    Skips silently when both token counts are falsy: absent usage means the
    run's tokens were never captured (unknown), and recording a zero-token
    event would misreport it as free.

    cost_usd is the caller's computed cost for the run. When it is absent (the
    model had no pricing), the cost is estimated at the fallback rate rather
    than stored as zero — a run we couldn't price still consumed allowance.
    """
    if not input_tokens and not output_tokens:
        return None
    input_tokens = int(input_tokens or 0)
    output_tokens = int(output_tokens or 0)
    if cost_usd is None:
        cost = _fallback_cost(input_tokens, output_tokens)
    else:
        cost = Decimal(str(cost_usd))
    return UsageEvent.objects.create(
        user=user,
        model_name=model_name,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=input_tokens + output_tokens,
        cost_usd=cost,
        conversation_id=conversation_id,
    )


def _window_status(user, window, limit_usd, now):
    """Usage within a rolling window: {'used_usd', 'limit_usd', 'resets_at'}.

    resets_at is when the oldest counted event ages out of the window — the
    earliest moment 'used_usd' can decrease — and None while nothing is
    counted. The keys are explicitly dollar-suffixed so a client written
    against the old token-denominated payload reads them as absent (unknown)
    rather than silently rendering dollars as tokens.
    """
    aggregate = UsageEvent.objects.filter(
        user=user, created_at__gte=now - window
    ).aggregate(used=Sum('cost_usd'), oldest=Min('created_at'))
    used = float(aggregate['used'] or 0)
    # Anchor the reset on the oldest event only when something is counted; a
    # window summing to exactly $0.00 of priced usage still has events in it.
    resets_at = aggregate['oldest'] + window if aggregate['oldest'] else None
    return {
        'used_usd': round(used, 4),
        'limit_usd': limit_usd,
        'resets_at': resets_at.isoformat() if resets_at else None,
    }


# The AI account each model provider's models are used through, as people
# know them: someone connects "ChatGPT", not "OpenAI". In menu order.
AI_ACCOUNTS = {
    'openai': ('chatgpt', 'ChatGPT'),
    'anthropic': ('claude', 'Claude'),
    'google': ('gemini', 'Gemini'),
}


# Short enough to show what a sitting has used: the five hours ChatGPT's own
# plans count by, though Imagi can only count its own replies, not the plan's.
SESSION_WINDOW = timedelta(hours=5)

# The connection (AIAccount.provider) a person makes for each AI account.
# Claude has none: Anthropic doesn't let other apps use a person's plan.
ACCOUNT_CONNECTIONS = {
    'chatgpt': 'openai',
    'gemini': 'gemini',
}


def _subscription_usage(user, now):
    """How each of the person's AI subscriptions is tracking in Imagi.

    Neither ChatGPT nor Gemini tells an app how much of a plan is used or when
    it frees up, so each row counts Imagi's own replies on the account (in the
    last five hours and in the last week) and says whether the plan last
    refused a reply for being at its limit. One row per connected account,
    plus any account with replies this week, in menu order:
    {'account', 'name', 'connected', 'replies_5h', 'replies_week',
     'limit_reached_at'}. Runs on models the registry no longer knows are left
    out (they still count against the allowance above).
    """
    from apps.Connections.models import AIAccount

    connections = {
        a.provider: a for a in AIAccount.objects.filter(user=user)
    }
    rows = (
        UsageEvent.objects.filter(user=user, created_at__gte=now - WEEKLY_WINDOW)
        .values('model_name', 'created_at')
    )
    counts = {}
    for row in rows:
        model_id, _tier = split_pricing_id(row['model_name'])
        model = get_model_by_id(model_id)
        account = AI_ACCOUNTS.get(model.get('provider')) if model else None
        if not account:
            continue
        entry = counts.setdefault(account[0], {'week': 0, 'session': 0, 'last': None})
        entry['week'] += 1
        if row['created_at'] >= now - SESSION_WINDOW:
            entry['session'] += 1
        if entry['last'] is None or row['created_at'] > entry['last']:
            entry['last'] = row['created_at']

    subscriptions = []
    for account_id, name in AI_ACCOUNTS.values():
        connection = connections.get(ACCOUNT_CONNECTIONS.get(account_id))
        entry = counts.get(account_id)
        if connection is None and entry is None:
            continue
        reached = connection.plan_limit_reached_at if connection else None
        # A refusal stands until a later reply on the account goes through,
        # and no longer than a week (every plan window has turned by then).
        if reached and (
            reached < now - WEEKLY_WINDOW
            or (entry and entry['last'] and entry['last'] > reached)
        ):
            reached = None
        subscriptions.append({
            'account': account_id,
            'name': name,
            'connected': connection is not None,
            'replies_5h': entry['session'] if entry else 0,
            'replies_week': entry['week'] if entry else 0,
            'limit_reached_at': reached.isoformat() if reached else None,
        })
    return subscriptions


def get_usage_status(user):
    """The user's plan and its rolling weekly usage window, for display.

    'windows' stays a mapping even though it holds a single entry: the key is
    what names the window in the payload, and keeping the envelope means the
    weekly figures live at the same path they always have.
    """
    plan = get_plan_for_user(user)
    now = timezone.now()
    return {
        'plan': {
            'id': plan['id'],
            'name': plan['name'],
            # What the plan includes beyond its allowance, so the frontend can
            # say so before a request is refused.
            'max_active_projects': plan.get('max_active_projects'),
            'early_access': bool(plan.get('early_access')),
        },
        'windows': {
            'weekly': _window_status(
                user, WEEKLY_WINDOW, plan['weekly_usd'], now
            ),
        },
        # How each AI subscription (ChatGPT, Gemini, ...) is tracking in
        # Imagi, for the workspace's usage pop-up.
        'subscriptions': _subscription_usage(user, now),
    }


def check_usage_allowed(user):
    """Whether the user may start an agent run: (allowed, payload).

    When allowed, the payload is the full usage status. When refused, the
    payload identifies the exhausted window and is shaped for a pre-stream
    429 response body: {'error', 'detail', 'window', 'resets_at'}. 'window' is
    always 'week' now that the weekly allowance is the only one enforced; it is
    kept in the payload so clients keep a stable shape to branch on.
    """
    status = get_usage_status(user)
    plan_name = status['plan']['name']
    window = status['windows']['weekly']
    # A None limit would be an unlimited allowance; no plan has one today.
    if window['limit_usd'] is not None and window['used_usd'] >= window['limit_usd']:
        return False, {
            'error': 'usage_limit_exceeded',
            'detail': (
                f"You've used the weekly usage allowance of the {plan_name} "
                "plan. Allowance frees up as older activity ages out of the "
                "window — or upgrade your plan for more. Choosing a lighter "
                "model or lower reasoning effort also makes your allowance go "
                "further."
            ),
            'window': 'week',
            'resets_at': window['resets_at'],
        }
    return True, status


def remaining_allowance_usd(user):
    """Dollars left in the user's weekly allowance, or None if it is unlimited.

    Build caps each run's spend at this, so a run started just under the
    allowance stops when the allowance runs out instead of overshooting it by
    up to a whole run's cost ceiling.
    """
    window = get_usage_status(user)['windows']['weekly']
    if window['limit_usd'] is None:
        return None
    return max(window['limit_usd'] - window['used_usd'], 0.0)
