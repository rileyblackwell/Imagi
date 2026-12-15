"""When a connected AI plan says it has hit its usage limit.

Neither ChatGPT nor Gemini tells an app how much of a person's plan is used
or when a limit frees up. All an app learns is a refusal: OpenAI answers a
reply that would go past the plan's limit with HTTP 429 and the error code
``subscription_sharing_usage_limit_exceeded`` (sometimes mid-stream, as a
failed response), and asks apps not to guess a reset time from it.
https://developers.openai.com/siwc/token-sharing-open-source/errors-and-recovery

So Imagi keeps only the moment of the refusal, on the person's AIAccount, and
the usage pop-up shows "limit reached" until a later reply goes through.
"""

import logging

from django.utils import timezone

logger = logging.getLogger(__name__)

PLAN_LIMIT_CODES = ('subscription_sharing_usage_limit_exceeded',)

# The connection (AIAccount.provider) whose plan serves each model provider.
CONNECTION_FOR_MODEL_PROVIDER = {
    'openai': 'openai',
    'google': 'gemini',
}


def is_plan_limit_error(exc):
    """Whether this error (or one it was raised from) is a plan's usage limit.

    Walks the exception chain, since the Agents SDK can re-raise a model error
    from inside its own, and reads the error code wherever the SDK put it.
    """
    seen = set()
    current = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        body = getattr(current, 'body', None)
        error = body.get('error') if isinstance(body, dict) else None
        fields = [getattr(current, 'code', None)]
        if isinstance(body, dict):
            fields.append(body.get('code'))
        if isinstance(error, dict):
            fields.append(error.get('code'))
        if any(f in PLAN_LIMIT_CODES for f in fields if isinstance(f, str)):
            return True
        message = str(current)
        if any(code in message for code in PLAN_LIMIT_CODES):
            return True
        current = current.__cause__ or current.__context__
    return False


def mark_plan_limit_reached(user, model_provider):
    """Note that the person's plan for this model provider hit its limit.

    Does nothing when the person has no such connection. Never raises: a
    failure here must not turn a clear "limit reached" into a crash.
    """
    from .models import AIAccount

    connection = CONNECTION_FOR_MODEL_PROVIDER.get(model_provider)
    if not connection or user is None:
        return
    try:
        AIAccount.objects.filter(user=user, provider=connection).update(
            plan_limit_reached_at=timezone.now()
        )
    except Exception:  # pragma: no cover - logging only
        logger.exception('Could not record a plan limit for user %s', getattr(user, 'id', None))
