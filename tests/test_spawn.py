"""The director spawns a specialist for a task: the team starts with none, `tunedteam add` takes the task and the
model and keeps to the limit.   python3 -m unittest discover tests"""
import contextlib, importlib.machinery, importlib.util, io, os, shlex, shutil, sys, tempfile, unittest
from unittest import mock

BIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'bin', 'tunedteam')


def load():
    loader = importlib.machinery.SourceFileLoader('tunedteam', BIN)
    tt = importlib.util.module_from_spec(importlib.util.spec_from_loader('tunedteam', loader))
    loader.exec_module(tt)
    return tt


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.tt = load()
        self.tt.HOME = self.tmp
        self.cfg = {'cwd': self.tmp, 'specialists': 0, 'max_specialists': 2, 'model': 'opus', 'control': 'owner',
                    'speak': 'off', 'max_model': 'opus'}
        self.save()
        self.open = []
        self.commands = []
        for name, value in (('team_name', lambda *a: 't'), ('numbers', lambda team, role: list(self.open)),
                            ('tmux', self.tmux)):
            p = mock.patch.object(self.tt, name, value)
            p.start()
            self.addCleanup(p.stop)

    def save(self):
        self.tt.write_json(os.path.join(self.tt.state_dir('t'), 'config.json'), self.cfg)

    def tmux(self, *args):
        self.commands.append(args)
        return mock.Mock(returncode=0, stdout='', stderr='')

    def add(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.tt.add(list(args))
        return out.getvalue()

    def claude(self):
        """The argv of the claude the last window started."""
        return shlex.split(self.commands[-1][-1])


class AddTest(Base):
    def test_the_task_is_the_first_message(self):
        self.assertIn('Opened specialist-1', self.add('fix the', 'cart total'))
        self.assertEqual(self.claude()[-2], '--')  # --add-dir takes several values and would eat the task
        self.assertEqual(self.claude()[-1], 'Task from the director: fix the cart total')

    def test_the_task_survives_connected_repos(self):
        self.cfg['repos'] = ['/r/api']
        self.save()
        self.add('-v flag does nothing')
        self.assertEqual(self.claude()[-2:], ['--', 'Task from the director: -v flag does nothing'])

    def test_without_a_task_the_window_waits(self):
        self.add()
        self.assertNotIn('--', self.claude())

    def test_the_model_for_the_task(self):
        self.add('--model', 'sonnet', 'update the changelog')
        cmd = self.claude()
        self.assertEqual(cmd[cmd.index('--model') + 1], 'sonnet')
        self.assertEqual(self.tt.window_model('t', 'specialist-1', self.cfg), 'sonnet')

    def test_the_limit(self):
        self.open = [1, 2]
        with self.assertRaisesRegex(SystemExit, 'limit is 2'):
            self.add('one more')
        self.assertEqual(self.commands, [])

    def test_above_the_highest_model(self):
        with self.assertRaisesRegex(SystemExit, 'Fable'):
            self.add('--model', 'fable', 'design it')
        self.assertEqual(self.commands, [])

    def test_the_director_always_picks_the_model(self):
        self.cfg['pick_models'] = False  # an answer of the first version of this start: no longer a choice
        self.save()
        self.add('--model', 'sonnet', 'x')
        self.assertEqual(self.tt.window_model('t', 'specialist-1', self.cfg), 'sonnet')

    def test_wrong_arguments(self):
        for args in (['--model'], ['--model', 'gpt', 'x'], ['--skill', 'x']):
            with self.assertRaisesRegex(SystemExit, 'Usage'):
                self.add(*args)


class AccountBase(Base):
    """An account with plugins (one director-only), synced plugins and skills, and MCP servers."""
    def setUp(self):
        super().setUp()
        self.tt.CLAUDE_DIR = os.path.join(self.tmp, '.claude')
        skills = os.path.join(self.tmp, 'cache', 'superpowers', 'skills')
        os.makedirs(os.path.join(skills, 'brainstorming'))
        os.makedirs(os.path.join(self.tmp, 'cache', 'vercel', 'skills', 'deploy'))
        os.makedirs(os.path.join(self.tt.CLAUDE_DIR, 'plugins'))
        self.tt.write_json(os.path.join(self.tt.CLAUDE_DIR, 'plugins', 'installed_plugins.json'), {'plugins': {
            'superpowers@market': [{'installPath': os.path.join(self.tmp, 'cache', 'superpowers')}],
            'vercel@market': [{'installPath': os.path.join(self.tmp, 'cache', 'vercel')}],
            'off@market': [{'installPath': os.path.join(self.tmp, 'cache', 'off')}]}})
        self.tt.write_json(os.path.join(self.tt.CLAUDE_DIR, 'settings.json'), {'enabledPlugins': {
            'superpowers@market': True, 'vercel@market': True, 'off@market': False}})
        # Synced from the claude.ai account: a plugin (two generations of one folder) and loose skills.
        for gen in ('abc', 'abc~g2'):
            folder = os.path.join(self.tt.CLAUDE_DIR, 'plugins', 'synced', 'bucket', gen)
            os.makedirs(os.path.join(folder, 'skills', 'ux-copy'))
            self.write(os.path.join(folder, '.claude-plugin', 'plugin.json'), {'name': 'design'})
        for skill in ('synced/bucket/docx', 'synced/bucket/pdf', 'tuned-board'):
            self.write(os.path.join(self.tt.CLAUDE_DIR, 'skills', skill, 'SKILL.md'), {})
        self.write(os.path.join(self.tt.CLAUDE_DIR, 'mcp-needs-auth-cache.json'), {'claude.ai Slack': {}, 'plugin:x:y': {}})
        self.tt.write_json(os.path.join(self.tmp, '.claude.json'), {
            'claudeAiMcpEverConnected': ['claude.ai Figma', 'claude.ai Supabase'], 'mcpServers': {'docker': {}},
            'projects': {self.tmp: {'mcpServers': {'local': {}}}}})
        self.tt.write_json(os.path.join(self.tmp, '.mcp.json'), {'mcpServers': {'supabase': {}}})

    def write(self, path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.tt.write_json(path, data)

    def settings(self, name='specialist-1'):
        return self.tt.read_json(self.tt.settings_file('t', name, self.cfg), {})

    def env(self):
        cmd = self.claude()
        return cmd[:cmd.index('claude')]


class PluginsTest(AccountBase):
    """A specialist gets only the plugins, skills and MCP servers its task needs: none unless the director gives them."""
    def test_the_catalog_is_what_is_installed_and_on_plus_what_claude_ai_syncs(self):
        self.assertEqual(self.tt.plugin_catalog(), {
            'design@synced': ['ux-copy'], 'superpowers@market': ['brainstorming'], 'vercel@market': ['deploy']})
        self.assertEqual(self.tt.loose_skills(), {'docx': 'claude.ai', 'pdf': 'claude.ai', 'tuned-board': 'own'})
        self.assertEqual(self.tt.mcp_catalog(self.cfg), {
            'claude.ai Figma': 'claude.ai', 'claude.ai Slack': 'claude.ai', 'claude.ai Supabase': 'claude.ai',
            'docker': 'user', 'local': 'project', 'supabase': 'project'})

    def test_given_nothing_the_specialist_gets_nothing_extra(self):
        out = self.add('fix it')
        self.assertIn('with nothing extra', out)
        s = self.settings()
        self.assertEqual(s['enabledPlugins'], {'design@synced': False, 'superpowers@market': False, 'vercel@market': False})
        self.assertEqual(s['skillOverrides'], {'anthropic-skills:docx': 'off', 'docx': 'off', 'anthropic-skills:pdf': 'off',
                                               'pdf': 'off', 'tuned-board': 'off'})
        self.assertEqual(sorted(d['serverName'] for d in s['deniedMcpServers']),
                         ['claude.ai Figma', 'claude.ai Slack', 'claude.ai Supabase', 'docker', 'local', 'supabase'])
        self.assertIn('ENABLE_CLAUDEAI_MCP_SERVERS=false', self.env())

    def test_a_project_skill_of_the_same_name_stays(self):
        self.write(os.path.join(self.tmp, '.claude', 'skills', 'pdf', 'SKILL.md'), {})
        self.add('x')
        self.assertNotIn('pdf', self.settings()['skillOverrides'])
        self.assertIn('anthropic-skills:pdf', self.settings()['skillOverrides'])

    def test_a_chosen_kit(self):
        out = self.add('--plugins', 'superpowers,docx', '--mcp', 'supabase', 'fix it')
        self.assertIn('plugins: superpowers; skills: docx; MCP: supabase', out)
        s = self.settings()
        self.assertEqual(s['enabledPlugins'], {'design@synced': False, 'superpowers@market': True, 'vercel@market': False})
        self.assertEqual(s['skillOverrides'], {'anthropic-skills:pdf': 'off', 'pdf': 'off', 'tuned-board': 'off'})
        self.assertNotIn({'serverName': 'supabase'}, s['deniedMcpServers'])
        self.assertIn({'serverName': 'claude.ai Supabase'}, s['deniedMcpServers'])  # the exact name wins

    def test_a_single_skill_of_a_plugin_comes_as_a_copy_with_only_it(self):
        os.makedirs(os.path.join(self.tmp, 'cache', 'superpowers', 'skills', 'writing-plans'))
        os.makedirs(os.path.join(self.tmp, 'cache', 'superpowers', 'hooks'))
        out = self.add('--plugins', 'superpowers:brainstorming', 'x')
        self.assertIn('plugins: superpowers:brainstorming', out)
        self.assertFalse(self.settings()['enabledPlugins']['superpowers@market'])
        cmd = self.claude()
        folder = cmd[cmd.index('--plugin-dir') + 1]
        self.assertEqual(os.listdir(os.path.join(folder, 'skills')), ['brainstorming'])
        self.assertTrue(os.path.islink(os.path.join(folder, 'hooks')))

    def test_vercel_is_the_directors_only(self):
        with self.assertRaisesRegex(SystemExit, "vercel is the director's only"):
            self.add('--plugins', 'vercel', 'x')
        with self.assertRaisesRegex(SystemExit, "vercel is the director's only"):
            self.add('--plugins', 'deploy', 'x')
        self.assertEqual(self.commands, [])
        self.add('--plugins', 'all', 'x')
        self.assertFalse(self.settings()['enabledPlugins']['vercel@market'])

    def test_a_claude_ai_connector_keeps_connectors_on(self):
        self.add('--mcp', 'Figma', 'x')
        self.assertNotIn({'serverName': 'claude.ai Figma'}, self.settings()['deniedMcpServers'])
        self.assertIn({'serverName': 'claude.ai Slack'}, self.settings()['deniedMcpServers'])
        self.assertNotIn('ENABLE_CLAUDEAI_MCP_SERVERS=false', self.env())

    def test_all(self):
        self.add('--plugins', 'all', '--mcp', 'all', 'x')
        s = self.settings()
        self.assertEqual(s['enabledPlugins'], {'design@synced': True, 'superpowers@market': True, 'vercel@market': False})
        self.assertEqual(s['skillOverrides'], {})
        self.assertNotIn('deniedMcpServers', s)

    def test_the_kit_survives_a_restart_and_ends_with_done(self):
        self.add('--plugins', 'superpowers', 'x')
        self.assertTrue(self.settings()['enabledPlugins']['superpowers@market'])
        self.tt.set_window_kit('t', 'specialist-1', None)
        self.assertFalse(self.settings()['enabledPlugins']['superpowers@market'])

    def test_a_kit_of_0_2_49_was_only_plugins(self):
        self.tt.write_json(os.path.join(self.tt.state_dir('t'), 'plugins.json'), {'specialist-1': ['superpowers@market']})
        self.assertTrue(self.settings()['enabledPlugins']['superpowers@market'])
        self.assertIn('tuned-board', self.settings()['skillOverrides'])

    def test_the_director_gets_vercel_and_the_projects_mcp(self):
        s = self.settings('director')
        self.assertEqual(s['enabledPlugins'], {'design@synced': False, 'superpowers@market': False, 'vercel@market': True})
        self.assertEqual(sorted(d['serverName'] for d in s['deniedMcpServers']),
                         ['claude.ai Figma', 'claude.ai Slack', 'claude.ai Supabase'])

    def test_unknown_names(self):
        with self.assertRaisesRegex(SystemExit, 'No plugin or skill "nope"'):
            self.add('--plugins', 'nope', 'x')
        with self.assertRaisesRegex(SystemExit, 'No MCP server "nope"'):
            self.add('--mcp', 'nope', 'x')
        self.assertEqual(self.commands, [])

    def test_the_skills_command_lists_them(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.tt.skills_cmd()
        for text in ('superpowers: brainstorming', 'design: ux-copy', 'vercel (director only): deploy',
                     'skills from claude.ai: docx, pdf', 'your own skills: tuned-board', 'Figma'):
            self.assertIn(text, out.getvalue())
        self.assertNotIn('off@', out.getvalue())


class KitTest(AccountBase):
    """`tunedteam kit` changes a running window's kit and restarts it on the same conversation."""
    def setUp(self):
        super().setUp()
        p = mock.patch.object(self.tt, 'windows', lambda team: [(0, 'director', 1), (1, 'specialist-1', 2)])
        p.start()
        self.addCleanup(p.stop)
        for name in ('live_subagents',):
            p = mock.patch.object(self.tt, name, lambda *a: [])
            p.start()
            self.addCleanup(p.stop)

    def kit(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.tt.kit_cmd(list(args))
        return out.getvalue()

    def respawned(self):
        """The claude argv of the last respawn-pane."""
        shell = self.commands[-1][-1]
        return shlex.split(shlex.split(shell.split('; ', 1)[1])[-1])

    def test_adds_to_the_kit_and_resumes_the_conversation(self):
        self.add('--plugins', 'superpowers', 'x')
        with mock.patch.dict(os.environ, {'TUNED_TEAM': 't'}):
            self.tt.remember_session('specialist-1', 'sid-1')
        out = self.kit('specialist-1', '--mcp', 'supabase')
        self.assertIn('on the same conversation', out)
        self.assertEqual(self.tt.window_kit('t', 'specialist-1')['plugins'], ['superpowers@market'])
        self.assertEqual(self.tt.window_kit('t', 'specialist-1')['mcp'], ['supabase'])
        cmd = self.respawned()
        self.assertEqual(cmd[cmd.index('--resume') + 1], 'sid-1')
        self.assertIn('your kit changed', cmd[-1])

    def test_only_replaces_it(self):
        self.add('--plugins', 'superpowers', 'x')
        self.kit('specialist-1', '--only', '--plugins', 'docx')
        self.assertEqual(self.tt.window_kit('t', 'specialist-1')['plugins'], [])
        self.assertEqual(self.tt.window_kit('t', 'specialist-1')['skills'], ['docx'])

    def test_without_a_known_session_a_fresh_start(self):
        self.add('x')
        self.assertIn('with a fresh context', self.kit('specialist-1', '--plugins', 'docx'))
        self.assertNotIn('--resume', self.respawned())

    def test_the_director_widens_its_own(self):
        self.kit('director', '--plugins', 'superpowers')
        kit = self.tt.window_kit('t', 'director')
        self.assertEqual(kit['plugins'], ['vercel@market', 'superpowers@market'])

    def test_lists_every_window(self):
        self.add('--plugins', 'superpowers', 'x')
        out = self.kit()
        self.assertIn('director: plugins: vercel; MCP: docker, local, supabase', out)
        self.assertIn('specialist-1: plugins: superpowers', out)

class RolesTest(Base):
    def prompt(self, name, **cfg):
        with open(self.tt.prompt_file('t', name, dict(self.cfg, **cfg))) as f:
            return f.read()

    def test_a_specialist_asks_the_director_before_it_merges(self):
        text = self.prompt('specialist-1')
        self.assertIn('ready to merge', text)
        self.assertIn('wait for the director', text)

    def test_the_director_lets_one_merge_at_a_time(self):
        text = self.prompt('director')
        self.assertIn('one at a time', text)
        self.assertIn('merged', text)

    def test_release_only_when_the_owner_says_so_whatever_an_old_config_says(self):
        for control in ('owner', 'team'):
            text = self.prompt('director', control=control)
            self.assertIn('THE OWNER DECIDES', text)
            self.assertNotIn('THE TEAM DECIDES', text)
            self.assertIn('release only when the owner says', text)


class ModelLimitTest(Base):
    def test_model_command_keeps_to_the_highest_model(self):
        with self.assertRaisesRegex(SystemExit, 'Fable'):
            self.tt.model_cmd(['specialist-1', 'fable'])


class PromptTest(Base):
    def prompt(self, name):
        with open(self.tt.prompt_file('t', name, self.cfg)) as f:
            return f.read()

    def test_a_director_with_nobody_yet(self):
        self.assertIn('No specialists are open', self.prompt('director'))
        self.assertIn('up to 2', self.tt.first_message('director', self.cfg))

    def test_fable_only_when_it_is_the_highest_model(self):
        self.assertNotIn('Fable (the largest model) is', self.prompt('director'))
        self.cfg.update(max_model='fable', fable='auto')
        self.assertIn('Fable (the largest model) is AUTOMATIC', self.prompt('director'))


class InterruptTest(unittest.TestCase):
    def test_ctrl_c_in_the_wizard_ends_quietly(self):
        tt = load()
        with mock.patch.object(tt, 'start', side_effect=KeyboardInterrupt), \
                mock.patch.object(sys, 'argv', ['tunedteam']), \
                contextlib.redirect_stdout(io.StringIO()) as out, \
                self.assertRaises(SystemExit) as raised:
            tt.main()
        self.assertEqual(raised.exception.code, 130)
        self.assertIn('Nothing started', out.getvalue())


class ListStyleTest(unittest.TestCase):
    """A pick list looks like Claude Code's own: a ❯ on the row, numbered options, a dim line with the keys."""
    def setUp(self):
        self.tt = load()
        self.ansi = self.tt.ANSI

    def row(self, i, width=80, mark=lambda k: ''):
        options = [('a', 'Opus'), ('b', 'Sonnet'), ('c', 'Fable')]
        return self.ansi.sub('', self.tt.row_view(options, i, width, mark))

    def test_the_answers_stand_side_by_side_with_a_caret(self):
        self.assertEqual(self.row(1), '    Opus   ❯ Sonnet     Fable')

    def test_ticks_stand_before_the_labels(self):
        self.assertEqual(self.row(0, mark=lambda k: '[x] '), '  ❯ [x] Opus     [x] Sonnet     [x] Fable')

    def test_a_narrow_line_scrolls_to_the_chosen_answer(self):
        self.assertEqual(self.row(2, width=20), '‹ ❯ Fable')
        self.assertEqual(self.row(0, width=20), '  ❯ Opus ›')

    def test_a_long_label_is_cut(self):
        row = self.ansi.sub('', self.tt.row_view([('a', 'x' * 100)], 0, 30))
        self.assertTrue(row.endswith('…'))
        self.assertLessEqual(len(row), 30)

    def test_the_keys_line(self):
        self.assertIn('Esc', self.ansi.sub('', self.tt.KEYS))
        self.assertIn('←/→', self.ansi.sub('', self.tt.KEYS))

    def test_a_bare_esc_cancels_and_a_digit_moves_the_caret(self):
        self.assertEqual(self.tt.next_key(b'\x1b', lambda: False, lambda n: b''), 'back')
        self.assertEqual(self.tt.next_key(b'\x1b', lambda: True, lambda n: b'[B'), 'down')
        self.assertEqual(self.tt.next_key(b'2', lambda: False, lambda n: b''), 'digit:2')
        self.assertEqual(self.tt.next_key(b'\r', lambda: False, lambda n: b''), 'enter')
        self.assertEqual(self.tt.next_key(b'\x03', lambda: False, lambda n: b''), 'cancel')

    def test_left_and_right_arrows(self):
        self.assertEqual(self.tt.next_key(b'\x1b', lambda: True, lambda n: b'[D'), 'left')
        self.assertEqual(self.tt.next_key(b'\x1b', lambda: True, lambda n: b'[C'), 'right')
        self.assertEqual(self.tt.next_key(b'\x1b', lambda: True, lambda n: b'OA'), 'up')  # application cursor mode
        self.assertEqual(self.tt.next_key(b'\x1b', lambda: True, lambda n: b'OD'), 'left')


class AskTest(unittest.TestCase):
    def setUp(self):
        self.tt = load()

    def limit(self, lines, last=None):
        with mock.patch.object(sys, 'stdin', io.StringIO(lines)), contextlib.redirect_stdout(io.StringIO()):
            return self.tt.ask_limit(last or {})

    def test_six_by_default_then_the_last_answer(self):
        self.assertEqual(self.limit('\n'), 6)
        self.assertEqual(self.limit('\n', {'max_specialists': 3}), 3)

    def test_a_typed_number(self):
        self.assertEqual(self.limit('9\n'), 9)

    def test_an_unknown_answer_keeps_the_default(self):
        self.assertEqual(self.limit('many\n'), 6)


class ShellTabTest(unittest.TestCase):
    def test_a_shell_tab_closes_on_exit_even_after_a_failed_command(self):
        tt = load()
        with mock.patch.object(tt, 'tmux') as tmux:
            tt.shell_tab('t', 'shell', '/x')
        self.assertIn(mock.call('set-option', '-w', '-t', '=t:=shell', 'remain-on-exit', 'off'), tmux.call_args_list)


class BackTest(unittest.TestCase):
    """Esc goes back a question instead of ending the start."""
    def setUp(self):
        self.tt = load()
        self.log = []

    def step(self, name, asks=True, esc=0, sub=False):
        """A step that answers one line; Esc in it the first `esc` times (after its first question when sub)."""
        left = [esc]
        def run():
            self.log.append(name)
            if sub:
                self.tt.ASKED += 1
                self.tt.answered(name, 'first')
            if left[0]:
                left[0] -= 1
                raise self.tt.Back
            self.tt.ASKED += asks
            self.tt.answered(name, 'ok')
        return run

    def steps(self, *steps, pick=0):
        """Run the steps; Esc's review picks the answer number `pick` (None: back to the open question)."""
        out = io.StringIO()
        with mock.patch.object(sys, 'stdout', out), mock.patch.object(self.tt, 'review', return_value=pick) as review:
            self.tt.ask_steps(list(steps))
        self.review = review
        return out.getvalue()

    def test_esc_changes_an_earlier_answer_and_keeps_the_others(self):
        self.steps(self.step('a'), self.step('b'), self.step('c', esc=1), pick=0)
        self.assertEqual(self.log, ['a', 'b', 'c', 'a', 'c'])  # b keeps its answer, c is asked again
        self.assertEqual(self.tt.LINES[-3:], [' \033[32m✓\033[0m  a: \033[1mok\033[0m',
                                              ' \033[32m✓\033[0m  b: \033[1mok\033[0m',
                                              ' \033[32m✓\033[0m  c: \033[1mok\033[0m'])

    def test_a_second_esc_returns_to_the_open_question(self):
        self.steps(self.step('a'), self.step('b', esc=1), pick=None)
        self.assertEqual(self.log, ['a', 'b', 'b'])

    def test_the_review_lists_only_steps_that_asked(self):
        self.steps(self.step('a'), self.step('one account', asks=False), self.step('b', esc=1), pick=0)
        self.assertEqual(len(self.review.call_args[0][1]), 1)
        self.assertEqual(self.log, ['a', 'one account', 'b', 'a', 'one account', 'b'])

    def test_a_step_marked_again_runs_again(self):
        full = self.step('full', asks=False)
        full.again = True
        self.steps(self.step('db'), full, self.step('speak'), self.step('skin', esc=1), pick=0)
        self.assertEqual(self.log, ['db', 'full', 'speak', 'skin', 'db', 'full', 'skin'])

    def test_esc_in_a_later_question_asks_the_step_again(self):
        self.steps(self.step('a'), self.step('repos', esc=1, sub=True))
        self.assertEqual(self.log, ['a', 'repos', 'repos'])

    def test_esc_in_the_first_question_cancels(self):
        with self.assertRaises(KeyboardInterrupt):
            self.steps(self.step('a', esc=1))


class FoldTest(unittest.TestCase):
    """The full rights warning folds into one line once answered."""
    def setUp(self):
        self.tt = load()

    def run_(self, fn, lines, tty=True):
        out = io.StringIO()
        out.isatty = lambda: tty
        with mock.patch.object(sys, 'stdin', io.StringIO(lines)), mock.patch.object(sys, 'stdout', out):
            result = fn()
        return result, out.getvalue()

    def test_the_full_rights_warning_folds_into_the_answer(self):
        ok, out = self.run_(lambda: self.tt.confirm_full(['writes', 'migrations']), 'y\n')
        self.assertTrue(ok)
        self.assertIn('\033[5A\033[J', out)
        self.assertIn('Run alone: ', out.split('\033[J')[-1])

    def test_a_no_keeps_ask(self):
        ok, out = self.run_(lambda: self.tt.confirm_full(['writes']), 'n\n')
        self.assertFalse(ok)
        self.assertIn('ask you each time', out.split('\033[J')[-1])

    def test_db_kinds_without_a_terminal(self):
        pick = lambda line: self.run_(lambda: self.tt.select_db([]), line, tty=False)[0]
        self.assertEqual(pick('1\n'), [])
        self.assertEqual(pick('2\n'), ['writes', 'migrations', 'deletes', 'deploys'])
        self.assertEqual(pick('deploys, writes\n'), ['writes', 'deploys'])


if __name__ == '__main__':
    unittest.main()
