"""The database mode reaches every window: "full" rights only in full mode, and in "ask" mode the DB write tools and
   CLIs on the director's ask list and the specialists' deny list.
   python3 -m unittest discover tests"""
import importlib.machinery, importlib.util, os, shutil, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, 'bin', 'tunedteam')


class DbModeTest(unittest.TestCase):
    def setUp(self):
        loader = importlib.machinery.SourceFileLoader('tunedteam', BIN)
        self.tt = importlib.util.module_from_spec(importlib.util.spec_from_loader('tunedteam', loader))
        loader.exec_module(self.tt)
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home)
        self.tt.HOME = self.home
        self.cfg = {'cwd': '/x/app', 'specialists': 1, 'control': 'owner', 'speak': 'off'}

    def prompt(self, name, db):
        with open(self.tt.prompt_file('t', name, dict(self.cfg, db=db))) as f:
            return f.read()

    def settings(self, name, db):
        return self.tt.read_json(self.tt.settings_file('t', name, dict(self.cfg, db=db)), {})

    def test_ask_mode_prompt_has_no_full_rights(self):
        for name in ('director', 'specialist-1'):
            p = self.prompt(name, 'ask')
            self.assertNotIn('full rights', p.lower())
            self.assertNotIn('Full database rights', p)
            self.assertIn(self.tt.DB['ask'], p)

    def test_full_mode_prompt_has_full_rights_and_backup_rule(self):
        for name in ('director', 'specialist-1'):
            p = self.prompt(name, 'full')
            self.assertIn(self.tt.DB['full'], p)
            self.assertIn('take a backup', p)
            self.assertNotIn(self.tt.DB['ask'], p)
            # Deploys stay under the control mode, which comes before the DB line.
            self.assertNotIn('deploys yourself', p)
            self.assertLess(p.index('Control mode'), p.index(self.tt.DB['full']))

    def test_ask_mode_settings(self):
        d = self.settings('director', 'ask')['permissions']
        s = self.settings('specialist-1', 'ask')['permissions']
        self.assertNotIn('deny', d)
        self.assertNotIn('ask', s)
        for rule in ('mcp__*__execute_*', 'Bash(psql *)', 'Bash(supabase db *)', 'Bash(npx prisma migrate *)',
                     'Bash(prisma db push *)', 'Bash(drizzle-kit push *)', 'Bash(pnpm drizzle-kit migrate *)',
                     'Bash(knex migrate *)', 'Bash(npx sequelize db:migrate *)', 'Bash(mysql *)', 'Bash(mongosh *)'):
            self.assertIn(rule, d['ask'])
            self.assertIn(rule, s['deny'])

    def test_full_mode_settings_have_no_db_lists(self):
        for name in ('director', 'specialist-1'):
            perms = self.settings(name, 'full').get('permissions', {})
            self.assertNotIn('ask', perms)
            self.assertNotIn('deny', perms)

    def test_some_kinds_alone(self):
        cfg = dict(self.cfg, db='some', db_free=['writes', 'migrations'])
        d = self.tt.read_json(self.tt.settings_file('t', 'director', cfg), {})['permissions']['ask']
        s = self.tt.read_json(self.tt.settings_file('t', 'specialist-1', cfg), {})['permissions']['deny']
        for rules in (d, s):
            self.assertIn('mcp__*__deploy_*', rules)
            self.assertIn('mcp__*__delete_*', rules)
            self.assertNotIn('Bash(psql *)', rules)
            self.assertNotIn('Bash(npx prisma migrate *)', rules)
        with open(self.tt.prompt_file('t', 'director', cfg)) as f:
            p = f.read()
        self.assertIn('Run data writes, migrations yourself', p)
        self.assertIn('For deletes, deploys:', p)

    def test_a_team_from_before_kinds(self):
        self.assertEqual(self.tt.db_free({'db': 'full'}), ['writes', 'migrations', 'deletes', 'deploys'])
        self.assertEqual(self.tt.db_free({'db': 'ask'}), [])

    def test_role_files_leave_db_rights_to_the_mode(self):
        for role in ('director', 'specialist', 'team'):
            with open(os.path.join(ROOT, 'roles', f'{role}.md')) as f:
                self.assertNotIn('database rights', f.read().lower())


if __name__ == '__main__':
    unittest.main()
