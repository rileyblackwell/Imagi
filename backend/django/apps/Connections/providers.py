"""The AI accounts a person can connect to Imagi, and why others are missing.

Imagi builds with the person's own AI plan instead of billing them for model
usage. Only providers that let another app use a person's plan are listed:

- ChatGPT (OpenAI): "Sign in with ChatGPT" lets apps use a Plus or Pro plan.
  Open-source tools may use it; commercial apps apply through OpenAI's
  interest form. https://help.openai.com/en/articles/20001542
- Gemini (Google): a pilot, through January 9, 2027, for Google AI Ultra plans
  in apps Google approves (interest form).
  https://aistudio.google.com/docs/google-ai-ultra-coding-app-interest
- Claude (Anthropic) is left out: Anthropic does not let other apps offer
  Claude sign-in or use Free, Pro, Max or Ultra plans for their users.
  https://code.claude.com/docs/en/legal-and-compliance

ChatGPT is wired (see chatgpt.py) and becomes available once OpenAI has
issued Imagi a client (OPENAI_CLIENT_ID) and CHATGPT_CONNECT_ENABLED is set.
Gemini comes next and isn't listed until its flow exists.
"""

from django.conf import settings

PROVIDERS = {
    'openai': {
        'name': 'ChatGPT',
        'note': 'Uses your ChatGPT Plus or Pro plan.',
        'setting': 'CHATGPT_CONNECT_ENABLED',
        'requires': ('OPENAI_CLIENT_ID',),
        'listed': True,
    },
    'gemini': {
        'name': 'Gemini',
        'note': 'Uses your Google AI Ultra plan.',
        'setting': 'GEMINI_CONNECT_ENABLED',
        'requires': (),
        # Not shown until its sign-in flow is built (ChatGPT first).
        'listed': False,
    },
}


def listed_providers():
    """The providers people see, in order."""
    return [key for key, info in PROVIDERS.items() if info.get('listed', True)]


def provider_available(provider):
    """True when connecting this provider is switched on and configured."""
    info = PROVIDERS.get(provider)
    if not info or not info.get('listed', True):
        return False
    if not getattr(settings, info['setting'], False):
        return False
    return all(getattr(settings, name, '') for name in info.get('requires', ()))


def not_set_up_message(provider):
    return f"Connecting {PROVIDERS[provider]['name']} isn't set up yet."
