"""
A project's shared memory: titled memories in folders, which every
coordinator and thread prompt lists by title and opens on demand; kept
memories the automatic passes never touch; the daily tidy-up; threads' memories that land with
their work; the capture pass; undo; the workspace API; and moving the old
one-document memory into titled memories.
"""

import importlib
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.apps import apps as django_apps
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.authtoken.models import Token

from apps.Imagi.Build.models import (
    AgentMessage,
    ProjectMemoryChange,
    ProjectMemoryDocument,
    ProjectMemoryEntry,
)
from apps.Imagi.Build.services import project_memory
from apps.Imagi.Build.services.base_agent import AgentContext
from apps.Imagi.Build.tests.test_scheduling import _ScheduleTestCase


class _FakeCaptureModel:
    """Stands in for the Anthropic client: records the prompt it was given and
    answers with the tool call it was set up with (update_memory's changes,
    or the whole input, such as tidy_memory's)."""

    def __init__(self, changes=None, answer=None):
        self.answer = answer if answer is not None else {'changes': changes or []}
        self.prompts = []
        self.messages = self

    def create(self, **kwargs):
        self.prompts.append(kwargs['messages'][0]['content'])
        return SimpleNamespace(
            content=[SimpleNamespace(type='tool_use', input=self.answer)],
            usage=SimpleNamespace(input_tokens=900, output_tokens=60),
        )


class _MemoryTestCase(_ScheduleTestCase):
    def _remember(self, title, details='', folder='decisions', **kwargs):
        return project_memory.remember(
            self.user.id, self.project.id, title, details, folder, **kwargs
        )

    def _entry(self, title):
        return ProjectMemoryEntry.objects.get(
            user=self.user, project_id=self.project.id, title=title,
        )

    def _titles(self):
        return list(
            ProjectMemoryEntry.objects.filter(user=self.user, project_id=self.project.id)
            .order_by('id').values_list('title', flat=True)
        )


class SavingAndReadingTests(_MemoryTestCase):
    def test_memories_go_in_their_folder_and_a_same_title_updates(self):
        self._remember('Brand colours', 'Navy and coral')
        self._remember('brand colours.', 'Navy and coral, no gradients')
        self._remember('A bakery in Grand Rapids', folder='app')

        self.assertEqual(self._titles(), ['Brand colours', 'A bakery in Grand Rapids'])
        colours = self._entry('Brand colours')
        self.assertEqual((colours.path, colours.body), ('decisions/brand-colours', 'Navy and coral, no gradients'))
        self.assertEqual(self._entry('A bakery in Grand Rapids').folder, 'app')
        self.assertEqual(ProjectMemoryChange.objects.count(), 3)
        doc = ProjectMemoryDocument.objects.get(user=self.user, project_id=self.project.id)
        self.assertEqual(doc.version, 3)

    def test_two_titles_with_the_same_slug_get_their_own_paths(self):
        self._remember('Menu: sticky')
        self._remember('Menu sticky!')
        self.assertEqual(
            sorted(ProjectMemoryEntry.objects.values_list('slug', flat=True)),
            ['menu-sticky', 'menu-sticky-2'],
        )

    def test_every_prompt_lists_titles_and_opens_details_on_demand(self):
        self._remember('Brand colours', 'Navy #1B2A4A with coral accents')
        self._remember('Tone', folder='preferences', kept=True)

        summary = project_memory.memory_summary(self.user.id, self.project.id)
        self.assertIn('Decisions (decisions/)\n- decisions/brand-colours: Brand colours …', summary)
        self.assertIn('- preferences/tone: Tone (kept)', summary)
        # Details stay out of the prompt until they are opened.
        self.assertNotIn('1B2A4A', summary)
        self.assertNotIn('About the app', summary)

        opened = project_memory.read_entries(
            self.user.id, self.project.id, ['decisions/brand-colours', 'Tone', 'nothing/here'],
        )
        self.assertEqual(opened[0]['details'], 'Navy #1B2A4A with coral accents')
        self.assertEqual(opened[0]['folder'], 'Decisions')
        self.assertTrue(opened[1]['kept'])
        self.assertEqual(opened[2], {'path': 'nothing/here', 'missing': True})

        from agents import RunContextWrapper
        from apps.Imagi.Build.services.coding_agent import create_coding_agent
        for kind in ('lead', 'task'):
            agent = create_coding_agent(kind=kind)
            ctx = AgentContext(user_id=self.user.id, project_id=self.project.id,
                               conversation_kind=kind, project_memory=summary)
            instructions = agent.instructions(RunContextWrapper(context=ctx), agent)
            self.assertIn('decisions/brand-colours', instructions)
            self.assertIn('read_memory', [tool.name for tool in agent.tools])

    def test_an_empty_memory_adds_nothing_to_the_prompt(self):
        self.assertEqual(project_memory.memory_summary(self.user.id, self.project.id), '')

    def test_forget_removes_only_the_memory_it_names(self):
        self._remember('Menu is sticky on every page')
        self._remember('Footer shows opening hours')
        self.assertIsNotNone(project_memory.forget(self.user.id, self.project.id, 'sticky'))
        self.assertEqual(self._titles(), ['Footer shows opening hours'])
        self._remember('Footer is dark')
        # Ambiguous or missing: nothing is removed.
        self.assertIsNone(project_memory.forget(self.user.id, self.project.id, 'footer'))
        self.assertIsNone(project_memory.forget(self.user.id, self.project.id, 'pricing'))
        self.assertIsNotNone(
            project_memory.forget(self.user.id, self.project.id, 'decisions/footer-is-dark')
        )
        self.assertEqual(self._titles(), ['Footer shows opening hours'])

    def test_search_finds_memories_by_title_first_then_details(self):
        self._remember('Opening hours', 'Mon to Sat, 7am to 3pm')
        self._remember('Brand colours', 'Navy and coral; matches the opening hours sign')
        found = project_memory.search_entries(self.user.id, self.project.id, 'opening hours')
        self.assertEqual([f['title'] for f in found], ['Opening hours', 'Brand colours'])
        self.assertEqual(project_memory.search_entries(self.user.id, self.project.id, 'pricing'), [])

    def test_a_long_line_is_titled_by_its_first_clause_with_the_line_as_details(self):
        line = ('The menu page lists every dish from the PDF, grouped by course, with prices '
                'and allergens shown under each dish name')
        title, details = project_memory.title_from_line(line)
        self.assertEqual(title, 'The menu page lists every dish from the PDF')
        self.assertEqual(details, line)
        self.assertEqual(project_memory.title_from_line('Short fact.'), ('Short fact.', ''))

    def test_past_the_cap_the_prompt_lists_kept_and_newest_and_counts_the_rest(self):
        self._remember('The rule the user set', kept=True)
        for i in range(120):
            self._remember(f'Fact number {i} about how the app is put together')
        summary = project_memory.memory_summary(self.user.id, self.project.id)
        self.assertLess(len(summary), project_memory.INDEX_MAX_CHARS + 800)
        self.assertIn('The rule the user set (kept)', summary)
        self.assertIn('Fact number 119', summary)
        self.assertNotIn('Fact number 0 ', summary)
        self.assertRegex(summary, r'\((\d+) more memories not listed')

    def test_a_running_thread_sees_a_memory_saved_mid_run(self):
        ctx = AgentContext(user_id=self.user.id, project_id=self.project.id)
        self.assertIsNone(project_memory.refresh_context(ctx))
        self._remember('Tone is friendly')
        self.assertIn('Tone is friendly', project_memory.refresh_context(ctx))
        self.assertIsNone(project_memory.refresh_context(ctx))


class KeptMemoryTests(_MemoryTestCase):
    def test_automatic_passes_never_change_or_remove_a_kept_memory(self):
        self._remember('Brand colours', 'Navy and coral', kept=True)
        for author in ('auto', 'tidy'):
            change = project_memory.apply_changes(self.user.id, self.project.id, [
                {'action': 'update', 'path': 'decisions/brand-colours', 'details': 'Green'},
                {'action': 'add', 'title': 'Brand colours', 'details': 'Green'},
                {'action': 'remove', 'path': 'decisions/brand-colours'},
            ], author=author)
            self.assertIsNone(change)
        entry = self._entry('Brand colours')
        self.assertEqual((entry.body, entry.kept), ('Navy and coral', True))

    def test_only_the_user_or_their_ask_makes_a_memory_kept(self):
        self._remember('Saved by the coordinator')
        self._remember('Asked for by the user', kept=True)
        project_memory.apply_changes(
            self.user.id, self.project.id,
            [{'action': 'add', 'title': 'Noticed automatically', 'kept': True}], author='auto',
        )
        kept = dict(ProjectMemoryEntry.objects.values_list('title', 'kept'))
        self.assertEqual(kept, {
            'Saved by the coordinator': False,
            'Asked for by the user': True,
            'Noticed automatically': False,
        })

    def test_the_user_can_change_and_release_a_kept_memory(self):
        project_memory.add_entry(self.user, self.project.id, 'decisions', 'Brand colours', 'Navy')
        entry = self._entry('Brand colours')
        self.assertTrue(entry.kept)
        project_memory.edit_entry(self.user, entry.id, {'body': 'Navy and coral', 'kept': False})
        entry.refresh_from_db()
        self.assertEqual((entry.body, entry.kept), ('Navy and coral', False))
        # Released, the automatic pass may update it again.
        project_memory.apply_changes(self.user.id, self.project.id, [
            {'action': 'update', 'path': entry.path, 'details': 'Navy, coral and cream'},
        ], author='auto')
        entry.refresh_from_db()
        self.assertEqual(entry.body, 'Navy, coral and cream')


class ThreadMemoryTests(_MemoryTestCase):
    def test_a_threads_memories_land_with_its_work_and_not_otherwise(self):
        _, kept = self._dispatch('Add a menu')
        _, dropped = self._dispatch('Add a footer')
        project_memory.add_thread_note(kept, 'Menu is sticky', 'At the top of every page', 'build')
        project_memory.add_thread_note(dropped, 'Footer is dark, with hours')
        self.assertEqual(project_memory.memory_summary(self.user.id, self.project.id), '')
        pending = project_memory.pending_notes(self.user, self.project.id)
        self.assertEqual([p['thread']['id'] for p in pending], [kept.id, dropped.id])
        self.assertEqual(pending[0]['notes'][0]['text'], 'Menu is sticky')

        project_memory.thread_landed(kept, capture=False)
        project_memory.thread_discarded(dropped)

        self.assertEqual(self._titles(), ['Menu is sticky'])
        entry = self._entry('Menu is sticky')
        self.assertEqual((entry.folder, entry.body, entry.author), ('build', 'At the top of every page', 'thread'))
        change = ProjectMemoryChange.objects.get()
        self.assertEqual((change.author, change.source_id), ('thread', kept.id))
        self.assertEqual(project_memory.pending_notes(self.user, self.project.id), [])

    def test_a_note_saved_before_memories_had_titles_still_lands(self):
        _, thread = self._dispatch('Add a menu')
        thread.memory_notes = [{'section': "How it's built", 'text': 'Menu lives in MenuView'}]
        thread.save(update_fields=['memory_notes'])
        project_memory.thread_landed(thread, capture=False)
        entry = self._entry('Menu lives in MenuView')
        self.assertEqual(entry.folder, 'build')


class ToolTests(_MemoryTestCase):
    def test_the_coordinator_saves_opens_and_forgets(self):
        from apps.Imagi.Build.services.tools import forget_impl, read_memory_impl, remember_impl

        ctx = self._ctx()
        saved = remember_impl(ctx, 'Brand colours', 'Navy and coral', 'decisions', user_asked=True)
        self.assertEqual((saved.get('saved'), saved.get('path')), ('now', 'decisions/brand-colours'), saved)
        self.assertTrue(self._entry('Brand colours').kept)
        # The run's own prompt sees it at once.
        self.assertIn('decisions/brand-colours', ctx.project_memory)

        opened = read_memory_impl(ctx, ['decisions/brand-colours'], 'coral')
        self.assertEqual(opened['memories'][0]['details'], 'Navy and coral')
        self.assertEqual(opened['found'][0]['path'], 'decisions/brand-colours')
        self.assertFalse(read_memory_impl(ctx)['success'])

        self.assertTrue(forget_impl(ctx, 'decisions/brand-colours')['removed'])
        self.assertEqual(self._titles(), [])

    def test_a_threads_remember_waits_for_its_work(self):
        from apps.Imagi.Build.services.tools import remember_impl

        _, thread = self._dispatch('Add a menu')
        saved = remember_impl(self._ctx(thread), 'Menu is sticky', folder='build')
        self.assertEqual(saved.get('saved'), 'when your work lands in the app', saved)
        self.assertEqual(self._titles(), [])
        thread.refresh_from_db()
        self.assertEqual(thread.memory_notes[0]['title'], 'Menu is sticky')


class CaptureTests(_MemoryTestCase):
    def test_capture_reads_a_coordinator_turn_and_applies_its_changes(self):
        self._remember('Colours', 'Navy and gold')
        self._remember('Logo', 'The painted dot', kept=True)
        AgentMessage.objects.create(conversation=self.lead, role='user',
                                    content='Actually make it navy and coral, and keep it calm.')
        AgentMessage.objects.create(conversation=self.lead, role='assistant',
                                    content='On it.', metadata={})
        model = _FakeCaptureModel([
            {'action': 'update', 'path': 'decisions/colours', 'details': 'Navy and coral'},
            {'action': 'add', 'folder': 'preferences', 'title': 'Prefers a calm tone'},
            {'action': 'remove', 'path': 'decisions/logo'},
        ])

        change = project_memory.capture(self.lead.id, client=model)

        self.assertIn('decisions/colours: Colours\n  Navy and gold', model.prompts[0])
        self.assertIn('decisions/logo (kept): Logo', model.prompts[0])
        self.assertIn('User: Actually make it navy and coral', model.prompts[0])
        self.assertEqual(self._entry('Colours').body, 'Navy and coral')
        self.assertEqual(self._entry('Prefers a calm tone').folder, 'preferences')
        # The kept memory is untouched.
        self.assertEqual(self._entry('Logo').body, 'The painted dot')
        self.assertEqual((change.author, change.source_id), ('auto', self.lead.id))
        self.assertEqual([line['op'] for line in change.lines], ['update', 'add'])
        # The turn was read once: a second pass has nothing new.
        self.assertIsNone(project_memory.capture(self.lead.id, client=model))
        self.assertEqual(len(model.prompts), 1)

    def test_capture_skips_turns_with_nothing_from_the_user(self):
        AgentMessage.objects.create(conversation=self.lead, role='user',
                                    content='[App error] The app reported these errors…')
        AgentMessage.objects.create(
            conversation=self.lead, role='assistant', content='The menu thread finished.',
            metadata={'task_report': {'kind': 'done'}},
        )
        model = _FakeCaptureModel([{'action': 'add', 'title': 'Should not be saved'}])
        self.assertIsNone(project_memory.capture(self.lead.id, client=model))
        self.assertEqual(model.prompts, [])

    def test_capture_of_a_landed_thread_reads_its_brief_and_files(self):
        _, thread = self._dispatch('Add a menu page with the dishes from the PDF')
        AgentMessage.objects.create(conversation=thread, role='user',
                                    content='Add a menu page with the dishes from the PDF')
        AgentMessage.objects.create(
            conversation=thread, role='assistant', content='Your menu page is live.',
            metadata={'files_changed': ['frontend/vuejs/src/apps/menu/views/MenuView.vue']},
        )
        model = _FakeCaptureModel([])
        self.assertIsNone(project_memory.capture(thread.id, client=model))
        self.assertIn('Brief from the coordinator: Add a menu page', model.prompts[0])
        self.assertIn('MenuView.vue', model.prompts[0])


class TidyTests(_MemoryTestCase):
    MERGE = {
        'summary': 'A bakery site for local families. Navy and coral, calm tone.',
        'changes': [
            {'action': 'add', 'folder': 'decisions', 'title': 'Brand look',
             'details': 'Navy #1B2A4A with coral accents; rounded buttons'},
            {'action': 'remove', 'path': 'decisions/colours'},
            {'action': 'remove', 'path': 'decisions/buttons-are-rounded'},
            {'action': 'remove', 'path': 'decisions/logo'},
        ],
    }

    def setUp(self):
        super().setUp()
        self._remember('Colours', 'Navy #1B2A4A with coral accents')
        self._remember('Buttons are rounded')
        self._remember('Logo', 'The painted dot', kept=True)

    def _doc(self):
        return ProjectMemoryDocument.objects.get(user=self.user, project_id=self.project.id)

    @patch('apps.Imagi.Build.services.usage_limits.record_usage')
    def test_it_merges_small_memories_writes_the_summary_and_leaves_kept_ones(self, metered):
        model = _FakeCaptureModel(answer=self.MERGE)

        change = project_memory.tidy_if_due(self.lead.id, client=model)

        self.assertIn('decisions/logo (kept): Logo', model.prompts[0])
        self.assertEqual(sorted(self._titles()), ['Brand look', 'Logo'])
        self.assertEqual(self._entry('Logo').body, 'The painted dot')
        doc = self._doc()
        self.assertEqual(doc.summary, self.MERGE['summary'])
        self.assertIsNotNone(doc.tidied_at)
        self.assertEqual(doc.tidied_version, doc.version)
        self.assertEqual(change.author, 'tidy')
        self.assertEqual([line['op'] for line in change.lines], ['add', 'remove', 'remove', 'summary'])
        self.assertTrue(metered.called)
        # The summary leads every prompt.
        prompt = project_memory.memory_summary(self.user.id, self.project.id)
        self.assertIn('Summary:\nA bakery site for local families.', prompt)

        # The whole tidy-up undoes at once.
        project_memory.undo_change(change)
        self.assertEqual(sorted(self._titles()), ['Buttons are rounded', 'Colours', 'Logo'])
        self.assertEqual(self._doc().summary, '')

    def test_it_runs_at_most_once_a_day_and_only_after_something_new(self):
        model = _FakeCaptureModel(answer={'summary': 'A bakery site.', 'changes': []})
        self.assertIsNotNone(project_memory.tidy_if_due(self.lead.id, client=model))
        # Nothing new since: not due, even a day later.
        doc = self._doc()
        ProjectMemoryDocument.objects.filter(pk=doc.pk).update(tidied_at=timezone.now() - timedelta(days=2))
        self.assertIsNone(project_memory.tidy_if_due(self.lead.id, client=model))
        # Something new, but tidied within the day: not yet.
        ProjectMemoryDocument.objects.filter(pk=doc.pk).update(tidied_at=timezone.now() - timedelta(hours=3))
        self._remember('Opens at 7am')
        self.assertIsNone(project_memory.tidy_if_due(self.lead.id, client=model))
        # A day on: due again.
        ProjectMemoryDocument.objects.filter(pk=doc.pk).update(tidied_at=timezone.now() - timedelta(hours=25))
        project_memory.tidy_if_due(self.lead.id, client=model)
        self.assertEqual(len(model.prompts), 2)

    def test_a_failed_tidy_up_is_tried_again_next_time(self):
        class Broken:
            messages = None

            def __init__(self):
                self.messages = self

            def create(self, **kwargs):
                raise RuntimeError('model unavailable')

        with self.assertRaises(RuntimeError):
            project_memory.tidy_if_due(self.lead.id, client=Broken())
        self.assertIsNone(self._doc().tidied_at)
        model = _FakeCaptureModel(answer={'summary': 'A bakery site.', 'changes': []})
        self.assertIsNotNone(project_memory.tidy_if_due(self.lead.id, client=model))

    def test_an_empty_memory_is_never_tidied(self):
        ProjectMemoryEntry.objects.all().delete()
        model = _FakeCaptureModel(answer=self.MERGE)
        self.assertIsNone(project_memory.tidy_if_due(self.lead.id, client=model))
        self.assertEqual(model.prompts, [])


class UndoTests(_MemoryTestCase):
    def test_undo_puts_memories_back_as_they_were(self):
        self._remember('Colours', 'Navy and gold')
        self._remember('Tagline', 'Bread worth waking up for')
        change = project_memory.apply_changes(self.user.id, self.project.id, [
            {'action': 'update', 'path': 'decisions/colours', 'title': 'Brand colours',
             'details': 'Navy and coral'},
            {'action': 'remove', 'path': 'decisions/tagline'},
            {'action': 'add', 'title': 'Calm tone', 'folder': 'preferences'},
            {'action': 'summary', 'text': 'A bakery site.'},
        ], author='tidy')
        self.assertEqual(self._titles(), ['Brand colours', 'Calm tone'])

        project_memory.undo_change(change)

        self.assertEqual(sorted(self._titles()), ['Colours', 'Tagline'])
        self.assertEqual(self._entry('Colours').body, 'Navy and gold')
        self.assertEqual(self._entry('Colours').path, 'decisions/colours')
        self.assertEqual(self._entry('Tagline').body, 'Bread worth waking up for')
        doc = ProjectMemoryDocument.objects.get(user=self.user, project_id=self.project.id)
        self.assertEqual(doc.summary, '')
        change.refresh_from_db()
        self.assertIsNotNone(change.undone_at)
        with self.assertRaises(ValueError):
            project_memory.undo_change(change)

    def test_undo_of_a_change_from_before_titles(self):
        self._remember('Colours are navy and gold')
        old = ProjectMemoryChange.objects.create(
            user=self.user, project_id=self.project.id, author='auto',
            lines=[{'op': 'add', 'section': 'Decisions', 'text': 'Colours are navy and gold'},
                   {'op': 'remove', 'section': 'Decisions', 'text': 'Opens at 7am'}],
        )
        project_memory.undo_change(old)
        self.assertEqual(self._titles(), ['Opens at 7am'])


class MemoryApiTests(_MemoryTestCase):
    def setUp(self):
        super().setUp()
        token = Token.objects.create(user=self.user)
        self.auth = {'HTTP_AUTHORIZATION': f'Token {token.key}'}
        self.query = f'?project_id={self.project.id}'

    def _send(self, method, url, data=None):
        return getattr(self.client, method)(
            url, data or {}, content_type='application/json', **self.auth,
        )

    def test_the_user_adds_edits_removes_and_undoes_memories(self):
        viewed = self.client.get(reverse('project_memory') + self.query, **self.auth).json()
        self.assertEqual(viewed['version'], 0)
        self.assertEqual([f['label'] for f in viewed['folders']],
                         ['About the app', 'Decisions', "How it's built", 'How you like to work'])

        added = self._send('post', reverse('project_memory_entries'), {
            'project_id': self.project.id, 'folder': 'app',
            'title': 'Audience', 'body': 'Local families',
        })
        self.assertEqual(added.status_code, 200)
        entry = added.json()['folders'][0]['entries'][0]
        self.assertEqual((entry['path'], entry['kept'], entry['body']), ('app/audience', True, 'Local families'))

        edited = self._send('patch', reverse('project_memory_entry', args=[entry['id']]),
                            {'body': 'Local families and students'})
        self.assertEqual(edited.json()['folders'][0]['entries'][0]['body'], 'Local families and students')

        summary = self._send('put', reverse('project_memory_summary'),
                             {'project_id': self.project.id, 'summary': 'A bakery site.'})
        self.assertEqual(summary.json()['summary'], 'A bakery site.')
        too_long = self._send('put', reverse('project_memory_summary'),
                              {'project_id': self.project.id, 'summary': 'x' * 5000})
        self.assertEqual(too_long.status_code, 400)

        removed = self._send('delete', reverse('project_memory_entry', args=[entry['id']]))
        self.assertEqual(removed.json()['folders'][0]['entries'], [])
        removal = removed.json()['changes'][0]
        self.assertEqual(removal['lines'][0]['op'], 'remove')

        undone = self._send('post', reverse('project_memory_undo', args=[removal['id']]))
        self.assertEqual(undone.json()['folders'][0]['entries'][0]['title'], 'Audience')
        self.assertEqual(undone.json()['version'], 5)

    def test_another_users_memory_is_out_of_reach(self):
        from django.contrib.auth.models import User
        other = User.objects.create_user(username='other', password='pw123456')
        theirs = ProjectMemoryEntry.objects.create(
            user=other, project_id=self.project.id, folder='app', slug='x', title='X',
        )
        self.assertEqual(
            self._send('patch', reverse('project_memory_entry', args=[theirs.id]), {'body': 'y'}).status_code,
            404,
        )
        self.assertEqual(self._send('post', reverse('project_memory_entries'), {
            'project_id': 999999, 'title': 'Nope',
        }).status_code, 404)

    def test_the_older_memory_view_still_edits_it_as_a_document(self):
        url = reverse('project_memory') + self.query
        viewed = self.client.get(url, **self.auth).json()
        self.assertIn('## About the app', viewed['content'])
        content = viewed['content'].replace('## Decisions', '## Decisions\n- Audience is local families')
        saved = self._send('put', url, {'content': content, 'version': 0})
        self.assertEqual(saved.status_code, 200)
        self.assertIn('- Audience is local families', saved.json()['content'])
        self.assertTrue(self._entry('Audience is local families').kept)
        # An edit of an older copy is merged into the memory as it is now.
        stale = self._send('put', url, {
            'content': viewed['content'].replace('## Decisions', '## Decisions\n- Opens at 7am'),
            'version': 0, 'base_content': viewed['content'],
        })
        self.assertIn('Audience is local families', stale.json()['content'])
        self.assertIn('Opens at 7am', stale.json()['content'])
        # Without the copy it started from, it is refused.
        refused = self._send('put', url, {'content': '## Decisions\n- Something else', 'version': 0})
        self.assertEqual(refused.status_code, 409)
        # A removed line removes its memory.
        kept_content = stale.json()['content'].replace('- Opens at 7am\n', '')
        trimmed = self._send('put', url, {'content': kept_content, 'version': stale.json()['version']})
        self.assertNotIn('Opens at 7am', trimmed.json()['content'])


class MigrationTests(TestCase):
    def test_the_old_document_becomes_titled_memories(self):
        from django.contrib.auth.models import User

        user = User.objects.create_user(username='migrated', password='pw123456')
        long_line = ('The menu page lists every dish from the PDF, grouped by course, with prices '
                     'and allergens shown under each dish name')
        ProjectMemoryDocument.objects.create(user=user, project_id=7, content=(
            "## About the app\n- A bakery in Grand Rapids\n\n"
            "## Decisions\n- Colours are navy and coral\n- colours are navy and coral.\n\n"
            f"## How it's built\n- {long_line}\n\n"
            "## How the user likes to work\n- Prefers a calm tone\n"
        ))
        ProjectMemoryChange.objects.create(user=user, project_id=7, author='user', lines=[
            {'op': 'add', 'section': 'Decisions', 'text': 'Colours are navy and coral'},
        ])
        ProjectMemoryChange.objects.create(user=user, project_id=7, author='auto', lines=[
            {'op': 'add', 'section': 'About the app', 'text': 'A bakery in Grand Rapids'},
        ])

        migration = importlib.import_module(
            'apps.Imagi.Build.migrations.0032_project_memory_entries'
        )
        migration.move_document_into_entries(django_apps, None)

        entries = {e.path: e for e in ProjectMemoryEntry.objects.filter(user=user, project_id=7)}
        self.assertEqual(sorted(entries), [
            'app/a-bakery-in-grand-rapids',
            'build/the-menu-page-lists-every-dish-from-the-pdf',
            'decisions/colours-are-navy-and-coral',
            'preferences/prefers-a-calm-tone',
        ])
        self.assertTrue(entries['decisions/colours-are-navy-and-coral'].kept)
        self.assertFalse(entries['app/a-bakery-in-grand-rapids'].kept)
        self.assertEqual(entries['build/the-menu-page-lists-every-dish-from-the-pdf'].body, long_line)
