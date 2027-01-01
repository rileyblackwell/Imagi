import logging

from rest_framework import generics, permissions, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.exceptions import NotFound, APIException
from rest_framework.views import APIView
from django.contrib.auth import get_user_model
from django.db import transaction
from django.http import HttpResponse

from apps.Payments.services.plans import check_project_limit
from apps.Payments.services.usage_service import check_usage_allowed
from apps.Imagi.Build.services.browser_preview_service import start_preview_warmup
from apps.Imagi.Build.services import app_pictures
from ..models import ProjectPicture
from ..services import (
    ProjectCreationService,
    ProjectManagementService,
    start_home_page_early,
    start_initial_build,
)
from .serializers import (
    ProjectSerializer,
    ProjectCreateSerializer
)

logger = logging.getLogger(__name__)

class ProjectListPagination(PageNumberPagination):
    """Every app in one answer: the projects page counts them, searches them
    and shows a few at a time by itself."""
    page_size = 500

class ProjectListView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ProjectSerializer
    pagination_class = ProjectListPagination

    def get_queryset(self):
        service = ProjectManagementService(self.request.user)
        return service.get_active_projects()

class ProjectCreateView(generics.CreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ProjectCreateSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Creating a project starts a full agent build (start_initial_build
        # below), so it draws on the plan allowance exactly like a chat run and
        # is gated the same way. Without this the endpoint is an unmetered run
        # channel: agent_stream was the only caller of check_usage_allowed, so
        # a user out of allowance could keep building by creating projects.
        allowed, limit_payload = check_usage_allowed(request.user)
        if not allowed:
            return Response(limit_payload, status=status.HTTP_429_TOO_MANY_REQUESTS)

        project = None
        try:
            # The plan's project limit. Checked and the row saved under a lock
            # on the user, so two creates sent at once can't both see room for
            # one more and go over it.
            with transaction.atomic():
                get_user_model().objects.select_for_update().filter(pk=request.user.pk).first()
                allowed, limit_payload = check_project_limit(request.user)
                if not allowed:
                    return Response(limit_payload, status=status.HTTP_403_FORBIDDEN)
                project = serializer.save()  # Don't pass user here, handle it in serializer
            # The home page's first model call is nearly all of the founder's
            # wait and needs only what they typed, so it goes out now; the
            # project is set up while it runs.
            try:
                start_home_page_early(project)
            except Exception:
                logger.exception("Failed to start the home page early for project %s", project.id)
            # Bring the preview up the moment the scaffold is on disk,
            # alongside the build, so the workspace opens onto a live session
            # rather than paying the boot after the founder has already
            # waited. Best-effort, like the build kickoff.
            def warm_up(project):
                try:
                    start_preview_warmup(project)
                except Exception:
                    logger.exception("Failed to start preview warm-up for project %s", project.id)

            service = ProjectCreationService(request.user)
            service.create_project(project, on_files_ready=warm_up)

            # Hand the business name + description to the coding agent as the
            # first build prompt. Runs in the background; creation succeeds
            # even if the build can't start.
            try:
                start_initial_build(project, request.user)
            except Exception:
                logger.exception("Failed to start initial AI build for project %s", project.id)
            response_serializer = ProjectSerializer(project)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        except Exception:
            # Roll back the half-created project, then let the central exception
            # handler return a safe 500 instead of leaking the raw error string.
            if project:
                project.delete()
            logger.exception("Error creating project")
            raise
        
class ProjectDetailView(generics.RetrieveUpdateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ProjectSerializer
    
    def get_object(self):
        service = ProjectManagementService(self.request.user)
        project = service.get_project(self.kwargs['pk'])
        if not project:
            raise NotFound('Project not found')
        return project

class ProjectPictureView(APIView):
    """A picture of the app's home page, for its card on the projects page.

    204 when there is none, or when the browser already has this one (have, a
    version from X-Picture-Version). Asking also has a missing or outdated picture
    taken: X-Picture-Updating says whether one is on its way, so the page knows
    to ask again.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        project = ProjectManagementService(request.user).get_project(pk)
        if not project:
            raise NotFound('Project not found')
        picture = ProjectPicture.objects.filter(project=project).first()
        updating = app_pictures.ensure_current(project, picture.version if picture else '')
        if picture and picture.version != request.query_params.get('have'):
            response = HttpResponse(bytes(picture.image), content_type='image/jpeg')
        else:
            response = HttpResponse(status=status.HTTP_204_NO_CONTENT)
        if picture:
            response['X-Picture-Version'] = picture.version
        response['X-Picture-Updating'] = '1' if updating else '0'
        response['Cache-Control'] = 'private, no-store'
        return response

class ProjectDeleteView(generics.DestroyAPIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def destroy(self, request, *args, **kwargs):
        service = ProjectManagementService(request.user)
        project = service.get_project(self.kwargs['pk'])
        
        if not project:
            raise NotFound('Project not found')
            
        service.delete_project(project)
        return Response(status=status.HTTP_204_NO_CONTENT)

class ProjectInitializeView(APIView):
    """
    Initialize a project with Django project structure.
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request, pk):
        logger.info(f"Initialize request received for project {pk}")
        
        try:
            # Ensure PROJECTS_ROOT exists before proceeding
            from django.conf import settings
            import os
            
            if not os.path.exists(settings.PROJECTS_ROOT):
                logger.warning(f"PROJECTS_ROOT directory does not exist: {settings.PROJECTS_ROOT}")
                try:
                    os.makedirs(settings.PROJECTS_ROOT, exist_ok=True)
                    logger.info(f"Created PROJECTS_ROOT directory: {settings.PROJECTS_ROOT}")
                except Exception:
                    logger.exception("Failed to create PROJECTS_ROOT directory")
                    raise
            
            service = ProjectCreationService(request.user)
            management_service = ProjectManagementService(request.user)
            project = management_service.get_project(pk)
            
            if not project:
                logger.error(f"Project not found: {pk}")
                raise NotFound('Project not found')
            
            logger.info(f"Found project {project.name} (ID: {project.id})")
            
            # Check if project is already initialized
            if project.is_initialized:
                logger.info(f"Project {project.name} (ID: {project.id}) is already initialized")
                return Response({
                    'success': True, 
                    'already_initialized': True,
                    'project_id': project.id,
                    'name': project.name,
                    'is_initialized': project.is_initialized
                }, status=status.HTTP_200_OK)
                
            # Add a check for partially initialized projects
            # Make sure the path exists
            if not hasattr(project, 'project_path') or not project.project_path:
                logger.error(f"Project {project.name} (ID: {project.id}) has no project_path set")
                
                # Try to assign a default path
                try:
                    from django.conf import settings
                    import os
                    from datetime import datetime
                    
                    # Create a default path based on user ID and project name
                    sanitized_name = ''.join(c if c.isalnum() else '_' for c in project.name)
                    if not sanitized_name[0].isalpha():
                        sanitized_name = 'project_' + sanitized_name
                        
                    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
                    unique_name = f"{sanitized_name}_{timestamp}"
                    
                    base_directory = os.path.join(settings.PROJECTS_ROOT, str(request.user.id))
                    
                    # Ensure the user's project directory exists
                    if not os.path.exists(base_directory):
                        os.makedirs(base_directory, exist_ok=True)
                        logger.info(f"Created user project directory: {base_directory}")
                    
                    project_path = os.path.join(base_directory, unique_name)
                    
                    # Set and save the path
                    project.project_path = project_path
                    project.save()
                    logger.info(f"Assigned default project path: {project_path}")
                except Exception:
                    logger.exception("Failed to assign default project path")
                    raise
            
            # Initialize the project
            try:
                logger.info(f"Starting initialization for project {project.name} (ID: {project.id})")
                result = service.initialize_project(project)
                if isinstance(result, dict) and result.get('success'):
                    logger.info(f"Project {project.name} (ID: {project.id}) successfully initialized")
                    
                    return Response({
                        'success': True,
                        'project_id': project.id,
                        'name': project.name,
                        'is_initialized': project.is_initialized
                    }, status=status.HTTP_200_OK)
                else:
                    # Project may have been initialized but the result wasn't properly formatted
                    project.refresh_from_db()
                    if project.is_initialized:
                        logger.info(f"Project marked as initialized despite non-standard result format")
                        return Response({
                            'success': True,
                            'project_id': project.id,
                            'name': project.name,
                            'is_initialized': project.is_initialized
                        }, status=status.HTTP_200_OK)
                    else:
                        logger.error(f"Project initialization returned unexpected result: {result}")
                        return Response({
                            'error': "Project initialization returned unexpected result",
                            'project_id': project.id,
                            'name': project.name
                        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            except Exception:
                logger.exception(
                    "Failed to initialize project %s (ID: %s)", project.name, project.id
                )
                raise
        except APIException:
            # NotFound (missing/other-user project) and friends must keep their
            # proper status instead of being masked as a 500.
            raise
        except Exception:
            logger.exception("Unhandled exception in project initialization")
            raise

class ProjectStatusView(APIView):
    """
    Check the status of a project.
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request, pk):
        management_service = ProjectManagementService(request.user)
        project = management_service.get_project(pk)
        
        if not project:
            raise NotFound('Project not found')
            
        return Response({
            'id': project.id,
            'name': project.name,
            'is_initialized': project.is_initialized,
            'generation_status': project.generation_status,
            'project_path': project.project_path,
            'created_at': project.created_at,
            'updated_at': project.updated_at
        }, status=status.HTTP_200_OK)