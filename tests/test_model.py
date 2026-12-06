"""`tunedteam model team opus|sonnet`: the team's model changes for a running team; free specialists restart on it,
busy ones keep theirs until their `tunedteam done`. The director's prompt carries the per-task model pick.
python3 -m unittest discover tests"""
import contextlib, importlib.machinery, importlib.util, io, json, os, shutil, tempfile, unittest
from unittest import mock

os.environ['TUNED_TMUX_SOCKET'] = 'tunedteam-test'  # never the owner's -L tuned server
BIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'bin', 'tunedteam')


def load():
    loader = importlib.machinery.SourceFileLoader('tunedteam', BIN)
    tt = importlib.util.module_from_spec(importlib.util.spec_from_loader('tunedteam', loader))
    loader.exec_module(tt)
    return tt


def row(name, state):
    return ('1', name, '', '–', '–', state, '', '', 'Opus', '')


class TeamModelTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.tt = load()
        self.tt.HOME = self.tmp
        self.tt.WINDOWS = os.path.join(self.tmp, '.tunedteam', 'windows.json')
        self.tt.write_json(self.path('config.json'), {'model': 'opus', 'cwd': self.tmp})
        self.rows = [row('director', 'this window'), row('specialist-1', 'free'), row('specialist-2', 'working'),
                     row('specialist-3', 'task open'), row('specialist-4', 'free'), row('specialist-5', 'starting or stopped')]
        self.restarted = []

    def path(self, f):
        return os.path.join(self.tt.state_dir('t'), f)

    def read(self, f):
        with open(self.path(f)) as fh:
            return json.load(fh)

    def model(self, *args):
        out = io.StringIO()
        with mock.patch.dict(os.environ, TUNED_TEAM='t', TUNED_NAME='director'), \
                mock.patch.object(self.tt, 'team_rows', return_value=self.rows), \
                mock.patch.object(self.tt, 'windows', return_value=[(r[0], r[1], '1') for r in self.rows]), \
                mock.patch.object(self.tt, 'restart', side_effect=self.restarted.append), \
                contextlib.redirect_stdout(out):
            self.tt.model_cmd(list(args))
        return out.getvalue()

    def test_free_restart_now_busy_switch_at_done(self):
        self.tt.write_json(self.path('models.json'), {'specialist-4': 'fable'})
        out = self.model('team', 'sonnet')
        self.assertEqual(self.read('config.json')['model'], 'sonnet')
        self.assertEqual(self.restarted, ['specialist-1', 'specialist-5'])  # never the director, a busy one or a Fable task
        self.assertEqual(self.read('models.json'), {'specialist-2': 'opus', 'specialist-3': 'opus', 'specialist-4': 'fable'})
        self.assertIn('specialist-2, specialist-3', out)
        cfg = self.tt.config('t')
        self.assertEqual(self.tt.window_model('t', 'specialist-1', cfg), 'sonnet')
        self.assertEqual(self.tt.window_model('t', 'specialist-2', cfg), 'opus')
        self.assertEqual(self.tt.window_model('t', 'director', cfg), 'opus')
        self.tt.set_window_model('t', 'specialist-2', None)  # what `tunedteam done` does
        self.assertEqual(self.tt.window_model('t', 'specialist-2', cfg), 'sonnet')

    def test_a_pin_equal_to_the_new_model_goes(self):
        self.tt.write_json(self.path('models.json'), {'specialist-2': 'sonnet'})
        self.model('team', 'sonnet')
        self.assertNotIn('specialist-2', self.read('models.json'))
        self.assertNotIn('specialist-2', self.restarted)  # busy: it already runs on sonnet

    def test_same_model_changes_nothing(self):
        self.assertIn('already', self.model('team', 'opus'))
        self.assertEqual(self.restarted, [])

    def test_bad_model(self):
        with self.assertRaises(SystemExit):
            self.model('team', 'fable')  # Fable is for one task, not the whole team
        with self.assertRaises(SystemExit):
            self.model('team')

    def test_no_args_prints_the_teams_model_first(self):
        self.tt.write_json(self.path('config.json'), {'model': 'sonnet'})
        self.assertEqual(self.model().splitlines()[0], 'team: sonnet')

    def test_director_prompt_carries_the_model_pick(self):
        cfg = dict(self.tt.config('t'), specialists=1, control='owner', speak='off')
        with mock.patch.object(self.tt, 'numbers', return_value=[1]):
            director = open(self.tt.prompt_file('t', 'director', cfg)).read()
            spec = open(self.tt.prompt_file('t', 'specialist-1', cfg)).read()
        self.assertIn('Before each task, pick its model: Sonnet for simple work', director)
        self.assertNotIn('Before each task, pick its model', spec)

    def test_sonnet_context_counts_against_its_window(self):
        self.assertEqual(self.tt.ctx_pct(300_000, 'claude-sonnet-5-5'), 30)  # 1M, like Opus
        self.assertEqual(self.tt.ctx_pct(100_000, 'claude-sonnet-4-5'), 50)  # older Sonnet: 200k
        self.tt.write_json(self.tt.WINDOWS, {'claude-sonnet-5-5': 200_000})
        self.assertEqual(self.tt.ctx_pct(60_000, 'claude-sonnet-5-5'), 30)  # Claude Code holds it at 200k: that counts


if __name__ == '__main__':
    unittest.main()
