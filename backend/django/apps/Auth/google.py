"""Google sign-in: configuration and account linking rules.

What exists today is the switch and the rules; the redirect and callback
(exchanging Google's code for a verified identity) are not built yet. When they
are, the callback should:

1. Find a ``SocialIdentity(provider='google', subject=<sub>)``. If one exists,
   sign in its user.
2. Otherwise, if Google says the email is verified and exactly one account has
   that email (case-insensitive), link a new identity to that account and sign
   it in. This is how a username-and-password account becomes reachable with
   Google too: one account, two ways in.
3. Otherwise create a new account (username derived from the email, unusable
   password) with the identity attached.

Never link on an unverified email.
"""

from django.conf import settings

NOT_SET_UP_MESSAGE = "Google sign-in isn't set up yet."
NOT_FINISHED_MESSAGE = "Google sign-in isn't finished yet."


def google_sign_in_configured():
    return bool(
        settings.GOOGLE_SIGNIN_ENABLED
        and settings.GOOGLE_OAUTH_CLIENT_ID
        and settings.GOOGLE_OAUTH_CLIENT_SECRET
    )
