"""The models a person's new coordinators and threads start on.

Set once for the account in Settings and saved with "Set new default". Read
when a coordinator is created and when a thread is dispatched, so a change
only reaches what starts afterwards; nothing running is switched.

Each side (coordinator, thread) is a model, an effort on that model's ladder,
and a speed: '' (Standard) or a faster tier the model offers, such as Fast on
the OpenAI models.
"""

from typing import Optional

from .models_service import (
    DEFAULT_REASONING_EFFORT,
    _cap_effort,
    canonical_model_id,
    canonical_reasoning_effort,
    get_model_by_id,
    supports_service_tier,
)

ROLES = ('coordinator', 'thread')


def _default_model() -> str:
    from .base_agent import DEFAULT_MODEL
    return DEFAULT_MODEL


def _model_or_none(model_id: Optional[str]) -> Optional[str]:
    """A model id the lineup offers (a retired one re-seated), else None."""
    if not model_id or not isinstance(model_id, str) or not get_model_by_id(model_id):
        return None
    return canonical_model_id(model_id)


def _effort_for(model_id: str, effort: Optional[str]) -> str:
    """An effort on the ladder, capped at the model's top rung."""
    return _cap_effort(model_id, canonical_reasoning_effort(effort) or DEFAULT_REASONING_EFFORT)


def _tier_for(model_id: str, tier: Optional[str]) -> str:
    """The speed a model can run at: the asked-for tier when it offers it."""
    return tier if supports_service_tier(model_id, tier) else ''


def platform_thread_side() -> dict:
    """What new threads start on before the person sets their own: GPT 6
    Luna on Fast at Extra High by default (settings' DEFAULT_THREAD_*), else the coordinator's model."""
    from .base_agent import _BUILDER_SETTINGS
    model = _model_or_none(_BUILDER_SETTINGS.get('DEFAULT_THREAD_MODEL', 'gpt-6-luna')) or _default_model()
    tier = _BUILDER_SETTINGS.get('DEFAULT_THREAD_SERVICE_TIER', 'fast')
    effort = _BUILDER_SETTINGS.get('DEFAULT_THREAD_REASONING_EFFORT', 'xhigh')
    from .api_keys import read_api_key
    from .models_service import get_model_provider
    if get_model_provider(model) == 'openai' and not read_api_key('OPENAI_KEY'):
        # Without an OpenAI key a GPT thread can't run, so threads start on
        # the coordinator's model, as the first build does.
        model, effort, tier = _default_model(), None, ''
    return {'model': model, 'effort': _effort_for(model, effort), 'service_tier': _tier_for(model, tier)}


def platform_defaults() -> dict:
    """What a person who never saved defaults gets: the coordinator on the
    default model (Opus 5.5, Medium), threads on Luna, Extra High, with Fast mode on."""
    model = _default_model()
    return {
        'coordinator': {'model': model, 'effort': _effort_for(model, None), 'service_tier': ''},
        'thread': platform_thread_side(),
    }


def _row(user):
    from ..models import ModelDefaults
    if user is None:
        return None
    user_id = getattr(user, 'id', user)
    return ModelDefaults.objects.filter(user_id=user_id).first()


def has_saved_defaults(user) -> bool:
    return _row(user) is not None


def defaults_for(user) -> dict:
    """The person's defaults, or the platform's where they saved none. A
    stored value the lineup no longer offers falls back safely."""
    result = platform_defaults()
    row = _row(user)
    if row is None:
        return result
    for role in ROLES:
        model = _model_or_none(getattr(row, f'{role}_model_name')) or result[role]['model']
        result[role] = {
            'model': model,
            'effort': _effort_for(model, getattr(row, f'{role}_reasoning_effort')),
            'service_tier': _tier_for(model, getattr(row, f'{role}_service_tier')),
        }
    return result


class InvalidDefaults(ValueError):
    pass


def save_defaults(user, payload: dict) -> dict:
    """Validate and save both sides at once. Raises InvalidDefaults on a model
    the lineup doesn't offer or an effort off the ladder; a speed the model
    doesn't offer is saved as Standard."""
    from ..models import ModelDefaults

    if not isinstance(payload, dict):
        raise InvalidDefaults('Expected an object with coordinator and thread')
    current = defaults_for(user)
    fields = {}
    for role in ROLES:
        side = payload.get(role)
        if side is None:
            side = current[role]
        if not isinstance(side, dict):
            raise InvalidDefaults(f'Invalid {role}')
        model = _model_or_none(side.get('model'))
        if model is None:
            raise InvalidDefaults(f'Invalid {role} model')
        raw_effort = side.get('effort')
        if raw_effort and not canonical_reasoning_effort(raw_effort):
            raise InvalidDefaults(f'Invalid {role} effort')
        fields[f'{role}_model_name'] = model
        fields[f'{role}_reasoning_effort'] = _effort_for(model, raw_effort)
        fields[f'{role}_service_tier'] = _tier_for(model, side.get('service_tier') or '')
    user_id = getattr(user, 'id', user)
    ModelDefaults.objects.update_or_create(user_id=user_id, defaults=fields)
    return defaults_for(user)
