"""Account settings routes, served under /api/v1/auth/ next to urls.py.

Separate from urls.py, which generated apps copy file for file.
"""
from django.urls import path

from .account_views import change_password_view

app_name = 'account_api'

urlpatterns = [
    path('password/', change_password_view, name='change-password'),
]
