from django.urls import path

from .views import (
    ai_accounts_view,
    chatgpt_callback_view,
    connect_ai_account_view,
    connector_detail_view,
    connectors_view,
    disconnect_ai_account_view,
)

app_name = 'connections_api'

# Mounted under /api/v1/auth/ alongside the Auth routes: these are part of the
# person's account.
urlpatterns = [
    path('ai-accounts/', ai_accounts_view, name='ai-accounts'),
    # Must come before the <provider> route. Registered with OpenAI as the
    # redirect URI (see chatgpt.redirect_uri).
    path('ai-accounts/openai/callback/', chatgpt_callback_view, name='chatgpt-callback'),
    path('ai-accounts/<str:provider>/connect/', connect_ai_account_view, name='ai-account-connect'),
    path('ai-accounts/<str:provider>/', disconnect_ai_account_view, name='ai-account-disconnect'),
    path('connectors/', connectors_view, name='connectors'),
    path('connectors/<int:connector_id>/', connector_detail_view, name='connector-detail'),
]
