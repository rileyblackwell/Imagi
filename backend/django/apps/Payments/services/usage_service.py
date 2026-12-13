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

from django.db.models import Count, Min, Sum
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


def _account_breakdown(user, window, now):
    """The window's usage split by AI account, for showing as you go.

    One row per account used in the window, busiest first:
    {'account', 'name', 'replies', 'share_percent'}. 'replies' counts the
    runs that answered (one usage event each); 'share_percent' is the
    account's part of the window's metered usage, so the rows add up to
    about 100. Runs on a model the registry no longer knows are left out of
    the rows (they still count against the allowance above).
    """
    rows = (
        UsageEvent.objects.filter(user=user, created_at__gte=now - window)
        .values('model_name')
        .annotate(cost=Sum('cost_usd'), runs=Count('id'))
    )
    totals = {}
    for row in rows:
        model_id, _tier = split_pricing_id(row['model_name'])
        model = get_model_by_id(model_id)
        account = AI_ACCOUNTS.get(model.get('provider')) if model else None
        if not account:
            continue
        entry = totals.setdefault(account, {'cost': Decimal('0'), 'runs': 0})
        entry['cost'] += row['cost'] or Decimal('0')
        entry['runs'] += row['runs']
    grand = sum((e['cost'] for e in totals.values()), Decimal('0'))
    breakdown = [
        {
            'account': account_id,
            'name': name,
            'replies': entry['runs'],
            'share_percent': (
                round(float(entry['cost'] / grand * 100)) if grand > 0 else None
            ),
        }
        for (account_id, name), entry in totals.items()
    ]
    breakdown.sort(key=lambda r: (-(r['share_percent'] or 0), -r['replies']))
    return breakdown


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
        # This week's usage by AI account (ChatGPT, Claude, ...), so the
        # workspace can show where it went.
        'by_account': _account_breakdown(user, WEEKLY_WINDOW, now),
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
