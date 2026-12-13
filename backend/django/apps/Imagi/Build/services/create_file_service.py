"""
Service for creating files in projects.
"""

import os
import re
import uuid
import logging
from datetime import datetime
from rest_framework.exceptions import ValidationError, NotFound
from apps.Imagi.ProjectManager.models import Project
from .safe_paths import resolve_safe
from . import frontend_stack

logger = logging.getLogger(__name__)

class CreateFileService:
    def __init__(self, user=None, project=None):
        """
        Initialize the file creation service with either a user or a project.
        If a project is provided, it will be used directly.
        If a user is provided, project_id must be passed to methods.
        """
        self.user = user
        self.project = project
        
        if project:
            self.project_path = project.project_path
    
    def get_project(self, project_id):
        """Get a project by ID when initialized with user."""
        if not self.user:
            raise ValidationError("CreateFileService initialized without user")

        try:
            return Project.objects.get(id=project_id, user=self.user, is_active=True)
        except Project.DoesNotExist:
            raise NotFound('Project not found')

    def _resolve_project(self, project_id=None):
        """Return the Project object this service is operating on."""
        if self.project:
            return self.project
        if project_id:
            return self.get_project(project_id)
        return None
    
    def get_project_path(self, project_id=None):
        """Get the project path for the current project or specified project ID."""
        try:
            if self.project:
                if not self.project.project_path:
                    logger.error(f"Project {self.project.id} has no project_path")
                    return None
                return self.project.project_path
                
            if project_id:
                project = self.get_project(project_id)
                if not project.project_path:
                    logger.error(f"Project {project.id} has no project_path")
                    return None
                return project.project_path
                
            raise ValidationError("No project specified")
        except Exception as e:
            logger.error(f"Error getting project path: {str(e)}")
            return None
    
    def _is_dual_stack_project(self, project_path):
        """Check if this is a dual-stack project (a frontend/react, or for older
        projects frontend/vuejs, directory plus backend/django)."""
        has_frontend = any(
            os.path.exists(os.path.join(project_path, rel))
            for rel in frontend_stack.all_frontend_dirs()
        )
        backend_django_path = os.path.join(project_path, 'backend', 'django')
        return has_frontend and os.path.exists(backend_django_path)
    
    def _get_file_type(self, file_path):
        """Get the type of a file based on its extension."""
        ext = os.path.splitext(file_path)[1].lower()
        
        type_mapping = {
            '.html': 'html',
            '.css': 'css',
            '.js': 'javascript',
            '.json': 'json',
            '.py': 'python',
            '.md': 'markdown',
            '.txt': 'text',
            '.vue': 'vue',
            '.ts': 'typescript',
            '.tsx': 'typescript',
        }
        
        return type_mapping.get(ext, 'unknown')
    
    def _generate_default_content(self, file_path, file_type):
        """Generate default content for a file based on its type and path."""
        if file_type == 'vue':
            # Extract component name from file path
            file_name = os.path.basename(file_path).replace('.vue', '')
            
            # Determine if this is a view or component based on path
            is_view = '/views/' in file_path
            is_atom = '/atoms/' in file_path
            is_molecule = '/molecules/' in file_path
            is_organism = '/organisms/' in file_path
            
            if is_view:
                # Generate view template
                return f'''<template>
  <div class="min-h-screen bg-gray-50 dark:bg-gray-900">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <h1 class="text-3xl font-bold text-gray-900 dark:text-white mb-6">
        {file_name}
      </h1>
      
      <!-- Add your content here -->
      <div class="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
        <p class="text-gray-600 dark:text-gray-300">
          Welcome to {file_name}
        </p>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import {{ ref, onMounted }} from 'vue'

// Define component name
defineOptions({{ name: '{file_name}' }})

// Add your reactive state here
const loading = ref(false)

// Lifecycle hooks
onMounted(() => {{
  console.log('{file_name} mounted')
}})
</script>

<style scoped>
/* Add component-specific styles here */
</style>
'''
            else:
                # Generate component template
                atomic_level = 'Component'
                if is_atom:
                    atomic_level = 'Atom'
                elif is_molecule:
                    atomic_level = 'Molecule'
                elif is_organism:
                    atomic_level = 'Organism'
                
                return f'''<template>
  <div class="{file_name.lower()}-component">
    <!-- {atomic_level}: {file_name} -->
    <slot />
  </div>
</template>

<script setup lang="ts">
import {{ ref }} from 'vue'

// Define component name
defineOptions({{ name: '{file_name}' }})

// Define props
interface Props {{
  // Add your props here
}}

const props = withDefaults(defineProps<Props>(), {{
  // Add default values here
}})

// Define emits
const emit = defineEmits<{{
  // Add your events here
  // (e: 'event-name', payload: any): void
}}>()

// Add your reactive state and logic here
</script>

<style scoped>
.{file_name.lower()}-component {{
  /* Add component-specific styles here */
}}
</style>
'''
        elif file_type == 'typescript' and file_path.endswith('.tsx'):
            # A React component (or page, under views/).
            file_name = os.path.splitext(os.path.basename(file_path))[0]
            component = re.sub(r'[^0-9A-Za-z_]', '', file_name) or 'Component'
            if not component[0].isalpha():
                component = f'Component{component}'
            if '/views/' in file_path:
                return f'''export default function {component}() {{
  return (
    <div className="min-h-screen bg-gray-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-6">{component}</h1>
        <div className="bg-white rounded-lg shadow p-6">
          <p className="text-gray-600">Welcome to {component}</p>
        </div>
      </div>
    </div>
  )
}}
'''
            return f'''import type {{ ReactNode }} from 'react'

interface {component}Props {{
  children?: ReactNode
}}

export default function {component}({{ children }}: {component}Props) {{
  return <div className="{component.lower()}-component">{{children}}</div>
}}
'''
        elif file_type == 'typescript':
            return '// TypeScript file\n\nexport {}\n'
        elif file_type == 'javascript':
            return '// JavaScript file\n\nexport {}\n'
        elif file_type == 'css':
            return '/* CSS file */\n\n'
        elif file_type == 'html':
            return '<!DOCTYPE html>\n<html>\n<head>\n    <title>New Page</title>\n</head>\n<body>\n    <h1>New Page</h1>\n</body>\n</html>\n'
        
        return ''
    
    def create_file(self, file_data, project_id=None):
        """Create a new file."""
        try:
            # Get the project path
            project_path = self.get_project_path(project_id)
            
            # Check if this is a dual-stack project
            is_dual_stack = self._is_dual_stack_project(project_path)
            # Where UI files go: frontend/react, or frontend/vuejs in older projects.
            frontend_dir = frontend_stack.frontend_dir(project_path)
            
            # Extract file data
            if isinstance(file_data, dict):
                # Handle new format with detailed file info
                name = file_data.get('name', '')
                content = file_data.get('content', '')
                file_type = file_data.get('type', '')
                
                if not name:
                    raise ValueError("File name is required")
                
                # Check if this is a relative path or just a filename
                if '/' in name:
                    # This is a relative path - use as is
                    file_path = name
                else:
                    # Determine directory based on file type and project structure.
                    # Dual-stack projects have no Django templates/static — all
                    # UI files belong to the frontend.
                    if not any(name.startswith(prefix) for prefix in ['templates/', 'static/', 'backend/', 'frontend/']):
                        if file_type == 'html':
                            if is_dual_stack:
                                file_path = f"{frontend_dir}/public/{name}"
                            else:
                                file_path = f"templates/{name}"
                        elif file_type == 'css':
                            if is_dual_stack:
                                file_path = f"{frontend_dir}/src/assets/css/{name}"
                            else:
                                file_path = f"static/css/{name}"
                        elif file_type == 'javascript':
                            if is_dual_stack:
                                file_path = f"{frontend_dir}/src/{name}"
                            else:
                                file_path = f"static/{name}"
                        elif file_type in ['vue', 'typescript']:
                            # For frontend code, if no path prefix, assume frontend/<stack>/src/
                            if is_dual_stack:
                                file_path = f"{frontend_dir}/src/{name}"
                            else:
                                file_path = name
                        else:
                            file_path = name
                    else:
                        file_path = name
                    
                    # Ensure CSS files are in the correct location
                    if file_type == 'css':
                        if is_dual_stack and not file_path.startswith(f'{frontend_dir}/'):
                            file_name = os.path.basename(file_path)
                            file_path = f"{frontend_dir}/src/assets/css/{file_name}"
                        elif not is_dual_stack and not file_path.startswith('static/css/'):
                            file_name = os.path.basename(file_path)
                            file_path = f"static/css/{file_name}"
            
            # Resolve inside the project — file_path comes straight from the
            # request body, so it can carry '..' segments or be absolute.
            full_file_path = resolve_safe(project_path, file_path)

            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(full_file_path), exist_ok=True)
            
            # Generate default content if none provided or if content is whitespace-only
            if not content or not content.strip():
                content = self._generate_default_content(file_path, file_type)
            
            # Write content to file with UTF-8 encoding
            with open(full_file_path, 'w', encoding='utf-8') as f:
                f.write(content)

            # Write through to the database copy of the project
            project = self._resolve_project(project_id)
            if project:
                from .project_files_service import record_file
                record_file(project, file_path, content=content)

            # Get file stats
            stats = os.stat(full_file_path)
            
            # Generate a unique ID for the file
            file_id = str(uuid.uuid4())
            
            # Determine if this is an HTML template file
            is_template = file_type == 'html' or (file_path.endswith('.html') and ('templates/' in file_path))
            
            logger.info(f"Successfully created file: {file_path}")
            
            return {
                'id': file_id,
                'name': os.path.basename(file_path),
                'path': file_path,
                'content': content,
                'type': file_type or self._get_file_type(file_path),
                'lastModified': datetime.fromtimestamp(stats.st_mtime).isoformat(),
                'is_template': is_template
            }
        except Exception as e:
            logger.error(f"Error creating file: {str(e)}")
            raise

