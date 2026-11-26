"""The tab bar shows a specialist as "● S3": the dot green while it works, red while it waits for the owner,
grey when idle. The window keeps its name. Runs on its own tmux socket.   python3 -m unittest discover tests"""
import json, os, shutil, subprocess, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, 'bin', 'tunedteam')


class TabsTest(unittest.TestCase):
    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home)
        self.env = dict(os.environ, HOME=self.home, TUNED_TMUX_SOCKET=f'tuned-tabs-test-{os.getpid()}')
        self.env.pop('CLAUDE_CONFIG_DIR', None)
        self.addCleanup(self.tmux, 'kill-server')
        self.tmux('new-session', '-d', '-s', 't', '-n', 'director', 'exec sleep 100')
        for n in ('specialist-1', 'specialist-2', 'specialist-3', 'shell'):
            self.tmux('new-window', '-d', '-t', '=t:', '-n', n, 'exec sleep 100')

    def tmux(self, *args):
        return subprocess.run(['tmux', '-L', self.env['TUNED_TMUX_SOCKET'], *args], capture_output=True, text=True)

    def session(self, window, status, pending=None):
        """A claude session file for the window's pane, and a transcript whose last call waits for its result."""
        pid = self.tmux('display-message', '-p', '-t', f'=t:={window}', '#{pane_pid}').stdout.strip()
        os.makedirs(os.path.join(self.home, '.claude', 'sessions'), exist_ok=True)
        with open(os.path.join(self.home, '.claude', 'sessions', f'{pid}.json'), 'w') as f:
            json.dump({'sessionId': window, 'status': status}, f)
        if pending:
            os.makedirs(os.path.join(self.home, '.claude', 'projects', 'p'), exist_ok=True)
            with open(os.path.join(self.home, '.claude', 'projects', 'p', f'{window}.jsonl'), 'w') as f:
                f.write(json.dumps({'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': pending}]}}) + '\n')

    def tabs(self):
        out = self.tmux('list-windows', '-t', '=t:', '-F', '#{window_name}\t#{E:window-status-format}').stdout
        return dict(l.split('\t') for l in out.splitlines())

    def test_short_names_and_dots(self):
        self.session('specialist-1', 'busy')
        self.session('specialist-2', 'waiting', pending='Bash')
        self.session('specialist-3', 'idle')
        subprocess.run([BIN, 'tab-states', 't'], env=self.env, check=True)
        # tab_bar() is what a start or reattach runs; here through the module's own tmux, on the test socket.
        subprocess.run(['python3', '-c', 'import importlib.machinery as m, importlib.util as u, sys;'
                        f'l = m.SourceFileLoader("tt", {BIN!r}); t = u.module_from_spec(u.spec_from_loader("tt", l));'
                        'l.exec_module(t); t.tab_bar()'], env=self.env, check=True)
        tabs = self.tabs()
        self.assertEqual(tabs['specialist-1'], '#[fg=brightgreen]●#[fg=default] S1')
        self.assertEqual(tabs['specialist-2'], '#[fg=brightred]●#[fg=default] S2')
        self.assertEqual(tabs['specialist-3'], '#[fg=colour250]●#[fg=default] S3')
        self.assertEqual(tabs['director'], 'director')
        self.assertEqual(tabs['shell'], '4 shell · last resort')
        right = self.tmux('show-options', '-gv', 'status-right').stdout
        self.assertIn('tab-states #S', right)
        self.assertEqual(self.tmux('show-options', '-gv', 'status-left').stdout.strip(), '')

    def test_waiting_without_a_prompt_is_idle(self):
        self.session('specialist-1', 'waiting')
        subprocess.run([BIN, 'tab-states', 't'], env=self.env, check=True)
        out = self.tmux('show-options', '-wv', '-t', '=t:=specialist-1', '@state').stdout.strip()
        self.assertEqual(out, 'idle')


if __name__ == '__main__':
    unittest.main()
