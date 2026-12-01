"""CSRF protection for the sign-in and register endpoints, cross-origin aware.

When the Vue SPA and this API are served from different sites (as Imagi's
own production is: the SPA on Amplify, the API on its own host), the SPA can
never read the API's ``csrftoken`` cookie, and a SameSite=Lax
cookie isn't sent on its cross-site requests either: the double-submit check
``csrf_protect`` does would reject every sign-in.

What CSRF protection needs is proof the request came from a page Imagi trusts,
and a browser supplies that itself: every cross-origin POST carries an
``Origin`` header that page script cannot set or forge. So a request whose
Origin is exactly one of ``CSRF_TRUSTED_ORIGINS`` passes on that alone (the
same rule as Go's ``http.CrossOriginProtection``). Anything else, same-origin
local development included, still gets the full ``csrf_protect`` token check.
"""

from functools import wraps

from django.conf import settings
from django.views.decorators.csrf import csrf_protect


def _trusted_cross_origin(request) -> bool:
    origin = request.headers.get('Origin', '')
    if not origin or origin == 'null':
        return False
    trusted = {o.strip().rstrip('/') for o in getattr(settings, 'CSRF_TRUSTED_ORIGINS', []) if o.strip()}
    if origin.rstrip('/') not in trusted:
        return False
    # Same-origin requests keep the token check: there the cookie works.
    own = f"{'https' if request.is_secure() else 'http'}://{request.get_host()}"
    return origin.rstrip('/') != own


def trusted_origin_or_csrf_protect(view):
    """``csrf_protect``, except for a request from a trusted cross-site origin."""
    protected = csrf_protect(view)

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if _trusted_cross_origin(request):
            return view(request, *args, **kwargs)
        return protected(request, *args, **kwargs)

    return wrapper
