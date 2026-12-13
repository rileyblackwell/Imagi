"""
Prebuilt app templates for Imagi Builder.
Generates both frontend (React, or Vue for projects made before the switch to
React) and backend (Django) files for default apps: home, auth.

The public pages — home, about and contact — all belong to the 'home' app and
are scaffolded with it (see home.py). They used to be one app each, which read
oddly in the workspace's page menu ('about' folder, one page in it) for no
gain: they share a header, a footer and the navigation between them.

All file paths returned are relative to the project's root, so they can be written
with FileService.create_file as-is.
"""
from __future__ import annotations

from typing import Dict, List

from .home import home_app_files
from .auth import auth_app_files


PREBUILT_MAP = {
    'home': home_app_files,
    'auth': auth_app_files,
}


def generate_prebuilt_app_files(
    app_name: str,
    app_description: str | None = None,
    project_name: str | None = None,
    stack: str = 'react',
) -> List[Dict[str, str]]:
    key = (app_name or '').lower()
    func = PREBUILT_MAP.get(key)
    if not func:
        return []
    if key == 'auth':
        # The auth pages carry the business's name in their header.
        return func(project_name, stack)
    return func(stack)


__all__ = [
    'home_app_files',
    'auth_app_files',
    'PREBUILT_MAP',
    'generate_prebuilt_app_files',
]
