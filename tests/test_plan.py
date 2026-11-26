"""The plan's use: the status line saves it and shows the 5-hour and weekly windows at the bottom; no window is
told to slow down. `tunedteam idle` switches test and fix.   python3 -m unittest discover tests"""
import json, os, re, shutil, subprocess, tempfile, time, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, 'bin', 'tunedteam')
ANSI = re.compile(r'\x1b\[[0-9;]*m')


class PlanTest(unittest.TestCase):
    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home)
        self.dir = os.path.join(self.home, '.tunedteam', 'teams', 't')

    def run_(self, cmd, stdin='', name='director'):
        env = dict(os.environ, HOME=self.home, TUNED_TEAM='t', TUNED_NAME=name)
        env.pop('CLAUDE_CONFIG_DIR', None)
        out = subprocess.run([BIN, *cmd], input=stdin, env=env, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    def status_line(self, five, week, resets=None, name='director'):
        resets = resets or time.time() + 3600
        return ANSI.sub('', self.run_(['statusline'], json.dumps({'cwd': self.home, 'rate_limits': {
            'five_hour': {'used_percentage': five, 'resets_at': resets},
            'seven_day': {'used_percentage': week, 'resets_at': resets}}}), name=name))

    def test_saves_the_plan(self):
        self.status_line(41.6, 12)
        with open(os.path.join(self.dir, 'plan.json')) as f:
            plan = json.load(f)
        self.assertEqual((plan['5h']['pct'], plan['week']['pct']), (42, 12))

    def test_shows_both_windows_and_tells_no_window(self):
        resets = time.time() + 3600
        until = time.strftime('%H:%M', time.localtime(resets))
        for name in ('director', 'specialist-1'):
            self.assertIn(f'plan 5h 94% until {until} · week 41% until', self.status_line(94, 41, resets, name))
        out = self.run_(['ctx-check'], json.dumps({'session_id': 's1', 'tool_name': 'Bash'}))
        self.assertEqual(out.strip(), '')

    def test_past_reset_is_left_out(self):
        self.assertNotIn('plan', self.status_line(95, 95, resets=time.time() - 60).splitlines()[-2])

    def test_idle_switch(self):
        os.makedirs(self.dir, exist_ok=True)
        with open(os.path.join(self.dir, 'config.json'), 'w') as f:
            json.dump({'idle': 'wait', 'cwd': self.home}, f)
        self.assertIn('TEST AND FIX', self.run_(['idle', 'test']))
        with open(os.path.join(self.dir, 'config.json')) as f:
            self.assertEqual(json.load(f), {'idle': 'test', 'cwd': self.home})
        self.assertIn('Idle mode: test', self.run_(['idle']))


if __name__ == '__main__':
    unittest.main()
