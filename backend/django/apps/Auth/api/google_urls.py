"""Google sign-in routes, served under /api/v1/auth/ next to urls.py.

Separate from urls.py, which generated apps copy file for file.
"""
from django.urls import path

from .google_views import google_sign_in_view, sign_in_options_view

app_name = 'google_sign_in_api'

urlpatterns = [
    path('sign-in-options/', sign_in_options_view, name='options'),
    path('google/', google_sign_in_view, name='start'),
]
