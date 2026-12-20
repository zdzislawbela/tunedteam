"""Scripted Tuned Team demo: how the orchestration runs, in one terminal window with the team's tmux tab bar at
the bottom (director | ● S1 .. ● S8 | 9 lazygit | 10 Terminal). The owner asks the director for a feature; the
director splits it into 8 tasks and picks a model for each; a specialist takes its task to a worktree, reports,
runs the full check and says "ready to merge"; the director merges one by one and asks the owner only what needs
the owner; the owner's own Terminal tab lists the tasks. Writes frames.json for render.swift.

Rebuild docs/demo.gif (macOS, needs gifski):
    python3 frames.py frames.json
    swiftc -O render.swift -o render && mkdir -p out && ./render frames.json out 1
    gifski --fps 10 --quality 85 -o ../demo.gif out/f0*.png"""
import json, sys

W, H, TOP = 1280, 800, 28
CW, CH = 7.224609375, 15  # Menlo 12 cell
OX, OY = 8, TOP + 6
COLS, ROWS = int((W - 2 * OX) / CW), int((H - OY - 4) / CH)
FPS, END, HOLD = 10, 33.0, 3.0
VERSION = '0.2.49'
BG, FG, DIM = '#1b1c20', '#d9d9de', '#80838d'
GREEN, YELLOW, RED, MAGENTA = '#7fc77a', '#e8c46b', '#ec6d6d', '#c792ea'
CYAN, BLUE, ORANGE = '#6cc6d6', '#6aa6ff', '#e0875f'
USERBG, BORDER, SEL, BARBG = '#2b2d34', '#4a4d58', '#253a5e', '#26272c'
TITLEBG, TITLEFG = '#2a2b30', '#c8c8cc'
DOT_WORK, DOT_WAIT, DOT_IDLE = '#5fd35a', '#ff6b6b', '#bcbcbc'


class Screen:
    def __init__(self):
        self.g = [[[' ', FG, BG, False] for _ in range(COLS)] for _ in range(ROWS)]
        self.ui = []

    def put(self, r, c, text, fg=FG, bg=None, bold=False, maxw=None):
        if maxw is not None and len(text) > maxw:
            text = text[:max(0, maxw - 1)] + '…' if maxw > 0 else ''
        for i, ch in enumerate(text):
            if 0 <= r < ROWS and 0 <= c + i < COLS:
                cell = self.g[r][c + i]
                cell[0], cell[1], cell[3] = ch, fg, bold
                if bg:
                    cell[2] = bg

    def fill(self, r, c, w, bg):
        for i in range(w):
            if 0 <= r < ROWS and 0 <= c + i < COLS:
                self.g[r][c + i][2] = bg

    def box(self, x, y, w, h, color):
        self.put(y, x, '╭' + '─' * (w - 2) + '╮', color)
        self.put(y + h - 1, x, '╰' + '─' * (w - 2) + '╯', color)
        for r in range(y + 1, y + h - 1):
            self.put(r, x, '│', color)
            self.put(r, x + w - 1, '│', color)

    def line(self, r, c, parts):
        for text, col, bold in parts:
            self.put(r, c, text, col, bold=bold)
            c += len(text)
        return c

    def runs(self):
        out = []
        for row in self.g:
            runs, cur = [], None
            for c, (ch, fg, bg, bold) in enumerate(row):
                key = (fg, bg, bold)
                if cur and cur[0] == key:
                    cur[2] += ch
                else:
                    cur = [key, c, ch]
                    runs.append(cur)
            out.append([[c, t, k[0], k[1], k[2]] for k, c, t in runs if t.strip() or k[1] != BG])
        return out


def tool(t, name, arg, *outs, gap=0.5):
    lines = [(t, 'tool', f'{name}({arg})')]
    for i, o in enumerate(outs):
        lines.append((t + gap + i * 0.15, 'fail' if o.startswith('✗') else 'out', o))
    return lines


def spin_glyph(t):
    return '·✢✳✶✻✽✻✶✳✢'[int(t * 6) % 10]


def log_rows(log, t, working):
    """Claude Code's transcript: a blank line before every new block."""
    rows = []
    for _, kind, text in sorted([l for l in log if l[0] <= t], key=lambda l: l[0]):
        if kind in ('user', 'msg', 'tool', 'say', 'ask') and rows:
            rows.append(('blank', ''))
        rows.append((kind, text))
    if working:
        rows += [('blank', ''), ('spin', working)]
    return rows


def draw_log(s, x, y, w, h, rows, t):
    for i, (kind, text) in enumerate(rows[-h:] if h else []):
        r = y + i
        if kind == 'user':
            s.fill(r, x - 1, w + 1, USERBG)
            s.put(r, x, '› ' + text, FG, USERBG, maxw=w)
        elif kind == 'msg':
            s.put(r, x, '› ', DIM)
            s.put(r, x + 2, text, DIM, maxw=w - 2)
        elif kind == 'tool':
            name, rest = text.split('(', 1)
            s.put(r, x, '● ', GREEN)
            s.put(r, x + 2, name, FG, bold=True)
            s.put(r, x + 2 + len(name), '(' + rest, FG, maxw=w - 2 - len(name))
        elif kind in ('out', 'fail'):
            col = RED if kind == 'fail' else GREEN if text.startswith('✓') else DIM
            s.put(r, x, '  ⎿  ', DIM)
            s.put(r, x + 5, text, col, maxw=w - 5)
        elif kind == 'say':
            s.put(r, x, '● ', FG)
            s.put(r, x + 2, text, FG, maxw=w - 2)
        elif kind == 'ask':
            s.put(r, x, '● ', YELLOW)
            s.put(r, x + 2, text, YELLOW, maxw=w - 2)
        elif kind == 'plain':
            s.put(r, x, text, FG, maxw=w)
        elif kind == 'head':
            s.put(r, x, text, DIM, maxw=w)
        elif kind == 'spin':
            verb, since = text
            s.put(r, x, spin_glyph(t) + ' ', ORANGE)
            s.put(r, x + 2, f'{verb}… ', ORANGE)
            secs = int(t - since)
            s.put(r, x + 4 + len(verb), f'({secs}s · ↓ {0.4 + secs * 0.37:.1f}k tokens · esc to interrupt)', DIM,
                  maxw=w - 4 - len(verb))


def wt(branch):
    return 'demo-shop-worktrees.noindex/' + branch.split('/')[-1]


# task, branch, model, ETA, spinner verb, steps (seconds after the task arrives). Every specialist starts the
# same way: its own branch and worktree, then a report with an ETA that the status line and `tunedteam tasks` show.
def start(branch, eta, what):
    return [*tool(0.5, 'Bash', f'tunedteam worktree {branch}', f'~/repos/{wt(branch)}'),
            *tool(1.1, 'Bash', f'tunedteam report start "{eta}" "{what}"', 'reported')]


SPEC = [
    ('wishlist table + migration', 'feat/wishlist-db', 'Opus 5.5', '~15:40', 'Considering', [
        *start('feat/wishlist-db', '~15:40', 'wishlist table + migration'),
        *tool(1.8, 'Read', 'db/schema.sql', 'Read 212 lines'),
        *tool(2.4, 'Write', 'db/migrations/0042_wishlist.sql', 'Wrote 18 lines'),
        *tool(3.0, 'Bash', 'tunedteam check npm test', 'waiting for a free machine slot…', '✓ 214 passed (41s)', gap=0.5),
        *tool(4.4, 'Bash', 'git commit -am "wishlist table"', '[feat/wishlist-db 2d71f0a]'),
        *tool(5.0, 'Bash', 'tunedteam send director "ready to merge: feat/wishlist-db 2d71f0a"', 'sent'),
        (5.6, 'say', 'Ready to merge. The director merges it; I get the next task after `tunedteam done`.'),
    ]),
    ('wishlist API', 'feat/wishlist-api', 'Opus 5.5', '~15:55', 'Brewing', [
        *start('feat/wishlist-api', '~15:55', 'wishlist API'),
        *tool(1.8, 'Read', 'src/api/routes.ts', 'Read 140 lines'),
        *tool(2.6, 'Write', 'src/api/wishlist.ts', 'Wrote 64 lines'),
        *tool(3.4, 'Bash', 'npm test -- wishlist.api', '✗ 1 failed: a guest gets 500, the test wants 401'),
        *tool(4.4, 'Update', 'src/api/wishlist.ts', 'Updated src/api/wishlist.ts with 3 additions and 1 removal'),
        *tool(5.4, 'Bash', 'tunedteam check npm test', '✓ 220 passed (44s)'),
        (6.4, 'say', 'Ready to merge: feat/wishlist-api 8e04c1d.'),
    ]),
    ('heart button on ProductCard', 'feat/heart-button', 'Sonnet 5.5', '~15:50', 'Crafting', [
        *start('feat/heart-button', '~15:50', 'heart button on ProductCard'),
        *tool(1.8, 'Read', 'src/components/ProductCard.tsx', 'Read 84 lines'),
        *tool(3.0, 'Write', 'src/components/HeartButton.tsx', 'Wrote 41 lines'),
        *tool(4.2, 'Bash', 'npm test -- HeartButton', '✓ 6 passed'),
    ]),
    ('/wishlist page', 'feat/wishlist-page', 'Opus 5.5', '~16:10', 'Sketching', [
        *start('feat/wishlist-page', '~16:10', '/wishlist page'),
        *tool(1.8, 'Read', 'src/pages/cart.tsx', 'Read 120 lines'),
        *tool(3.0, 'Write', 'src/pages/wishlist.tsx', 'Wrote 97 lines'),
        *tool(4.4, 'Screenshot', 'localhost:3104/wishlist', '3 items, grid matches /cart'),
    ]),
    ('search: find the slow query', 'fix/search-index', 'Opus 5.5', '~15:35', 'Measuring', [
        *start('fix/search-index', '~15:35', 'search: find the slow query'),
        *tool(1.8, 'Bash', 'npm run bench:search', 'p50 1.8 s   p95 3.1 s'),
        *tool(2.6, 'Grep', '"ILIKE" in src/search', 'Found 3 matches'),
        (3.2, 'say', 'name ILIKE \'%…%\' scans all 240k products. A trigram index fixes it.'),
        *tool(3.8, 'Write', 'db/migrations/0043_search_index.sql', 'Wrote 4 lines'),
        *tool(4.6, 'Bash', 'npm run db:migrate && npm run bench:search', '✓ p50 0.14 s   p95 0.31 s'),
        *tool(5.6, 'Bash', 'tunedteam check npm test', '✓ 203 passed (39s)'),
        *tool(6.6, 'Bash', 'tunedteam send director "ready to merge: fix/search-index b8d2e61"', 'sent'),
        (7.2, 'say', 'Ready to merge: search 1.8 s → 0.14 s.'),
    ]),
    ('e2e tests for wishlist', 'test/wishlist-e2e', 'Sonnet 5.5', '~16:20', 'Testing', [
        *start('test/wishlist-e2e', '~16:20', 'e2e tests for wishlist'),
        *tool(1.8, 'Read', 'e2e/cart.spec.ts', 'Read 77 lines'),
        *tool(3.0, 'Write', 'e2e/wishlist.spec.ts', 'Wrote 54 lines'),
        *tool(4.2, 'Bash', 'tunedteam check npx playwright test', 'waiting for a free machine slot…'),
    ]),
    ('copy: empty state, toasts', 'copy/wishlist', 'Sonnet 5.5', '~15:45', 'Wording', [
        *start('copy/wishlist', '~15:45', 'copy: empty state, toasts'),
        *tool(1.8, 'Read', 'src/i18n/en.json', 'Read 310 lines'),
        *tool(10.8, 'Bash', 'tunedteam send director "empty wishlist text, A or B?"', 'sent, waiting'),
        (13.9, 'msg', 'Message from @demo-shop.director: B, "Tap ♡ to save items"'),
        *tool(14.4, 'Update', 'src/i18n/en.json', '+6'),
    ]),
    ('changelog + docs', 'docs/wishlist', 'Sonnet 5.5', '~16:30', 'Writing', [
        *start('docs/wishlist', '~16:30', 'changelog + docs'),
        *tool(1.8, 'Read', 'CHANGELOG.md', 'Read 96 lines'),
        *tool(3.0, 'Update', 'CHANGELOG.md', '+5'),
    ]),
]
START = 7.6
def st_of(i): return START + i * 0.35
def ready_at(i): return st_of(i) + SPEC[i][5][-1][0]  # the 'Ready to merge' line


# The director merges one branch at a time, after each specialist says ready; the specialist then restarts fresh.
MERGE = {0: ready_at(0) + 0.6, 4: ready_at(4) + 0.6, 1: 24.6}
DONE = {i: t + 0.9 for i, t in MERGE.items()}  # `tunedteam done`: the window restarts fresh, its dot goes grey

REQUEST = ('Add a wishlist: a heart on product cards, a /wishlist page, saved per user. '
           'And search is slow, fix it.')
TYPE_A, TYPE_B = 0.4, 3.2
ASK_T, ANSWER_T, ANSWER = 21.0, 22.4, 23.0  # specialist-7 asks, through the director
DIRECTOR = [
    (3.6, 'user', REQUEST),
    (5.0, 'say', 'Eight tasks, one per specialist, each on its own branch. Opus for logic and data, Sonnet for the rest:'),
] + [(5.2 + i * 0.2, 'plain', f'    specialist-{i + 1}  {s[2]:11} {s[0]:30} {s[1]}') for i, s in enumerate(SPEC)] + [
    *tool(7.2, 'Bash', 'tunedteam send specialist-1 … specialist-8', '8 tasks sent'),
    (8.4, 'say', 'Everyone has a task. I merge as they get ready and tell you only what needs you.'),
    (ready_at(0) - 0.3, 'msg', 'Message from @demo-shop.specialist-1: ready to merge: feat/wishlist-db 2d71f0a'),
    *tool(MERGE[0], 'Bash', 'git merge feat/wishlist-db && tunedteam check npm test', '✓ merged to main, 214 passed'),
    (ready_at(4) - 0.3, 'msg', 'Message from @demo-shop.specialist-5: ready to merge: fix/search-index b8d2e61'),
    *tool(MERGE[4], 'Bash', 'git merge fix/search-index && tunedteam check npm test', '✓ merged to main, 217 passed'),
    (ASK_T - 0.3, 'msg', 'Message from @demo-shop.specialist-7: empty wishlist text, A or B?'),
    (ASK_T, 'ask', 'specialist-7 asks you: what does an empty wishlist say?'),
    (ASK_T, 'plain', '  A) "Nothing here yet"     B) "Tap ♡ to save items"'),
    (ANSWER, 'user', 'B'),
    *tool(ANSWER + 0.4, 'Bash', 'tunedteam send specialist-7 "B, \\"Tap ♡ to save items\\""', 'sent'),
    (ready_at(1) + 0.2, 'msg', 'Message from @demo-shop.specialist-2: ready to merge: feat/wishlist-api 8e04c1d'),
    *tool(MERGE[1], 'Bash', 'git merge feat/wishlist-api && tunedteam check npm test', '✓ merged to main, 220 passed'),
    (25.8, 'say', 'Search is fixed (1.8 s → 0.14 s) and the wishlist DB and API are on main: 3 of 8 merged.'),
    (25.8, 'plain', '  specialist-1, -2 and -5 restarted fresh and are free. The page, heart and e2e are next.'),
]

COMMITS = [(0, '19bd3f4', 'Release 1.4.0'), (0, 'e41aa90', 'product grid: lazy images'),
           (0, '7c1e0b2', 'checkout: retry payment once'),
           (MERGE[0], '4fa07c3', "Merge branch 'feat/wishlist-db'"),
           (MERGE[4], 'b8d2e61', "Merge branch 'fix/search-index'")]
DIFFS = {
    '4fa07c3': ("Merge branch 'feat/wishlist-db'", 'db/migrations/0042_wishlist.sql',
                ['@@ -0,0 +1,18 @@', '+CREATE TABLE wishlist (', '+  user_id    uuid NOT NULL REFERENCES users,',
                 '+  product_id uuid NOT NULL REFERENCES products,', '+  added_at   timestamptz DEFAULT now(),',
                 '+  PRIMARY KEY (user_id, product_id)', '+);']),
    'b8d2e61': ("Merge branch 'fix/search-index'", 'db/migrations/0043_search_index.sql',
                ['@@ -0,0 +1,4 @@', '+CREATE EXTENSION IF NOT EXISTS pg_trgm;', '+CREATE INDEX products_name_trgm',
                 '+  ON products USING gin (name gin_trgm_ops);']),
}

# Which tab is in front, and when.
TABS = [(0, 'director'), (9.0, 'specialist-1'), (15.2, 'specialist-5'), (18.0, 'lazygit'), (20.4, 'director'),
        (27.6, 'shell')]
TERM_TYPE_A, TERM_TYPE_B, TERM_OUT = 28.0, 28.9, 29.3


def active(t):
    return [n for at, n in TABS if t >= at][-1]


def spec_state(i, t):
    task, branch, model, eta, verb, steps = SPEC[i]
    st = st_of(i)
    if t < st:
        return None, [], False
    log = [(st, 'msg', f'Message from @demo-shop.director: {task}, on branch {branch}')] + [(st + d, k, x) for d, k, x in steps]
    if i in DONE and t >= DONE[i]:
        return 'fresh', [], False
    if i in MERGE and t >= MERGE[i]:
        log += [(MERGE[i] + 0.2, 'msg', f'Message from @demo-shop.director: merged {branch}, thanks'),
                *tool(MERGE[i] + 0.4, 'Bash', 'tunedteam done', 'worktree and branch gone, restarting fresh')]
    if i == 6 and st + 10.8 <= t < st + 13.9:
        working = ('Waiting for the director', st + 10.8)
    else:
        ready = steps[-1][2].startswith('Ready') and t >= st + steps[-1][0]
        working = False if ready else (verb, st)
    return st, log, working


def dot(i, t):
    st, _, w = spec_state(i, t)
    return DOT_WORK if st not in (None, 'fresh') and w else DOT_IDLE


def status_line_parts(t, ctx):
    return [('● Mac ok · swap 0.0 GB', DIM, False), SEPS,
            (f'plan 5h {31 + int(t / 4)}% until 18:10 · week 22% until Mon 09:00', DIM, False)]


def screen(s, t, who, typed, status_lines, rows):
    """Transcript, Claude Code's effort hint, the input between two rules, then the status lines. The input
    follows the transcript until the screen is full, then stays at the bottom. The last row is tmux's tab bar."""
    room = ROWS - 1 - 4 - len(status_lines) - 2 - 1
    shown = min(len(rows), room)
    draw_log(s, 2, 1, COLS - 4, shown, rows, t)
    r = 1 + shown + 2
    s.put(r - 1, COLS - 20, '◐ medium · /effort', DIM)
    tag = f' demo-shop.{who} ─'
    s.put(r, 0, '─' * (COLS - len(tag)), BORDER)
    s.put(r, COLS - len(tag), tag, DIM)
    s.put(r + 1, 0, '› ', FG)
    s.put(r + 1, 2, typed[-(COLS - 4):], FG)
    if int(t * 2) % 2 == 0:
        s.put(r + 1, 2 + len(typed[-(COLS - 4):]), '█', FG)
    s.put(r + 2, 0, '─' * COLS, BORDER)
    for k, line in enumerate(status_lines):
        s.line(r + 3 + k, 2, line)
    r += 3 + len(status_lines)
    s.put(r, 2, '▸▸ auto mode on', YELLOW)
    s.put(r, 17, ' (shift+tab to cycle)', DIM)


SEPS = (' │ ', DIM, False)
VER = (f'tunedteam {VERSION}', DIM, False)


def director_view(s, t):
    hints = [VER, SEPS, ('say ', DIM, False)]
    for k, w in enumerate(('tasks', 'status', 'add a specialist', 'test and fix', 'release', 'close the team')):
        hints += ([(' · ', DIM, False)] if k else []) + [(w, CYAN, False)]
    hints += [SEPS, ('Ctrl+V', FG, True), (' image', DIM, False), SEPS, ('!cmd', FG, True), (' run here', DIM, False)]
    status = [[('demo-shop', FG, True), (' 1.4.0', DIM, False), (' main', MAGENTA, False), SEPS, ('Opus 5.5', DIM, False),
               SEPS, (f'ctx {5 + int(t / 3)}%', GREEN, False)], status_line_parts(t, 0), hints]
    typed = ''
    if TYPE_A <= t < TYPE_B + 0.3:
        typed = REQUEST[:int(len(REQUEST) * min(1, (t - TYPE_A) / (TYPE_B - TYPE_A)))]
    elif ANSWER_T <= t < ANSWER:
        typed = 'B'
    working = ('Planning', 3.6) if 3.6 <= t < 7.2 else ('Sending', 7.2) if 7.2 <= t < 8.4 else (
        ('Answering', ANSWER) if ANSWER <= t < ANSWER + 0.9 else ('Merging', MERGE[1]) if MERGE[1] <= t < 25.8 else False)
    screen(s, t, 'director', typed, status, log_rows(DIRECTOR, t, working))


def specialist_view(s, i, t):
    st, log, working = spec_state(i, t)
    task, branch, model, eta = SPEC[i][:4]
    fresh = st in (None, 'fresh')
    ctx = 0 if fresh else min(29, 6 + int((t - st) * 1.6))
    left = [(f'specialist-{i + 1}', FG, True), (' · ', DIM, False)] + (
        [('free', DIM, False)] if fresh else [(task, FG, False), (' · ETA ', DIM, False), (eta, FG, False)])
    right = [(model, DIM, False), SEPS, (f'ctx {ctx}%', GREEN if ctx < 25 else YELLOW, False), SEPS, VER]
    gap = COLS - 4 - sum(len(x[0]) for x in left + right)
    where = [('demo-shop', FG, True), (' 1.4.0', DIM, False), (' main', MAGENTA, False)] if fresh else [
        ('⎇ ', DIM, False), ('demo-shop', FG, True), (' · ', DIM, False), (branch, MAGENTA, False),
        (' · ' + wt(branch), DIM, False)]
    status = [left + [(' ' * gap, FG, False)] + right, where, status_line_parts(t, ctx)]
    screen(s, t, f'specialist-{i + 1}', '', status, log_rows(log, t, working))


def lazygit_view(s, t):
    lw = 50
    commits = [c for c in COMMITS if c[0] <= t][::-1]
    branches = [('main', '')] + [(SPEC[i][1], '↑1') for i in range(8) if t >= st_of(i) + 1.0 and i not in DONE
                                 or (i in DONE and t < DONE[i])]
    h = ROWS - 2
    panels = [('Status', 3), ('Files', 5), ('Local branches', 12), ('Commits', h - 3 - 5 - 12 - 3), ('Stash', 3)]
    r = 0
    for n, (title, ph) in enumerate(panels):
        on = title == 'Commits'
        s.box(0, r, lw, ph, GREEN if on else FG)
        s.put(r, 1, f'[{n + 1}]─{title}', GREEN if on else FG, bold=on)
        if title == 'Status':
            s.put(r + 1, 1, '✓ ', GREEN)
            s.put(r + 1, 3, 'demo-shop → main', FG)
        elif title == 'Files':
            s.put(r + 1, 1, 'No changed files', DIM)
        elif title == 'Local branches':
            for k, (b, ahead) in enumerate(branches[:ph - 2]):
                s.put(r + 1 + k, 1, '*' if b == 'main' else ' ', GREEN)
                s.put(r + 1 + k, 3, 'now' if b == 'main' else f'{1 + k % 4}m', DIM)
                s.put(r + 1 + k, 7, b, GREEN if b == 'main' else FG)
                s.put(r + 1 + k, 8 + len(b), ahead, YELLOW)
            s.put(r + ph - 1, lw - 10, f' {len(branches)} of {len(branches)} ', FG)
        elif title == 'Commits':
            for k, (_, sha, msg) in enumerate(commits[:ph - 2]):
                if k == 0:
                    s.fill(r + 1, 1, lw - 2, SEL)
                bg = SEL if k == 0 else None
                s.put(r + 1 + k, 1, sha, YELLOW, bg)
                s.put(r + 1 + k, 9, 'DS', CYAN, bg)
                s.put(r + 1 + k, 12, msg, FG, bg, maxw=lw - 13)
            s.put(r + ph - 1, lw - 10, f' 1 of {len(commits)} ', FG)
        r += ph
    mx, mw = lw, COLS - lw
    s.box(mx, 0, mw, h, FG)
    s.put(0, mx + 1, 'Patch', FG)
    sha = commits[0][1]
    subject, path, diff = DIFFS.get(sha, (commits[0][2], 'src/checkout/pay.ts', ['@@ -41,6 +41,9 @@']))
    lines = [(f'commit {sha}', YELLOW), ('Author: Demo Shop <dev@demo-shop.test>', FG),
             ('Date:   Thu Dec 10 15:21:07 2026', FG), ('', FG), ('    ' + subject, FG), ('', FG),
             (f'diff --git a/{path} b/{path}', FG, True), (f'--- a/{path}', FG, True), (f'+++ b/{path}', FG, True)]
    for k, l in enumerate(lines + [(d, CYAN if d.startswith('@@') else GREEN if d.startswith('+') else FG) for d in diff]):
        s.put(1 + k, mx + 2, l[0], l[1], bold=len(l) > 2, maxw=mw - 4)
    s.put(ROWS - 2, 0, 'Checkout: <space> | Merge: M | Rebase: r | Push: P | Pull: p | Keymap: ?', BLUE)


TASKS_OUT = [
    ('head', 'demo-shop · 15:24 · tasks in progress: 5'),
    ('blank', ''),
    ('plain', '| Task                        | Specialists  | Branch             | ETA    | State     |'),
    ('plain', '|-----------------------------|--------------|--------------------|--------|-----------|'),
    ('plain', '| heart button on ProductCard | specialist-3 | feat/heart-button  | ~15:50 | working   |'),
    ('plain', '| /wishlist page              | specialist-4 | feat/wishlist-page | ~16:10 | working   |'),
    ('plain', '| e2e tests for wishlist      | specialist-6 | test/wishlist-e2e  | ~16:20 | working   |'),
    ('plain', '| copy: empty state, toasts   | specialist-7 | copy/wishlist      | ~15:45 | working   |'),
    ('plain', '| changelog + docs            | specialist-8 | docs/wishlist      | ~16:30 | working   |'),
    ('blank', ''),
    ('plain', 'Free: specialist-1, specialist-2, specialist-5'),
]


def terminal_view(s, t):
    """The owner's own shell in the project folder: tab 10, Terminal."""
    prompt = [('~/repos/demo-shop', CYAN, False), (' main', MAGENTA, False), (' ❯ ', GREEN, True)]
    cmd = 'tunedteam tasks'
    typed = cmd[:int(len(cmd) * max(0, min(1, (t - TERM_TYPE_A) / (TERM_TYPE_B - TERM_TYPE_A))))]
    c = s.line(1, 0, prompt)
    s.put(1, c, typed, FG)
    if t < TERM_OUT:
        if int(t * 2) % 2 == 0:
            s.put(1, c + len(typed), '█', FG)
        return
    for k, (kind, text) in enumerate(TASKS_OUT):
        s.put(2 + k, 0, text, DIM if kind == 'head' else FG)
    r = 3 + len(TASKS_OUT)
    c = s.line(r, 0, prompt)
    if int(t * 2) % 2 == 0:
        s.put(r, c, '█', FG)


def tab_bar(s, t):
    """tmux's status line, as tab_bar() in bin/tunedteam sets it: no index on the director, a dot plus S-N for a
    specialist, index and name for the rest, the owner's shell shown as Terminal; the tab in front in bold."""
    r = ROWS - 1
    s.fill(r, 0, COLS, BARBG)
    now = active(t)
    tabs = [('director', None, 'director')] + [(f'specialist-{i + 1}', i, f'S{i + 1}') for i in range(8)] + [
        ('lazygit', None, '9 lazygit'), ('shell', None, '10 Terminal')]
    c = 0
    for k, (name, i, label) in enumerate(tabs):
        if k:
            s.put(r, c, ' | ', DIM, BARBG)
            c += 3
        on = name == now
        if i is not None:
            s.put(r, c, '●', dot(i, t), BARBG)
            c += 2
        s.put(r, c, label, '#ffffff' if on else FG, BARBG, bold=on)
        c += len(label)
    right = 'Ctrl-b w: all windows'
    s.put(r, COLS - len(right) - 1, right, DIM, BARBG)


def window_chrome(ui, t):
    """The terminal window's title bar: traffic lights and tmux's title (set-titles-string)."""
    ui.append(['r', 0, 0, W, TOP, TITLEBG])
    for k, col in enumerate(('#ff5f57', '#febc2e', '#28c840')):
        ui.append(['o', 14 + k * 20, 8, 12, col])
    now = active(t)
    title = f'demo-shop · {now}' if now == 'director' else 'Terminal' if now == 'shell' else now
    ui.append(['t', W / 2 - len(title) * 3.6, 7, title, TITLEFG, 13, True])


def frame(t):
    s = Screen()
    now = active(t)
    if now == 'director':
        director_view(s, t)
    elif now == 'lazygit':
        lazygit_view(s, t)
    elif now == 'shell':
        terminal_view(s, t)
    else:
        specialist_view(s, int(now[11:]) - 1, t)
    tab_bar(s, t)
    window_chrome(s.ui, t)
    return {'g': s.runs(), 'ui': s.ui}


if __name__ == '__main__':
    frames, last, refs = [], None, []
    for k in range(int(END * FPS)):
        f = frame(k / FPS)
        key = json.dumps(f)
        if key != last:
            frames.append(f)
            last = key
        refs.append(len(frames) - 1)
    refs += [refs[-1]] * int(HOLD * FPS)
    json.dump({'W': W, 'H': H, 'ox': OX, 'oy': OY, 'cols': COLS, 'rows': ROWS, 'bg': BG,
               'frames': frames, 'refs': refs}, open(sys.argv[1], 'w'))
    print(f'{COLS}x{ROWS} grid, {len(refs)} frames, {len(frames)} unique')
