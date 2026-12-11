"""Counting what runs on the Mac: dev servers by kind (Node, Python, Go), Docker apart, and the check slots,
which count `tunedteam check` runs whatever they run.   python3 -m unittest discover tests"""
import importlib.machinery, importlib.util, os, shutil, subprocess, sys, tempfile, time, unittest
from unittest import mock

BIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'bin', 'tunedteam')


def load():
    loader = importlib.machinery.SourceFileLoader('tunedteam', BIN)
    tt = importlib.util.module_from_spec(importlib.util.spec_from_loader('tunedteam', loader))
    loader.exec_module(tt)
    return tt


def ps(*rows):
    """`ps -axo pid=,ppid=,command=` output from (pid, ppid, command) rows."""
    return subprocess.CompletedProcess([], 0, '\n'.join(f'{p:>6} {pp:>6} {c}' for p, pp, c in rows), '')


class DevServersTest(unittest.TestCase):
    def setUp(self):
        self.tt = load()

    def count(self, *rows):
        with mock.patch.object(self.tt, 'run', return_value=ps(*rows)):
            return self.tt.dev_servers()

    def test_each_kind_counts_once_per_server(self):
        self.assertEqual(self.count(
            (10, 1, 'npm run dev'), (11, 10, 'node /p/node_modules/.bin/next dev'), (12, 11, 'next-server (v15)'),
            (20, 1, 'node /p/node_modules/.bin/vite'),
            (30, 1, '/usr/bin/python3 -m uvicorn app:app --reload'),
            (40, 1, 'python manage.py runserver'), (41, 40, 'python manage.py runserver'),
            (50, 1, 'go run ./cmd/api'), (51, 50, '/var/folders/x/go-build1/b001/exe/api'),
            (60, 1, '/Users/x/go/bin/air'),
        ), {'Node': 2, 'Python': 2, 'Go': 2})

    def test_builds_tests_and_one_off_commands_are_no_servers(self):
        self.assertEqual(self.count(
            (1, 0, 'npm run build'), (2, 0, 'node /p/node_modules/.bin/vite build'), (3, 0, 'go test ./...'),
            (4, 0, 'python -m pytest'), (5, 0, 'go build ./...'), (6, 0, '/Applications/Claude.app/Contents/MacOS/Claude'),
        ), {})

    def test_the_alarm_names_the_kinds(self):
        rows = [(i, 1, 'uvicorn app:app') for i in range(10, 13)] + [(20, 1, 'npm run dev'), (30, 1, 'go run .')]
        with mock.patch.object(self.tt, 'dev_servers', return_value=self.count(*rows)):
            line = self.tt.machine_health()
        self.assertIn('5 dev servers (Node 1, Python 3, Go 1; limit 4): stop 1', line)

    def test_no_docker_is_zero(self):
        with mock.patch.object(self.tt.shutil, 'which', return_value=None):
            self.assertEqual(self.tt.docker_containers(), 0)
        with mock.patch.object(self.tt.shutil, 'which', return_value='/usr/local/bin/docker'), \
                mock.patch.object(self.tt, 'run', side_effect=subprocess.TimeoutExpired('docker', 3)):
            self.assertEqual(self.tt.docker_containers(), 0)
        with mock.patch.object(self.tt.shutil, 'which', return_value='/usr/local/bin/docker'), \
                mock.patch.object(self.tt, 'run', return_value=subprocess.CompletedProcess([], 0, 'a1\nb2\nc3\n', '')):
            self.assertEqual(self.tt.docker_containers(), 3)


class CheckSlotsTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home)
        self.tt = load()
        self.tt.HOME = self.home
        self.env = dict(os.environ, HOME=self.home)

    def test_two_slots_then_none(self):
        a, b = self.tt.take_check_slot(), self.tt.take_check_slot()
        self.assertTrue(a and b)
        self.assertIsNone(self.tt.take_check_slot())
        a.close()
        self.assertIsNotNone(self.tt.take_check_slot())

    def test_any_command_holds_a_slot_while_it_runs(self):
        # Not npm: a Python script and a plain sleep, as a Go or Python project would run its checks.
        cmds = [[sys.executable, '-c', 'import time; time.sleep(30)'], ['sleep', '30']]
        procs = [subprocess.Popen([BIN, 'check', *c], env=self.env, cwd=self.home) for c in cmds]
        self.addCleanup(lambda: [p.kill() for p in procs])
        deadline = time.time() + 10
        while time.time() < deadline and self.tt.take_check_slot() is not None:
            time.sleep(0.2)  # a slot taken here is closed again at once (garbage), so this only polls
        self.assertIsNone(self.tt.take_check_slot(), 'two running checks should hold both slots')
        procs[0].kill()
        procs[0].wait()
        self.assertIsNotNone(self.tt.take_check_slot(), 'a finished check frees its slot')


if __name__ == '__main__':
    unittest.main()
