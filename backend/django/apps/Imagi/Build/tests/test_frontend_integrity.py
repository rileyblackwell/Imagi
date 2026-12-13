"""
Tests for the frontend import-integrity check.

The check gates what reaches the tree the preview serves, so both directions
matter: it must catch a reference to a file that was never written, and it
must never flag a project that is actually fine — a false positive would
discard a perfectly good build.
"""

import os
import shutil
import tempfile

from django.test import TestCase

from apps.Imagi.Build.services.frontend_integrity import (
    describe_unresolved_imports,
    find_auth_link_problems,
    find_router_contract_problems,
    find_unresolved_imports,
)


class FrontendIntegrityTests(TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='imagi-integrity-')
        self.src = os.path.join(self.root, 'frontend', 'vuejs', 'src')
        os.makedirs(self.src)
        self.addCleanup(shutil.rmtree, self.root, True)

    def _write(self, rel_path, content):
        path = os.path.join(self.src, rel_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as f:
            f.write(content)
        return path

    def _imports(self):
        return find_unresolved_imports(self.root)

    def test_no_frontend_is_not_a_problem(self):
        self.assertEqual(find_unresolved_imports(tempfile.mkdtemp()), [])

    def test_missing_aliased_file_is_reported(self):
        self._write(
            'apps/home/views/HomeView.vue',
            "<script setup lang=\"ts\">\n"
            "import SiteHeader from '@/shared/components/SiteHeader.vue'\n"
            "</script>\n",
        )
        self.assertEqual(self._imports(), [{
            'file': 'frontend/vuejs/src/apps/home/views/HomeView.vue',
            'import': '@/shared/components/SiteHeader.vue',
        }])

    def test_missing_lazy_route_component_is_reported(self):
        # The most common shape a cut-short build leaves behind: a route
        # pointing at a page the agent never got around to writing.
        self._write(
            'apps/home/router/index.ts',
            "const routes = [\n"
            "  { path: '/pricing', component: () => import('../views/Pricing.vue') },\n"
            "]\n",
        )
        self.assertEqual(
            [p['import'] for p in self._imports()], ['../views/Pricing.vue']
        )

    def test_resolved_imports_are_not_reported(self):
        self._write('shared/components/SiteHeader.vue', '<template><header /></template>\n')
        self._write('apps/home/views/Pricing.vue', '<template><div /></template>\n')
        self._write('apps/home/stores/index.ts', "export const useHome = () => {}\n")
        self._write('assets/css/main.css', 'body { margin: 0; }\n')
        self._write(
            'apps/home/views/HomeView.vue',
            "<script setup lang=\"ts\">\n"
            "import SiteHeader from '@/shared/components/SiteHeader.vue'\n"
            "import { useHome } from '../stores'\n"  # directory -> index.ts
            "const Pricing = () => import('./Pricing.vue')\n"
            "</script>\n",
        )
        self._write('main.ts', "import './assets/css/main.css'\n")
        self.assertEqual(self._imports(), [])

    def test_package_imports_are_ignored(self):
        # npm packages live in the shared dependency store, not the project.
        self._write(
            'main.ts',
            "import { createApp } from 'vue'\n"
            "import axios from 'axios'\n"
            "import { faUser } from '@fortawesome/free-solid-svg-icons'\n",
        )
        self.assertEqual(self._imports(), [])

    def test_extensionless_and_index_imports_resolve(self):
        self._write('shared/services/api.ts', 'export default {}\n')
        self._write('shared/stores/index.ts', 'export const s = 1\n')
        self._write(
            'apps/home/views/HomeView.vue',
            "import api from '@/shared/services/api'\n"
            "import { s } from '@/shared/stores'\n",
        )
        self.assertEqual(self._imports(), [])

    def test_css_at_import_is_not_treated_as_a_module_import(self):
        self._write(
            'apps/home/views/HomeView.vue',
            "<style>\n@import './nowhere.css';\n</style>\n",
        )
        self.assertEqual(self._imports(), [])

    def test_dynamic_specifiers_are_skipped(self):
        # A runtime-built path can't be checked statically; reporting it would
        # discard a build over something that may well be fine.
        self._write(
            'apps/home/views/HomeView.vue',
            "const load = (n) => import(`../views/${n}.vue`)\n",
        )
        self.assertEqual(self._imports(), [])

    def test_node_modules_is_not_scanned(self):
        self._write('../node_modules/pkg/index.js', "import x from './missing.js'\n")
        self.assertEqual(self._imports(), [])

    def test_each_broken_specifier_is_reported_once_per_file(self):
        self._write(
            'apps/home/views/HomeView.vue',
            "import A from './Missing.vue'\n"
            "import B from './Missing.vue'\n",
        )
        self.assertEqual(len(self._imports()), 1)

    def _write_public(self, rel_path, content=''):
        path = os.path.join(self.root, 'frontend', 'vuejs', 'public', rel_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as f:
            f.write(content)
        return path

    def test_missing_template_image_is_reported(self):
        # Observed in a real first build: the agent wrote a hero <img> pointing
        # at an image file it could not create. Vite compiles a template src
        # into an import, so this renders broken and fails the production
        # build — exactly the class of dangling reference this gate exists for.
        self._write(
            'apps/home/views/HomeView.vue',
            '<template>\n'
            '  <img src="/images/coffee-hero.jpg" alt="Pouring coffee" />\n'
            '</template>\n',
        )
        self.assertEqual(self._imports(), [{
            'file': 'frontend/vuejs/src/apps/home/views/HomeView.vue',
            'import': '/images/coffee-hero.jpg',
        }])

    def test_template_image_present_in_public_resolves(self):
        self._write_public('images/hero.jpg', 'jpegbytes')
        self._write(
            'apps/home/views/HomeView.vue',
            '<template><img src="/images/hero.jpg" /></template>\n',
        )
        self.assertEqual(self._imports(), [])

    def test_relative_template_image_is_checked(self):
        self._write(
            'apps/home/views/HomeView.vue',
            '<template><img src="./logo.svg" /></template>\n',
        )
        self.assertEqual([p['import'] for p in self._imports()], ['./logo.svg'])

    def test_bound_src_expressions_are_skipped(self):
        # ':src' / 'v-bind:src' hold an expression, not a path — the value is
        # decided at runtime, so a static check must not judge it.
        self._write(
            'apps/home/views/HomeView.vue',
            '<template>\n'
            '  <img :src="product.imageUrl" />\n'
            '  <img v-bind:src="heroSrc" />\n'
            '</template>\n',
        )
        self.assertEqual(self._imports(), [])

    def test_remote_and_inline_sources_are_skipped(self):
        self._write(
            'apps/home/views/HomeView.vue',
            '<template>\n'
            '  <img src="https://cdn.example.com/a.jpg" />\n'
            '  <img src="//cdn.example.com/b.jpg" />\n'
            '  <img src="data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=" />\n'
            '</template>\n',
        )
        self.assertEqual(self._imports(), [])

    def test_root_absolute_import_is_checked(self):
        self._write('apps/home/views/HomeView.vue', "import logo from '/logo.png'\n")
        self.assertEqual([p['import'] for p in self._imports()], ['/logo.png'])

    def test_scaffolded_app_router_is_accepted(self):
        self._write(
            'apps/home/router/index.ts',
            "import type { RouteRecordRaw } from 'vue-router'\n"
            "import HomeView from '../views/HomeView.vue'\n"
            "\n"
            "const routes: RouteRecordRaw[] = [\n"
            "  { path: '/', name: 'home-view', component: HomeView }\n"
            "]\n"
            "\n"
            "export { routes }\n",
        )
        self.assertEqual(find_router_contract_problems(self.root), [])

    def test_default_exported_route_array_is_accepted(self):
        # The root router takes an array from either export.
        self._write(
            'apps/home/router/index.ts',
            "import HomeView from '../views/HomeView.vue'\n"
            "export default [\n"
            "  { path: '/', component: HomeView }\n"
            "]\n",
        )
        self.assertEqual(find_router_contract_problems(self.root), [])

    def test_app_router_rewritten_as_a_real_router_is_reported(self):
        # Observed in a real first build. This compiles, type-checks, and passes
        # `vite build` — then vue-router silently resolves to zero routes, so
        # every page including home 404s. Nothing else catches it.
        self._write(
            'apps/home/router/index.ts',
            "import { createRouter, createWebHistory } from 'vue-router'\n"
            "import HomeView from '../views/HomeView.vue'\n"
            "\n"
            "const routes = [{ path: '/', component: HomeView }]\n"
            "const router = createRouter({ history: createWebHistory(), routes })\n"
            "export default router\n",
        )
        problems = find_router_contract_problems(self.root)
        self.assertEqual(
            [p['file'] for p in problems],
            ['frontend/vuejs/src/apps/home/router/index.ts'],
        )
        self.assertIn('createRouter', problems[0]['detail'])

    def test_app_router_without_a_routes_export_is_reported(self):
        self._write(
            'apps/home/router/index.ts',
            "import HomeView from '../views/HomeView.vue'\n"
            "const routes = [{ path: '/', component: HomeView }]\n",
        )
        problems = find_router_contract_problems(self.root)
        self.assertIn('does not export', problems[0]['detail'])

    def test_every_app_router_is_checked(self):
        self._write('apps/home/router/index.ts', "export { routes }\n")
        self._write(
            'apps/shop/router/index.ts',
            "import { createRouter } from 'vue-router'\n"
            "export default createRouter({ routes: [] })\n",
        )
        self.assertEqual(
            [p['file'] for p in find_router_contract_problems(self.root)],
            ['frontend/vuejs/src/apps/shop/router/index.ts'],
        )

    def test_description_lists_every_problem(self):
        problems = [
            {'file': 'a.vue', 'import': './x.vue'},
            {'file': 'b.vue', 'import': '@/y.vue'},
        ]
        described = describe_unresolved_imports(problems)
        self.assertIn('a.vue', described)
        self.assertIn('./x.vue', described)
        self.assertIn('@/y.vue', described)


class AuthLinkTests(TestCase):
    """Whether the built home page still reaches the prebuilt auth pages.

    The scaffold ships a home page linking to both; a first build rewrites
    that page wholesale, and one that drops the links leaves the founder with
    sign-in and register pages nothing points at.
    """

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='imagi-auth-links-')
        self.src = os.path.join(self.root, 'frontend', 'vuejs', 'src')
        os.makedirs(self.src)
        self.addCleanup(shutil.rmtree, self.root, True)

    def _write(self, rel_path, content):
        path = os.path.join(self.src, rel_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as f:
            f.write(content)
        return path

    def _scaffold_auth_app(self):
        self._write('apps/auth/views/SignInView.vue', "<template><form /></template>\n")

    def test_a_page_keeping_both_links_is_clean(self):
        self._scaffold_auth_app()
        self._write(
            'apps/home/views/HomeView.vue',
            "<template>\n"
            "  <router-link to=\"/auth/signin\">Sign in</router-link>\n"
            "  <router-link to=\"/auth/register\">Start free</router-link>\n"
            "</template>\n",
        )
        self.assertEqual(find_auth_link_problems(self.root), [])

    def test_a_dropped_link_is_reported(self):
        self._scaffold_auth_app()
        self._write(
            'apps/home/views/HomeView.vue',
            "<template><router-link to=\"/auth/signin\">Sign in</router-link></template>\n",
        )
        self.assertEqual(
            find_auth_link_problems(self.root), [{'path': '/auth/register'}]
        )

    def test_a_page_that_dropped_auth_entirely_reports_both(self):
        self._scaffold_auth_app()
        self._write('apps/home/views/HomeView.vue', "<template><h1>Beanline</h1></template>\n")
        self.assertEqual(
            [p['path'] for p in find_auth_link_problems(self.root)],
            ['/auth/signin', '/auth/register'],
        )

    def test_links_count_from_anywhere_in_the_app(self):
        # A build that put its header in a component of its own still gives the
        # founder a way in, so it is not reported.
        self._scaffold_auth_app()
        self._write('apps/home/views/HomeView.vue', "<template><SiteHeader /></template>\n")
        self._write(
            'apps/home/components/SiteHeader.vue',
            "<template>\n"
            "  <router-link to=\"/auth/signin\">Sign in</router-link>\n"
            "  <router-link to=\"/auth/register\">Join</router-link>\n"
            "</template>\n",
        )
        self.assertEqual(find_auth_link_problems(self.root), [])

    def test_a_project_without_an_auth_app_is_not_reported(self):
        # Nothing to link to: this check reports a link that was lost, not one
        # that never existed.
        self._write('apps/home/views/HomeView.vue', "<template><h1>Beanline</h1></template>\n")
        self.assertEqual(find_auth_link_problems(self.root), [])


def _compiler_available():
    import shutil as _shutil
    from apps.Imagi.Build.services.frontend_integrity import _find_compiler

    return bool(_shutil.which('node') and _find_compiler([]))


class SfcCompileCheckTests(TestCase):
    """Vue's own SFC compiler over the files, as Vite would run it."""

    VIEW = 'frontend/vuejs/src/apps/home/views/ContactView.vue'

    def setUp(self):
        if not _compiler_available():
            self.skipTest('node and @vue/compiler-sfc are not installed')
        self.root = tempfile.mkdtemp(prefix='imagi-sfc-')
        self.addCleanup(shutil.rmtree, self.root, True)

    def _write(self, rel, content):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as f:
            f.write(content)

    def test_a_stray_closing_tag_is_caught_with_its_line(self):
        from apps.Imagi.Build.services.frontend_integrity import find_sfc_problems

        self._write(self.VIEW, '<template>\n  <section>\n    <p>Hi</p>\n  </div>\n  </section>\n</template>\n')
        problems = find_sfc_problems(self.root, [self.VIEW])
        self.assertEqual(problems, [{'file': self.VIEW, 'error': 'Invalid end tag. (line 4)'}])

    def test_script_and_expression_errors_are_caught(self):
        from apps.Imagi.Build.services.frontend_integrity import find_sfc_problems

        self._write('frontend/vuejs/src/A.vue', '<template><div /></template>\n<script setup lang="ts">\nconst a = ;\n</script>\n')
        self._write('frontend/vuejs/src/B.vue', '<template><div>{{ a. }}</div></template>\n')
        problems = find_sfc_problems(self.root)
        self.assertEqual(sorted(p['file'] for p in problems), [
            'frontend/vuejs/src/A.vue', 'frontend/vuejs/src/B.vue',
        ])

    def test_a_sound_component_and_other_files_pass(self):
        from apps.Imagi.Build.services.frontend_integrity import find_sfc_problems

        self._write(self.VIEW, (
            '<template>\n  <main class="p-4">\n    <h1>{{ title }}</h1>\n'
            '    <router-link v-for="p in pages" :key="p" :to="p">{{ p }}</router-link>\n'
            '  </main>\n</template>\n\n<script setup lang="ts">\nimport { ref } from \'vue\'\n'
            "const title = ref<string>('Contact')\nconst pages = ['/', '/about']\n</script>\n"
        ))
        self._write('frontend/vuejs/src/main.ts', 'this is not even valid ts {')
        self.assertEqual(find_sfc_problems(self.root), [])
        self.assertEqual(find_sfc_problems(self.root, ['frontend/vuejs/src/main.ts', 'missing.vue']), [])

    def test_no_compiler_means_no_problems_rather_than_a_blocked_build(self):
        from unittest.mock import patch
        from apps.Imagi.Build.services import frontend_integrity

        self._write(self.VIEW, '<template></div></template>')
        with patch.object(frontend_integrity, '_find_compiler', return_value=None):
            self.assertEqual(frontend_integrity.find_sfc_problems(self.root, [self.VIEW]), [])


def _esbuild_available():
    import shutil as _shutil
    from apps.Imagi.Build.services.frontend_integrity import _ESBUILD_PACKAGE, _find_compiler

    return bool(_shutil.which('node') and _find_compiler([], _ESBUILD_PACKAGE))


class ReactCompileCheckTests(TestCase):
    """esbuild over a React project's files, as Vite would run it."""

    VIEW = 'frontend/react/src/apps/home/views/ContactView.tsx'

    def setUp(self):
        if not _esbuild_available():
            self.skipTest('node and esbuild are not installed')
        self.root = tempfile.mkdtemp(prefix='imagi-tsx-')
        self.addCleanup(shutil.rmtree, self.root, True)

    def _write(self, rel, content):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as f:
            f.write(content)

    def test_a_mismatched_closing_tag_is_caught_with_its_line(self):
        from apps.Imagi.Build.services.frontend_integrity import find_sfc_problems

        self._write(self.VIEW, (
            'export default function ContactView() {\n'
            '  return (\n    <section>\n      <p>Hi</p>\n    </div>\n  )\n}\n'
        ))
        problems = find_sfc_problems(self.root, [self.VIEW])
        self.assertEqual([p['file'] for p in problems], [self.VIEW])
        self.assertIn('(line 5)', problems[0]['error'])

    def test_a_sound_component_passes(self):
        from apps.Imagi.Build.services.frontend_integrity import find_sfc_problems

        self._write(self.VIEW, (
            "import { useState } from 'react'\nimport { Link } from 'react-router'\n\n"
            'export default function ContactView() {\n'
            "  const [sent, setSent] = useState<boolean>(false)\n"
            '  return (\n    <main className="p-4">\n'
            '      {sent ? <p>Thanks</p> : <button onClick={() => setSent(true)}>Send</button>}\n'
            '      <Link to="/">Home</Link>\n    </main>\n  )\n}\n'
        ))
        self._write('frontend/react/src/apps/home/types.d.ts', 'declare const x: number\n')
        self.assertEqual(find_sfc_problems(self.root), [])

    def test_typescript_files_are_checked_too(self):
        from apps.Imagi.Build.services.frontend_integrity import find_sfc_problems

        self._write('frontend/react/src/shared/config.ts', 'export const a = ;\n')
        self.assertEqual(
            [p['file'] for p in find_sfc_problems(self.root)],
            ['frontend/react/src/shared/config.ts'],
        )


class ReactRouterContractTests(TestCase):
    """The router contract in a React project: router/index.tsx exports routes."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='imagi-react-router-')
        self.src = os.path.join(self.root, 'frontend', 'react', 'src')
        os.makedirs(self.src)
        self.addCleanup(shutil.rmtree, self.root, True)

    def _write(self, rel_path, content):
        path = os.path.join(self.src, rel_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as f:
            f.write(content)

    def test_the_scaffolded_react_router_is_accepted(self):
        from apps.Imagi.Build.services.codegen.prebuilt_apps.home_react import HOME_ROUTER_TSX

        self._write('apps/home/router/index.tsx', HOME_ROUTER_TSX)
        self.assertEqual(find_router_contract_problems(self.root), [])

    def test_an_app_router_that_creates_a_browser_router_is_reported(self):
        self._write(
            'apps/home/router/index.tsx',
            "import { createBrowserRouter } from 'react-router'\n"
            "import HomeView from '../views/HomeView'\n"
            "export default createBrowserRouter([{ path: '/', element: <HomeView /> }])\n",
        )
        problems = find_router_contract_problems(self.root)
        self.assertEqual([p['file'] for p in problems], ['frontend/react/src/apps/home/router/index.tsx'])
        self.assertIn('createBrowserRouter', problems[0]['detail'])
        self.assertIn('frontend/react/src/router', problems[0]['detail'])

    def test_an_app_router_without_a_routes_export_is_reported(self):
        self._write('apps/home/router/index.tsx', "export const pages = []\n")
        self.assertEqual(len(find_router_contract_problems(self.root)), 1)
