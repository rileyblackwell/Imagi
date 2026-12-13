from django.urls import include, path

urlpatterns = [
    path('home/', include('apps.Home.api.urls')),
    # Diagnostic routes; two of these are nginx-routed to different tiers so
    # you can compare deployed commits across the split deployment.
    path('ops/', include('apps.Home.api.ops_urls')),
    path('auth/', include('apps.Auth.api.urls')),
    path('auth/', include('apps.Auth.api.google_urls')),
    path('auth/', include('apps.Auth.api.account_urls')),
    path('auth/', include('apps.Connections.api.urls')),
    path('payments/', include('apps.Payments.api.urls')),
    path('project-manager/', include('apps.Imagi.ProjectManager.api.urls')),
    # Build mounts both its public prefixes: builder/ and agents/
    path('', include('apps.Imagi.Build.api.urls')),
]
