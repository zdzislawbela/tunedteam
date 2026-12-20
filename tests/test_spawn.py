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


class PluginsTest(Base):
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
            'superpowers@market': True, 'vercel@market': True, 'off@market': False, 'design@synced': True}})

    def enabled(self, name='specialist-1'):
        path = self.tt.settings_file('t', name, self.cfg)
        return self.tt.read_json(path, {}).get('enabledPlugins')

    def test_the_catalog_is_what_is_installed_and_on(self):
        self.assertEqual(self.tt.plugin_catalog(), {
            'superpowers@market': ['brainstorming'], 'vercel@market': ['deploy'], 'design@synced': []})

    def test_every_plugin_stays_on_by_default(self):
        self.assertIsNone(self.enabled())

    def test_a_chosen_set_turns_the_others_off(self):
        self.add('--plugins', 'superpowers', 'fix it')
        self.assertEqual(self.enabled(), {'superpowers@market': True, 'vercel@market': False, 'design@synced': False})

    def test_the_set_survives_a_restart_and_ends_with_done(self):
        self.add('--plugins', 'vercel', 'x')
        self.assertFalse(self.enabled()['superpowers@market'])
        self.tt.set_window_plugins('t', 'specialist-1', None)
        self.assertIsNone(self.enabled())

    def test_the_director_keeps_every_plugin(self):
        self.add('--plugins', 'vercel', 'x')
        self.assertIsNone(self.enabled('director'))

    def test_an_unknown_plugin(self):
        with self.assertRaisesRegex(SystemExit, 'No plugin "nope"'):
            self.add('--plugins', 'nope', 'x')
        self.assertEqual(self.commands, [])

    def test_the_skills_command_lists_them(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.tt.skills_cmd()
        self.assertIn('superpowers', out.getvalue())
        self.assertIn('brainstorming', out.getvalue())
        self.assertNotIn('off@', out.getvalue())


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

    def view(self, i, numbered=True, mark=lambda k: ''):
        options = [('a', 'Opus'), ('b', 'Sonnet')]
        lines, _ = self.tt.list_view(options, i, 0, mark, numbered=numbered)
        return [self.ansi.sub('', l) for l in lines]

    def test_the_row_has_a_caret_and_a_number(self):
        self.assertEqual(self.view(1), ['    1. Opus', '  ❯ 2. Sonnet'])

    def test_a_tick_list_stays_unnumbered(self):
        self.assertEqual(self.view(0, numbered=False, mark=lambda k: '[x] '), ['  ❯ [x] Opus', '    [x] Sonnet'])

    def test_the_keys_line(self):
        self.assertIn('Esc', self.ansi.sub('', self.tt.KEYS))
        self.assertIn('↑/↓', self.ansi.sub('', self.tt.KEYS))

    def test_a_bare_esc_cancels_and_a_digit_moves_the_caret(self):
        self.assertEqual(self.tt.next_key(b'\x1b', lambda: False, lambda n: b''), 'cancel')
        self.assertEqual(self.tt.next_key(b'\x1b', lambda: True, lambda n: b'[B'), 'down')
        self.assertEqual(self.tt.next_key(b'2', lambda: False, lambda n: b''), 'digit:2')
        self.assertEqual(self.tt.next_key(b'\r', lambda: False, lambda n: b''), 'enter')
        self.assertEqual(self.tt.next_key(b'\x03', lambda: False, lambda n: b''), 'cancel')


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

    def test_asks_again(self):
        self.assertEqual(self.limit('0\nmany\n2\n'), 2)


class FoldTest(unittest.TestCase):
    """The start's questions fold into one line once answered, also the two that are not pick lists."""
    def setUp(self):
        self.tt = load()

    def run_(self, fn, lines, tty=True):
        out = io.StringIO()
        out.isatty = lambda: tty
        with mock.patch.object(sys, 'stdin', io.StringIO(lines)), mock.patch.object(sys, 'stdout', out):
            result = fn()
        return result, out.getvalue()

    def test_the_number_question_folds(self):
        n, out = self.run_(lambda: self.tt.ask_limit({}), '\n')
        self.assertEqual(n, 6)
        self.assertIn('\033[4A\033[J', out)  # blank, title, hint and the typed line

    def test_every_wrong_answer_is_one_line_more_to_fold(self):
        _, out = self.run_(lambda: self.tt.ask_limit({}), 'x\n0\n3\n')
        self.assertIn('\033[6A\033[J', out)

    def test_no_folding_without_a_terminal(self):
        _, out = self.run_(lambda: self.tt.ask_limit({}), '\n', tty=False)
        self.assertNotIn('\033[4A', out)

    def test_the_full_rights_warning_folds_into_the_answer(self):
        ok, out = self.run_(self.tt.confirm_full, 'y\n')
        self.assertTrue(ok)
        self.assertIn('\033[6A\033[J', out)
        self.assertIn('Full rights: ', out.split('\033[J')[-1])

    def test_a_no_keeps_ask(self):
        ok, out = self.run_(self.tt.confirm_full, 'n\n')
        self.assertFalse(ok)
        self.assertIn('ask you each time', out.split('\033[J')[-1])


if __name__ == '__main__':
    unittest.main()
