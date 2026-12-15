import type { RouteRecordRaw } from 'vue-router'
import Projects from '../views/Projects.vue'
import CreateProject from '../views/CreateProject.vue'

/**
 * Project-manager routes: the projects page, step 2 of Imagi's three steps
 * (Connect your AI, Projects, Workspace), and its create-an-app page. Opening
 * a project goes straight to its workspace (build module).
 *
 * The old per-project hub addresses (/imagi/project/<name>, and the tool pages
 * under it) now forward to that project's workspace so saved links keep
 * working. businessTools.ts stays for tools that may come later.
 */
const toWorkspace = (to: { params: Record<string, string | string[]> }) => ({
  name: 'builder-workspace',
  params: { projectName: String(to.params.projectName) },
})

const routes: RouteRecordRaw[] = [
  {
    path: '/imagi',
    name: 'builder',
    redirect: { name: 'projects' }
  },
  {
    path: '/imagi/projects',
    name: 'projects',
    component: Projects,
    meta: {
      requiresAuth: true,
      title: 'Projects'
    }
  },
  {
    path: '/imagi/projects/new',
    name: 'project-create',
    component: CreateProject,
    meta: {
      requiresAuth: true,
      title: 'Create an app'
    }
  },
  {
    path: '/imagi/project/:projectName',
    name: 'project-hub',
    redirect: toWorkspace
  },
  {
    path: '/imagi/project/:projectName/:category',
    name: 'project-tool',
    redirect: toWorkspace
  }
]

export default routes
