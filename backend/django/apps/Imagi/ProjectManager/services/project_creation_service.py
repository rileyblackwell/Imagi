import os
import shutil
import subprocess
import re
import logging
import threading
import sys
from datetime import datetime
from django.conf import settings
from rest_framework.exceptions import ValidationError
from ..models import Project
from django.utils import timezone
from .codegen import react_templates
from .codegen import templates as tpl
from apps.Imagi.Build.services import frontend_stack
from apps.Imagi.Build.services.create_app_service import CreateAppService

logger = logging.getLogger(__name__)

class ProjectCreationService:
    def __init__(self, user):
        self.user = user
        self.base_directory = os.path.join(settings.PROJECTS_ROOT, str(user.id))
        os.makedirs(self.base_directory, exist_ok=True)

    def create_project(self, name_or_project, on_files_ready=None):
        """
        Create a new project.
        Can accept either a project name (string) or a Project instance.

        ``on_files_ready(project)`` is called once the scaffold is on disk,
        before it is put under git and mirrored to the database, so the
        preview can start booting alongside that bookkeeping.
        """
        try:
            # Handle both string name and Project instance
            if isinstance(name_or_project, str):
                # Create a project object
                project = Project.objects.create(
                    user=self.user,
                    name=name_or_project
                )
            else:
                project = name_or_project
                
            # Generate project files
            project_path = self._create_project_files(project)
            
            # Update project with path
            project.project_path = project_path
            project.save()
            
            logger.info(f"Project successfully created at: {project_path}")
            
            # Ensure default apps (home, auth) are created
            # Disk only: the mirror is filled in one bulk pass at the end
            # (import_project_from_disk), not a database write per file.
            project._suppress_db_mirror = True
            try:
                create_app_service = CreateAppService(user=self.user, project=project)
                default_result = create_app_service.ensure_default_apps(project_id=str(project.id))
                logger.info(f"Default apps ensure result: {default_result}")
            except Exception as app_err:
                logger.warning(f"Failed to ensure default apps: {app_err}")
            finally:
                project._suppress_db_mirror = False

            if on_files_ready is not None:
                try:
                    on_files_ready(project)
                except Exception as ready_err:
                    logger.warning(f"Files-ready hook failed: {ready_err}")

            # Put the finished scaffold under git before anything else touches
            # it. The repo is created lazily otherwise, on whichever agent run
            # first needs a worktree — which the initial build now reaches from
            # several page subagents at once, all racing to 'git init' the same
            # directory. Creating it here means they each find a repo that is
            # already there, with the clean scaffold as its first commit.
            try:
                from apps.Imagi.Build.services.version_control_service import (
                    VersionControlService,
                )
                if not VersionControlService().initialize_repo(project_path):
                    logger.warning(
                        f"Could not initialize a git repository at {project_path}; "
                        "the first agent run will retry"
                    )
            except Exception as git_err:
                logger.warning(f"Failed to initialize the project repository: {git_err}")

            # Store the database copy of every scaffolded file, so the
            # project can be served (and rebuilt on disk) from the database.
            try:
                from apps.Imagi.Build.services.project_files_service import import_project_from_disk
                import_project_from_disk(project)
            except Exception as sync_err:
                logger.warning(f"Failed to sync new project files to database: {sync_err}")

            return project
        except Exception as e:
            logger.error(f"Error creating project: {str(e)}")
            if isinstance(name_or_project, Project):
                name_or_project.delete(hard_delete=True)
            raise ValidationError(f"Failed to generate project files: {str(e)}")

    def _sanitize_project_name(self, name):
        """Convert project name to a valid Python identifier"""
        sanitized = ''.join(c if c.isalnum() else '_' for c in name)
        if not sanitized[0].isalpha():
            sanitized = 'project_' + sanitized
        return sanitized

    def _create_project_files(self, project):
        """Create a new full-stack project: a React frontend and a Django backend."""
        # First, deactivate any existing active projects with the same name
        existing_projects = Project.objects.filter(
            user=self.user,
            name=project.name,
            is_active=True
        )
        if existing_projects.exists():
            existing_projects.update(is_active=False)

        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        sanitized_name = self._sanitize_project_name(project.name)
        unique_name = f"{sanitized_name}_{timestamp}"
        project_path = os.path.join(self.base_directory, unique_name)
        
        try:
            logger.info(f"Creating full-stack project at: {project_path}")
            
            # Create the main project directory
            os.makedirs(project_path, exist_ok=True)
            
            # Create frontend and backend directories
            # New projects are always React + Django apps.
            frontend_path = os.path.join(project_path, frontend_stack.frontend_rel(frontend_stack.REACT))
            backend_path = os.path.join(project_path, 'backend', 'django')
            os.makedirs(frontend_path, exist_ok=True)
            os.makedirs(backend_path, exist_ok=True)
            
            # Create apps directory inside backend/django
            # Frontend apps directory will be created under src/ by the templates scaffolder
            os.makedirs(os.path.join(backend_path, 'apps'), exist_ok=True)
            
            # Create the React frontend
            self._create_react_frontend(frontend_path, project.name, project.description)
            
            # Create Django backend
            self._create_django_backend(backend_path, unique_name, project.name, project.description)
            
            # Clean up immediately after Django backend creation
            self._cleanup_root_django_dirs(project_path)
            
            # Create root project files
            self._create_root_project_files(project_path, project.name, project.description)
            
            # Final cleanup - remove any Django directories that may have been created in root
            self._cleanup_root_django_dirs(project_path)
                
            return project_path
        except Exception as e:
            logger.error(f"Error creating project: {str(e)}")
            # Clean up failed project directory
            if os.path.exists(project_path):
                shutil.rmtree(project_path, ignore_errors=True)
            raise

    # Legacy methods removed - now using _create_django_backend for proper dual-stack structure

    def ensure_scaffold(self, project):
        """Recreate missing scaffold files for an existing dual-stack project.

        Generated projects are not tracked by Imagi's own git repository, so a
        project directory can lose its runnable skeleton (package.json, vite
        config, manage.py, settings, ...) while the database record and the
        per-app files survive. This repairs the skeleton in place without
        touching app code under src/apps or backend/django/apps.

        Returns a list of the parts that were repaired (empty if nothing was
        missing).
        """
        project_path = project.project_path
        if not project_path or not os.path.exists(project_path):
            raise ValueError(f"Project path does not exist: {project_path}")

        # Projects made before the switch to React keep their Vue frontend.
        stack = frontend_stack.stack_of(project_path)
        frontend_path = os.path.join(project_path, frontend_stack.frontend_rel(stack))
        backend_path = os.path.join(project_path, 'backend', 'django')
        repaired = []

        # Frontend: package.json is the marker for the whole Vite scaffold.
        if not os.path.exists(os.path.join(frontend_path, 'package.json')):
            logger.info(f"Repairing missing frontend scaffold at: {frontend_path}")
            os.makedirs(frontend_path, exist_ok=True)
            if stack == frontend_stack.VUE:
                tpl.create_vuejs_frontend_files(frontend_path, project.name, project.description)
            else:
                react_templates.create_react_frontend_files(frontend_path, project.name, project.description)
            repaired.append('frontend scaffold')

        # Backend: manage.py is the marker for the Django scaffold.
        if not os.path.exists(os.path.join(backend_path, 'manage.py')):
            logger.info(f"Repairing missing backend scaffold at: {backend_path}")
            os.makedirs(os.path.join(backend_path, 'apps'), exist_ok=True)
            unique_name = self._sanitize_project_name(
                os.path.basename(os.path.normpath(project_path))
            )
            self._create_django_backend(backend_path, unique_name, project.name, project.description)
            self._cleanup_root_django_dirs(project_path)
            self._register_existing_backend_apps(project)
            repaired.append('backend scaffold')

        if repaired and not os.path.exists(os.path.join(project_path, 'README.md')):
            self._create_root_project_files(project_path, project.name, project.description)

        return repaired

    def _register_existing_backend_apps(self, project):
        """Re-register surviving backend apps in a freshly recreated settings.py."""
        apps_dir = os.path.join(project.project_path, 'backend', 'django', 'apps')
        if not os.path.isdir(apps_dir):
            return

        app_service = CreateAppService(user=self.user, project=project)
        for entry in sorted(os.listdir(apps_dir)):
            if entry.startswith(('.', '__')) or not os.path.isdir(os.path.join(apps_dir, entry)):
                continue
            app_service._register_backend_app(project.project_path, entry)

    def _create_react_frontend(self, frontend_path, project_name, project_description):
        """Create the React frontend from the templates module and install deps."""
        logger.info(f"Creating React frontend at: {frontend_path}")
        react_templates.create_react_frontend_files(frontend_path, project_name, project_description)
        # Install npm dependencies in background
        self._install_frontend_dependencies(frontend_path)
    
    
    
    def _install_frontend_dependencies(self, frontend_path):
        """Provision npm dependencies for a generated frontend in background.

        Prefers linking the frontend's ``node_modules`` at the shared,
        content-addressed dependency store (instant once warm, no duplication,
        survives production rebuilds when the store is baked into the image).
        Falls back to a per-project ``npm install`` only when the store cannot
        be built (npm missing, install failure).
        """
        # Start dependency provisioning in a background thread so it does not
        # block project creation.
        def install_dependencies_background():
            try:
                # Fast path: link to the shared dependency store.
                from apps.Imagi.Build.services.frontend_dependencies import link_frontend_dependencies
                if link_frontend_dependencies(frontend_path):
                    logger.info(f"Background: linked shared frontend dependencies for {frontend_path}")
                    return

                logger.info(f"Background: shared store unavailable, installing npm dependencies in: {frontend_path}")

                # Serialize with any preview start that also finds
                # node_modules missing — concurrent npm installs corrupt
                # each other's node_modules.
                from apps.Imagi.Build.services.preview_service import npm_install_lock
                with npm_install_lock(frontend_path):
                    result = subprocess.run([
                        'npm', 'install'
                    ], cwd=frontend_path, check=True, capture_output=True, text=True)

                logger.info(f"Background: npm install completed successfully in {frontend_path}")
                logger.debug(f"Background: npm install output: {result.stdout}")

            except subprocess.CalledProcessError as e:
                logger.error(f"Background: Failed to install npm dependencies in {frontend_path}")
                logger.error(f"Background: Error output: {e.stderr}")
            except FileNotFoundError:
                logger.warning(f"Background: npm command not found - dependencies not installed")
                logger.warning(f"Background: Please run 'npm install' manually in {frontend_path}")
            except Exception as e:
                logger.error(f"Background: Unexpected error during npm install: {str(e)}")
        
        # Start background thread for dependency installation
        logger.info(f"Starting background npm install for: {frontend_path}")
        install_thread = threading.Thread(
            target=install_dependencies_background,
            name=f"npm-install-{os.path.basename(frontend_path)}",
            daemon=True  # Thread will not prevent program exit
        )
        install_thread.start()
        logger.info(f"npm install started in background - project creation can continue")
        
        # Optional: Store thread reference for status checking (not currently used)
        # You could potentially use this to check if dependencies are still installing
        return install_thread

    def _create_django_backend(self, backend_path, unique_name, project_name, project_description):
        """Create Django backend with DRF"""
        logger.info(f"Creating Django backend at: {backend_path}")

        # Scaffold the Django project in-process. Django is already imported in
        # this worker, so calling startproject via call_command skips the cold
        # start of a second Python interpreter (importing Django from scratch)
        # that `python -m django startproject` would pay on every create — the
        # single biggest chunk of project-creation latency. Fall back to the
        # subprocess form only if the in-process call fails for some reason.
        try:
            from django.core.management import call_command
            call_command('startproject', unique_name, backend_path)
        except Exception as e:
            logger.warning(
                "In-process startproject failed (%s); falling back to subprocess",
                e,
            )
            subprocess.run([
                sys.executable, '-m', 'django', 'startproject',
                unique_name,  # Project name
                backend_path  # Destination directory - Django project files will be created here
            ], check=True)
        
        # The backend is API-only: no Django templates/ or static/ scaffolding —
        # all UI lives in the frontend. Keep media/ for file uploads.
        media_dir = os.path.join(backend_path, 'media')
        os.makedirs(media_dir, exist_ok=True)
        with open(os.path.join(media_dir, '.gitkeep'), 'w') as f:
            f.write('')
        
        # Create views.py in the project directory alongside settings.py
        project_dir = os.path.join(backend_path, unique_name)
        views_path = os.path.join(project_dir, 'views.py')
        with open(views_path, 'w') as f:
            f.write(tpl.django_project_views())
        
        # Create API app directory
        api_app_path = os.path.join(backend_path, 'api')
        os.makedirs(api_app_path, exist_ok=True)
        
        # Create API app files
        self._create_django_api_app(api_app_path)
        
        # Ensure apps directory exists for backend Django apps
        apps_dir = os.path.join(backend_path, 'apps')
        os.makedirs(apps_dir, exist_ok=True)
        # A regular package, so `manage.py test` discovers each app's tests
        # (the prebuilt auth ships a full suite); unittest discovery skips
        # namespace packages.
        open(os.path.join(apps_dir, '__init__.py'), 'a').close()
        
        # Create Pipfile for Django dependencies
        with open(os.path.join(backend_path, 'Pipfile'), 'w') as f:
            f.write(tpl.django_pipfile())
        
        # Update Django settings.py
        self._update_django_settings(backend_path, unique_name)
        
        # Update Django urls.py
        self._update_django_urls(backend_path, unique_name)
    
    def _create_django_api_app(self, api_app_path):
        """Create minimal Django API routing structure.

        Only create:
        - backend/django/api/urls.py
        - backend/django/api/v1/url.py
        """
        # Ensure api directory exists
        os.makedirs(api_app_path, exist_ok=True)

        # Ensure v1 subdirectory exists
        v1_path = os.path.join(api_app_path, 'v1')
        os.makedirs(v1_path, exist_ok=True)

        # Make both api/ and api/v1/ Python packages
        with open(os.path.join(api_app_path, '__init__.py'), 'w') as f:
            f.write('')
        with open(os.path.join(v1_path, '__init__.py'), 'w') as f:
            f.write('')

        # Create api root urls.py
        with open(os.path.join(api_app_path, 'urls.py'), 'w') as f:
            f.write(tpl.api_urls_py())

        # Create api/v1/url.py
        with open(os.path.join(v1_path, 'url.py'), 'w') as f:
            f.write(tpl.api_v1_url_py())
    
    def _create_root_project_files(self, project_path, project_name, project_description):
        """Create root-level project files"""
        # Create .gitignore
        with open(os.path.join(project_path, '.gitignore'), 'w') as f:
            f.write(tpl.fullstack_gitignore())
        
        # Create README.md
        with open(os.path.join(project_path, 'README.md'), 'w') as f:
            f.write(tpl.fullstack_readme(
                project_name, project_description, frontend_stack.stack_of(project_path)
            ))
        
        # Create development scripts
        self._create_development_scripts(project_path)
    
    def _cleanup_root_django_dirs(self, project_path):
        """Remove any Django directories that may have been accidentally created in the root"""
        directories_to_remove = ['static', 'templates', 'media', 'staticfiles']
        
        for dir_name in directories_to_remove:
            root_dir_path = os.path.join(project_path, dir_name)
            if os.path.exists(root_dir_path):
                try:
                    # Ensure we're not removing directories from backend
                    backend_path = os.path.join(project_path, 'backend', 'django', dir_name)
                    if root_dir_path != backend_path:
                        shutil.rmtree(root_dir_path)
                        logger.info(f"Cleaned up accidentally created directory: {root_dir_path}")
                    else:
                        logger.info(f"Skipping removal of backend directory: {root_dir_path}")
                except Exception as e:
                    logger.warning(f"Failed to remove directory {root_dir_path}: {e}")
        
        # Also clean up any files that might have been created in root
        files_to_remove = ['db.sqlite3', 'manage.py']
        for file_name in files_to_remove:
            root_file_path = os.path.join(project_path, file_name)
            if os.path.exists(root_file_path):
                try:
                    # Make sure it's not in the backend directory
                    backend_file_path = os.path.join(project_path, 'backend', 'django', file_name)
                    if root_file_path != backend_file_path:
                        os.remove(root_file_path)
                        logger.info(f"Cleaned up accidentally created file: {root_file_path}")
                except Exception as e:
                    logger.warning(f"Failed to remove file {root_file_path}: {e}")

    def _create_development_scripts(self, project_path):
        """Create development helper scripts"""
        # Create simple shell scripts for development (no package.json at root)
        
        # Create start-dev.sh script for Unix-like systems
        with open(os.path.join(project_path, 'start-dev.sh'), 'w') as f:
            f.write(tpl.start_dev_sh(frontend_stack.stack_of(project_path)))
        
        # Make script executable
        try:
            import stat
            os.chmod(os.path.join(project_path, 'start-dev.sh'), stat.S_IRWXU | stat.S_IRGRP | stat.S_IROTH)
        except:
            pass


    

    def _update_django_settings(self, backend_path, project_name):
        """Update Django settings.py for API and CORS"""
        settings_path = os.path.join(backend_path, project_name, 'settings.py')
        
        with open(settings_path, 'r') as f:
            settings_content = f.read()
        
        # Add DRF and CORS to INSTALLED_APPS
        installed_apps_pattern = r"INSTALLED_APPS = \[\n(.*?)\]"
        installed_apps_match = re.search(installed_apps_pattern, settings_content, re.DOTALL)
        if installed_apps_match:
            current_apps = installed_apps_match.group(1)
            updated_apps = current_apps + "    'rest_framework',\n    'rest_framework.authtoken',\n    'corsheaders',\n"
            settings_content = settings_content.replace(current_apps, updated_apps)
        
        # Add CORS middleware
        middleware_pattern = r"MIDDLEWARE = \[\n(.*?)\]"
        middleware_match = re.search(middleware_pattern, settings_content, re.DOTALL)
        if middleware_match:
            current_middleware = middleware_match.group(1)
            updated_middleware = current_middleware.replace(
                "    'django.middleware.common.CommonMiddleware',", 
                "    'corsheaders.middleware.CorsMiddleware',\n    'django.middleware.common.CommonMiddleware',"
            )
            settings_content = settings_content.replace(current_middleware, updated_middleware)
        
        # No TEMPLATES DIRS or STATICFILES_DIRS overrides: the backend serves
        # JSON only (all UI is the frontend), so Django's defaults —
        # which cover the admin — are enough.

        # Add CORS and REST Framework settings. Django's default settings.py
        # layout changes between versions (the anchor comment below is gone in
        # Django 6), so fall back to appending at the end of the file.
        if 'CORS_ALLOW' not in settings_content:
            additional_settings = tpl.django_additional_settings()
            if "# Default primary key field type" in settings_content:
                settings_content = settings_content.replace(
                    "# Default primary key field type",
                    additional_settings + "\n# Default primary key field type"
                )
            else:
                settings_content = settings_content.rstrip() + "\n" + additional_settings
        
        with open(settings_path, 'w') as f:
            f.write(settings_content)

    def _update_django_urls(self, backend_path, project_name):
        """Update Django urls.py to include API endpoints and home page"""
        urls_path = os.path.join(backend_path, project_name, 'urls.py')
        
        with open(urls_path, 'r') as f:
            urls_content = f.read()
        
        # Extend the django.urls import line. Check the import statement
        # itself, not the whole file: the default docstring already mentions
        # include(), which used to defeat a whole-file check and leave the
        # generated urls.py crashing with NameError on boot.
        def _extend_urls_import(match):
            imported = match.group(1)
            if 'include' in [name.strip() for name in imported.split(',')]:
                return match.group(0)
            return f"from django.urls import {imported}, include"

        urls_content = re.sub(
            r"^from django\.urls import (.+)$",
            _extend_urls_import,
            urls_content,
            count=1,
            flags=re.MULTILINE,
        )

        # Root URL returns JSON from the sibling views.py (API-only backend;
        # the UI is the frontend served by Vite).
        if 'from . import views' not in urls_content:
            urls_content = urls_content.replace(
                'from django.contrib import admin',
                'from django.contrib import admin\nfrom . import views'
            )

        # Add JSON root and API URLs
        if "path('api/'" not in urls_content:
            urls_content = urls_content.replace(
                'urlpatterns = [',
                'urlpatterns = [\n    path(\'\', views.home, name=\'home\'),\n    path(\'api/\', include(\'api.urls\')),'
            )
        
        with open(urls_path, 'w') as f:
            f.write(urls_content)

    

    def initialize_project(self, project):
        """
        Initialize a project after it has been created.
        This method sets up additional project structure and marks it as initialized.
        """
        try:
            if not project.project_path:
                logger.error("Project path is not set")
                raise ValueError("Project path is not set")
                
            # Ensure the parent directory exists
            parent_dir = os.path.dirname(project.project_path)
            if not os.path.exists(parent_dir):
                try:
                    os.makedirs(parent_dir, exist_ok=True)
                    logger.info(f"Created parent directory for project: {parent_dir}")
                except Exception as dir_err:
                    logger.error(f"Failed to create parent directory: {str(dir_err)}")
                    raise ValueError(f"Failed to create parent directory: {str(dir_err)}")
                
            # Now check/create the project directory
            if not os.path.exists(project.project_path):
                logger.error(f"Project directory does not exist: {project.project_path}")
                # Try to create it if it doesn't exist
                try:
                    os.makedirs(project.project_path, exist_ok=True)
                    logger.info(f"Created missing project directory: {project.project_path}")
                except Exception as dir_err:
                    logger.error(f"Failed to create project directory: {str(dir_err)}")
                    raise ValueError(f"Failed to create project directory: {str(dir_err)}")
            
            project_path = project.project_path
            project_name = os.path.basename(project_path)
            
            logger.info(f"Initializing project '{project.name}' (ID: {project.id}) at path: {project_path}")
            
            # First ensure the basic project structure exists
            if not self._ensure_project_structure(project_path, project_name):
                logger.error(f"Failed to ensure basic project structure for {project_name}")
                raise ValueError(f"Failed to create basic project structure for {project_name}")
            
            # Now try to find the manage.py to determine the correct inner project directory
            inner_project_dir = project_path
            manage_py_found = False
            
            # Look for manage.py in the project directory
            for root, dirs, files in os.walk(project_path):
                if 'manage.py' in files:
                    inner_project_dir = root
                    manage_py_found = True
                    logger.info(f"Found manage.py in {inner_project_dir}")
                    break
            
            if not manage_py_found:
                logger.warning(f"manage.py not found in project structure, using project root: {inner_project_dir}")
            
            # Mark the project as initialized. The generation_status field is
            # owned by the initial AI build once one has started ('generating'
            # -> 'completed'/'failed'), so only claim it when still pending.
            project.is_initialized = True
            project.updated_at = timezone.now()
            if project.generation_status == 'pending':
                project.generation_status = 'completed'
            project.save()
            
            logger.info(f"Project {project.name} (ID: {project.id}) successfully initialized")
            
            # Return either the project object or a dictionary with appropriate status
            return {
                'success': True,
                'message': 'Project initialized successfully',
                'is_initialized': True,
                'project_id': project.id,
                'name': project.name
            }
        
        except Exception as e:
            logger.error(f"Error initializing project: {str(e)}")
            # Add stack trace for better debugging
            import traceback
            logger.error(f"Stack trace: {traceback.format_exc()}")
            
            # Try to update the project status if possible
            try:
                if project and hasattr(project, 'id'):
                    project.generation_status = 'failed'
                    project.save()
            except:
                pass  # Silently ignore errors in the error handler
                
            raise ValueError(f"Failed to initialize project: {str(e)}")
    
    def _ensure_project_structure(self, project_path, project_name):
        """
        Ensure the basic dual-stack project structure exists
        For the new dual-stack architecture, we only verify structure, not create legacy Django dirs
        """
        try:
            logger.info(f"Ensuring dual-stack project structure for {project_name} at {project_path}")
            
            # Make sure the project path exists
            if not os.path.exists(project_path):
                logger.warning(f"Creating project directory: {project_path}")
                os.makedirs(project_path, exist_ok=True)
            
            # Check for dual-stack structure (frontend/react or, for older
            # projects, frontend/vuejs, plus backend/django)
            backend_django_path = os.path.join(project_path, 'backend', 'django')
            has_frontend = any(
                os.path.exists(os.path.join(project_path, rel))
                for rel in frontend_stack.all_frontend_dirs()
            )

            # Check if this is a dual-stack project
            is_dual_stack = has_frontend and os.path.exists(backend_django_path)
            
            if is_dual_stack:
                logger.info(f"Dual-stack project structure detected for {project_name}")
                
                # For dual-stack projects, only verify that Django backend has proper structure
                django_project_dir = None
                for item in os.listdir(backend_django_path):
                    item_path = os.path.join(backend_django_path, item)
                    if os.path.isdir(item_path) and not item.startswith('.') and item != '__pycache__':
                        # Check if this looks like a Django project directory (has settings.py)
                        settings_path = os.path.join(item_path, 'settings.py')
                        if os.path.exists(settings_path):
                            django_project_dir = item_path
                            logger.info(f"Found Django project directory: {django_project_dir}")
                            break
                
                if not django_project_dir:
                    logger.warning(f"No Django project directory found in backend structure")
                    return False
                
                # API-only backend: no templates/ or static/ directories are
                # required — all UI lives in the frontend.

                # Clean up any Django directories that may exist in root
                self._cleanup_root_django_dirs(project_path)
                
            else:
                # Legacy single Django project - this is for backward compatibility only
                logger.info(f"Legacy Django project structure detected for {project_name}")
                
                # Only create minimal structure for legacy projects as fallback
                project_package_dir = os.path.join(project_path, project_name)
                if not os.path.exists(project_package_dir):
                    logger.info(f"Creating legacy project package directory: {project_package_dir}")
                    os.makedirs(project_package_dir, exist_ok=True)
                
                # Create __init__.py if it doesn't exist
                init_path = os.path.join(project_package_dir, '__init__.py')
                if not os.path.exists(init_path):
                    with open(init_path, 'w') as f:
                        f.write("# Generated by Imagi\n")
                    logger.info(f"Created __init__.py at {init_path}")
                
                # Create minimal Django files only if they don't exist
                manage_path = os.path.join(project_path, 'manage.py')
                if not os.path.exists(manage_path):
                    logger.warning(f"Creating minimal manage.py for legacy project: {manage_path}")
                    with open(manage_path, 'w') as f:
                        f.write(tpl.basic_manage_py(project_name))
                    try:
                        os.chmod(manage_path, 0o755)
                    except:
                        pass
                
                # For legacy projects, create basic Django structure if missing
                settings_path = os.path.join(project_package_dir, 'settings.py')
                if not os.path.exists(settings_path):
                    with open(settings_path, 'w') as f:
                        f.write(tpl.basic_settings_py(project_name))
                    logger.info(f"Created settings.py at {settings_path}")
                
                urls_path = os.path.join(project_package_dir, 'urls.py')
                if not os.path.exists(urls_path):
                    with open(urls_path, 'w') as f:
                        f.write(tpl.basic_project_urls_py())
                    logger.info(f"Created urls.py at {urls_path}")
                
                views_path = os.path.join(project_package_dir, 'views.py')
                if not os.path.exists(views_path):
                    with open(views_path, 'w') as f:
                        f.write(tpl.basic_project_views_py())
                    logger.info(f"Created views.py at {views_path}")
            
            logger.info(f"Project structure verification completed for {project_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error ensuring project structure: {str(e)}")
            import traceback
            logger.error(f"Stack trace: {traceback.format_exc()}")
            # Don't raise the exception, just return False
            return False 