"""
Which frontend a generated project is built on.

New projects are React + Django apps: a React (TypeScript, Vite) frontend in
``frontend/react`` and a Django REST API in ``backend/django``. Projects made
before the switch keep their Vue frontend in ``frontend/vuejs`` and keep
working exactly as they did, so every place that needs the frontend's
location, or writes framework-specific code, asks this module rather than
assuming one or the other.

A project's stack is read off the disk (which frontend directory it has), so
nothing about it is stored and an old project can never be mistaken for a new
one. A project with neither directory yet is about to be created, and gets
the default.
"""
from __future__ import annotations

import os

REACT = 'react'
VUE = 'vuejs'

# What new projects are created with.
DEFAULT_STACK = REACT

STACKS = (REACT, VUE)

# Plain names for prompts and copy.
LABELS = {
    REACT: 'React',
    VUE: 'Vue',
}

# The file extension a page (a view component) is written in.
VIEW_EXTENSIONS = {
    REACT: '.tsx',
    VUE: '.vue',
}

# The file an app's routes live in, relative to the app's directory.
ROUTER_FILES = {
    REACT: 'router/index.tsx',
    VUE: 'router/index.ts',
}


def frontend_rel(stack: str) -> str:
    """'frontend/react' or 'frontend/vuejs' (posix, project-relative)."""
    return f'frontend/{stack}'


def stack_of(project_path: str | None) -> str:
    """The stack of the project at ``project_path``.

    A project with a Vue frontend and no React one is a Vue project; anything
    else (a React project, or one not written yet) is React.
    """
    root = project_path or ''
    has_vue = os.path.isdir(os.path.join(root, 'frontend', VUE))
    has_react = os.path.isdir(os.path.join(root, 'frontend', REACT))
    if has_vue and not has_react:
        return VUE
    return REACT


def stack_for(project) -> str:
    """``stack_of`` for a Project (or anything with a ``project_path``)."""
    return stack_of(getattr(project, 'project_path', None))


def is_vue(project_path: str | None) -> bool:
    return stack_of(project_path) == VUE


def frontend_dir(project_path: str | None) -> str:
    """Project-relative frontend directory of this project (posix)."""
    return frontend_rel(stack_of(project_path))


def frontend_path(project_path: str | None) -> str:
    """Absolute frontend directory of this project."""
    return os.path.join(project_path or '', 'frontend', stack_of(project_path))


def src_rel(project_path: str | None) -> str:
    """'frontend/<stack>/src' for this project."""
    return f'{frontend_dir(project_path)}/src'


def apps_rel(project_path: str | None) -> str:
    """'frontend/<stack>/src/apps' for this project."""
    return f'{src_rel(project_path)}/apps'


def view_extension(project_path: str | None) -> str:
    return VIEW_EXTENSIONS[stack_of(project_path)]


def router_file(project_path: str | None) -> str:
    return ROUTER_FILES[stack_of(project_path)]


def all_frontend_dirs():
    """Every frontend directory any project may have, newest stack first."""
    return tuple(frontend_rel(s) for s in STACKS)
