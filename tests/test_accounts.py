"""Which Claude accounts Tuned Team is safe on: per account type, the team bills only what it should.

On a subscription (Pro, Max, Team, Enterprise) no window may see ANTHROPIC_API_KEY, so nothing is billed to the
paid API, even when the key sits in your shell. On an API key account (Console) the key is what pays, so the
windows keep it and the start says so. Every window runs on the account you picked, never on a stale one.

A fake `claude` on PATH stands in for Claude Code: `auth status --json` answers as the account type under test,
anything else writes down the environment the window really got. CI runs one account per workflow:
    TUNED_ACCOUNT=max python3 -m unittest tests.test_accounts
Without TUNED_ACCOUNT every account type runs.   python3 -m unittest discover tests"""
import contextlib, importlib.machinery, importlib.util, io, json, os, shlex, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

BIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'bin', 'tunedteam')
KEY = 'sk-ant-api03-test-not-a-real-key'

# What `claude auth status --json` says for each account type (personal fields left out).
ACCOUNTS = {
    'pro': {'loggedIn': True, 'authMethod': 'claude.ai', 'apiProvider': 'firstParty', 'subscriptionType': 'pro'},
    'max': {'loggedIn': True, 'authMethod': 'claude.ai', 'apiProvider': 'firstParty', 'subscriptionType': 'max'},
    'team': {'loggedIn': True, 'authMethod': 'claude.ai', 'apiProvider': 'firstParty', 'subscriptionType': 'team'},
    'enterprise': {'loggedIn': True, 'authMethod': 'claude.ai', 'apiProvider': 'firstParty',
                   'subscriptionType': 'enterprise'},
    'api-key': {'loggedIn': True, 'authMethod': 'api_key', 'apiProvider': 'firstParty'},
}
SUBSCRIPTION = {'pro', 'max', 'team', 'enterprise'}

FAKE_CLAUDE = """#!/usr/bin/env python3
import json, os, sys
if sys.argv[1:3] == ['auth', 'status']:
    with open(os.environ['FAKE_STATUS_ENV'], 'w') as f:
        json.dump(dict(os.environ), f)
    print(os.environ['FAKE_AUTH'])
else:
    with open(os.environ['FAKE_WINDOW_ENV'], 'w') as f:
        json.dump(dict(os.environ), f)
"""


def load():
    loader = importlib.machinery.SourceFileLoader('tunedteam', BIN)
    tt = importlib.util.module_from_spec(importlib.util.spec_from_loader('tunedteam', loader))
    loader.exec_module(tt)
    return tt


def accounts_under_test():
    only = os.environ.get('TUNED_ACCOUNT')
    if only and only not in ACCOUNTS:
        raise SystemExit(f'TUNED_ACCOUNT={only}: not one of {", ".join(ACCOUNTS)}')
    return [only] if only else list(ACCOUNTS)


class AccountTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        bindir = os.path.join(self.tmp, 'bin')
        os.makedirs(bindir)
        with open(os.path.join(bindir, 'claude'), 'w') as f:
            f.write(FAKE_CLAUDE)
        os.chmod(os.path.join(bindir, 'claude'), 0o755)
        self.status_env = os.path.join(self.tmp, 'status-env.json')
        self.window_env = os.path.join(self.tmp, 'window-env.json')
        self.home = os.path.join(self.tmp, 'home')
        os.makedirs(os.path.join(self.home, '.claude'))
        self.project = os.path.join(self.tmp, 'project')
        os.makedirs(self.project)
        # Your shell, as it often is: the paid key exported, maybe a CLAUDE_CONFIG_DIR of another account.
        env = mock.patch.dict(os.environ, {'PATH': bindir + os.pathsep + os.environ['PATH'], 'HOME': self.home,
                                           'ANTHROPIC_API_KEY': KEY, 'FAKE_STATUS_ENV': self.status_env,
                                           'FAKE_WINDOW_ENV': self.window_env})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop('CLAUDE_CONFIG_DIR', None)
        self.tt = load()
        self.tt.HOME = self.home
        self.tt.WINDOWS = os.path.join(self.home, '.tunedteam', 'windows.json')

    def as_account(self, kind):
        os.environ['FAKE_AUTH'] = json.dumps(ACCOUNTS[kind])

    def choose(self, kind):
        """The start's account step on this account type: (config dir, subscription?)."""
        self.as_account(kind)
        with contextlib.redirect_stdout(io.StringIO()):
            return self.tt.choose_account({})

    def window_env_of(self, name, cfg):
        """Start one window's command as tmux would and return the environment its claude really got."""
        self.tt.write_json(os.path.join(self.tt.state_dir('t'), 'config.json'), cfg)
        with mock.patch.object(self.tt, 'numbers', return_value=[1, 2]):
            args, cmd = self.tt.launch('t', name, cfg, 'start')
        env = dict(os.environ)
        env.update(dict(a.split('=', 1) for a in args[1::2]))  # tmux's -e K=V
        if os.path.exists(self.window_env):
            os.remove(self.window_env)
        subprocess.run(shlex.split(cmd), env=env, check=True, cwd=self.project)
        with open(self.window_env) as f:
            return json.load(f)

    def cfg(self, subscription, **kw):
        return dict(kw, subscription=subscription, cwd=self.project, specialists=2, model='sonnet',
                    control='owner', speak='off')

    def test_the_account_type_is_read_right(self):
        for kind in accounts_under_test():
            with self.subTest(account=kind):
                _, subscription = self.choose(kind)
                self.assertEqual(subscription, kind in SUBSCRIPTION)

    def test_reading_the_account_never_shows_claude_the_key(self):
        # With the key in env, `claude auth status` reports the key and hides the subscription.
        for kind in accounts_under_test():
            with self.subTest(account=kind):
                self.choose(kind)
                with open(self.status_env) as f:
                    self.assertNotIn('ANTHROPIC_API_KEY', json.load(f))

    def test_every_window_bills_only_what_it_should(self):
        for kind in accounts_under_test():
            _, subscription = self.choose(kind)
            for name in ('director', 'specialist-1', 'specialist-2'):
                with self.subTest(account=kind, window=name):
                    env = self.window_env_of(name, self.cfg(subscription))
                    if kind in SUBSCRIPTION:
                        self.assertNotIn('ANTHROPIC_API_KEY', env, 'a window on a plan could bill the paid API')
                    else:
                        self.assertEqual(env.get('ANTHROPIC_API_KEY'), KEY, 'an API key account needs its key')

    def test_the_start_warns_only_where_the_key_pays(self):
        with open(os.path.join(self.project, '.env.local'), 'w') as f:
            f.write(f'ANTHROPIC_API_KEY={KEY}\n')
        for kind in accounts_under_test():
            with self.subTest(account=kind):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.tt.api_key_warning(self.project, kind in SUBSCRIPTION)
                if kind in SUBSCRIPTION:
                    self.assertEqual(out.getvalue(), '')
                else:
                    self.assertIn('costs money', out.getvalue())
                    self.assertIn('.env.local', out.getvalue())

    def test_windows_run_on_the_account_you_picked(self):
        # Work and private: a second account in ~/.claude-priv. The tmux server may still carry the
        # other account's CLAUDE_CONFIG_DIR from the shell that first started it.
        priv = os.path.join(self.home, '.claude-priv')
        os.makedirs(priv)
        for kind in accounts_under_test():
            subscription = kind in SUBSCRIPTION
            with self.subTest(account=kind, picked='~/.claude-priv'):
                self.tt.use_account(priv)
                self.assertEqual(self.window_env_of('specialist-1', self.cfg(subscription)).get('CLAUDE_CONFIG_DIR'),
                                 priv)
            with self.subTest(account=kind, picked='~/.claude'):
                self.tt.use_account(None)
                args, cmd = self.tt.launch('t', 'director', self.cfg(subscription), 'start')
                env = dict(os.environ, CLAUDE_CONFIG_DIR=priv)  # the stale one the tmux server kept
                env.update(dict(a.split('=', 1) for a in args[1::2]))
                if os.path.exists(self.window_env):
                    os.remove(self.window_env)
                subprocess.run(shlex.split(cmd), env=env, check=True, cwd=self.project)
                with open(self.window_env) as f:
                    self.assertNotIn('CLAUDE_CONFIG_DIR', json.load(f))

    def test_a_logged_out_account_opens_no_window(self):
        os.environ['FAKE_AUTH'] = json.dumps({'loggedIn': False})
        with mock.patch.object(self.tt.subprocess, 'run', wraps=subprocess.run) as run, \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit):
                self.tt.choose_account({})
        self.assertIn(['claude', 'auth', 'login'], [c.args[0] for c in run.call_args_list])


if __name__ == '__main__':
    unittest.main()
