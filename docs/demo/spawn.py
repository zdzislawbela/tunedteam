"""Scripted Tuned Team demo, part two: the director spawns specialists for a task, each with its own model and
plugins, and merges them one at a time. Same look as frames.py (it draws with its helpers).

Rebuild docs/demo-spawn.gif (macOS, needs ffmpeg):
    python3 spawn.py frames-spawn.json
    swiftc -O render.swift -o render && rm -rf out && mkdir -p out && ./render frames-spawn.json out 1
    ffmpeg -y -framerate 10 -i out/f%04d.png -vf "split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=none" ../demo-spawn.gif"""
import json, sys
import frames as F
from frames import (BG, BORDER, COLS, CYAN, DIM, DOT_IDLE, DOT_WORK, FG, GREEN, MAGENTA, ROWS, SEPS, VER, W, H, OX, OY,
                    YELLOW, Screen, log_rows, screen, status_line_parts, tool, wt)

FPS, END, HOLD = 10, 31.0, 3.0
REQUEST = 'Add a promo code field to checkout, and write the changelog for 1.5.'
TYPE_A, TYPE_B = 0.6, 3.4
PROMO = 'Promo code field in checkout'
CHANGELOG = 'Changelog for 1.5'
BRANCH1, BRANCH2 = 'feat/promo-code', 'chore/changelog'
OPEN1, OPEN2 = 11.8, 14.6            # when the tabs appear

DIRECTOR = [
    (3.5, 'user', REQUEST),
    *tool(6.6, 'Bash', 'tunedteam skills', 'superpowers: brainstorming, test-driven-development, verification-before-completion …',
          'design: ux-copy, design-critique, accessibility-review …', 'vercel: deploy, env, status …', gap=0.5),
    (8.7, 'say', 'Two tasks, two specialists, each with only what it needs:'),
    (9.3, 'plain', '  promo field: Opus, with superpowers and design (UI work)'),
    (9.8, 'plain', '  changelog: Sonnet, with superpowers only (a short text task)'),
    *tool(11.0, 'Bash', f'tunedteam add --model opus --plugins superpowers,design "{PROMO}: …"',
          '✓ Opened specialist-1 on opus with plugins: superpowers, design.', gap=0.8),
    *tool(13.8, 'Bash', f'tunedteam add --model sonnet --plugins superpowers "{CHANGELOG}: …"',
          '✓ Opened specialist-2 on sonnet with plugins: superpowers.', gap=0.8),
    (15.9, 'say', 'Both are working. I merge when they report, one at a time.'),
    (24.0, 'msg', f'specialist-2: ready to merge: {BRANCH2}, 7c2e9d1'),
    (24.3, 'msg', f'specialist-1: ready to merge: {BRANCH1}, a41f0be'),
    *tool(25.0, 'SendMessage', 'specialist-2, "go"'),
    (26.4, 'msg', 'specialist-2: merged 7c2e9d1'),
    *tool(26.8, 'SendMessage', 'specialist-1, "go"'),
    (28.2, 'msg', 'specialist-1: merged a41f0be'),
    (28.8, 'say', 'Both merged into main, one after the other. Say "release" when you want it out.'),
]

S1 = [
    (OPEN1, 'user', f'Task from the director: {PROMO}. Opus, plugins superpowers and design. Check: unit tests pass, field validates the code.'),
    *tool(17.4, 'Bash', f'tunedteam worktree {BRANCH1}', f'Worktree for {BRANCH1}: demo-shop-worktrees.noindex/promo-code', gap=0.4),
    *tool(18.4, 'Bash', 'tunedteam report start "~16:40" "Promo code field"', gap=0.3),
    *tool(19.2, 'Edit', 'src/checkout/PromoField.tsx', '+ 38 lines', gap=0.4),
    *tool(20.4, 'Bash', 'tunedteam check npm test', '✓ 42 passed', gap=0.8),
    (22.2, 'say', f'ready to merge: {BRANCH1}, a41f0be. Waiting for the director\'s go.'),
]
S2 = [
    (OPEN2, 'user', f'Task from the director: {CHANGELOG}. Sonnet, plugin superpowers. Check: lists every merged change since 1.4.'),
    *tool(21.6, 'Bash', f'tunedteam worktree {BRANCH2}', f'Worktree for {BRANCH2}: demo-shop-worktrees.noindex/changelog', gap=0.4),
    *tool(22.4, 'Edit', 'CHANGELOG.md', '+ 12 lines', gap=0.4),
    (23.4, 'say', f'ready to merge: {BRANCH2}, 7c2e9d1. Waiting for the director\'s go.'),
]
LOGS = {'director': DIRECTOR, 'specialist-1': S1, 'specialist-2': S2}

# who is on screen
CUTS = [(0, 'director'), (OPEN1 + 0.6, 'specialist-1'), (14.2, 'director'), (OPEN2 + 0.6, 'specialist-2'),
        (15.4, 'director'), (16.8, 'specialist-1'), (21.0, 'specialist-2'), (23.8, 'director')]


def active(t):
    return [w for at, w in CUTS if t >= at][-1]


def working(who, t):
    if who == 'director':
        return (('Planning', 3.5) if 3.5 <= t < 6.6 else ('Sending', 11.0) if 11.0 <= t < 14.6 else
                ('Merging', 24.0) if 24.0 <= t < 28.8 else False)
    if who == 'specialist-1':
        return ('Building', 17.2) if 17.2 <= t < 22.2 else False
    return ('Writing', 21.4) if 21.4 <= t < 23.4 else False


def status(who, t):
    ctx = min(24, 5 + int(t / 3))
    if who == 'director':
        hints = [VER, SEPS, ('say ', DIM, False)]
        for k, w in enumerate(('tasks', 'status', 'add a specialist', 'release', 'close the team')):
            hints += ([(' · ', DIM, False)] if k else []) + [(w, CYAN, False)]
        return [[('demo-shop', FG, True), (' 1.4.0', DIM, False), (' main', MAGENTA, False), SEPS,
                 ('Opus 5.5', DIM, False), SEPS, (f'ctx {ctx}%', GREEN, False)], status_line_parts(t, ctx), hints]
    n, task, eta, model, branch, open_t = (
        (1, PROMO, '~16:40', 'Opus 5.5', BRANCH1, OPEN1) if who == 'specialist-1' else
        (2, CHANGELOG, '~16:20', 'Sonnet 5.5', BRANCH2, OPEN2))
    ctx = min(18, 4 + int((t - open_t) * 1.2))
    left = [(who, FG, True), (' · ', DIM, False), (task, FG, False), (' · ETA ', DIM, False), (eta, FG, False)]
    right = [(model, DIM, False), SEPS, (f'ctx {ctx}%', GREEN, False)]
    gap = COLS - 4 - sum(len(x[0]) for x in left + right)
    where = [('⎇ ', DIM, False), ('demo-shop', FG, True), (' · ', DIM, False), (branch, MAGENTA, False),
             (' · ' + wt(branch), DIM, False)]
    mac = status_line_parts(t, ctx)
    gap2 = COLS - 4 - sum(len(x[0]) for x in mac + [VER])
    return [left + [(' ' * gap, FG, False)] + right, where, mac + [(' ' * gap2, FG, False), VER]]


def tab_bar(s, t):
    r = ROWS - 1
    s.fill(r, 0, COLS, F.BARBG)
    now = active(t)
    tabs = [('director', 'director', None)]
    if t >= OPEN1:
        tabs.append(('specialist-1', 'S1', OPEN1))
    if t >= OPEN2:
        tabs.append(('specialist-2', 'S2', OPEN2))
    tabs.append(('shell', '3 Terminal' if t >= OPEN2 else '2 Terminal' if t >= OPEN1 else '1 Terminal', None))
    c = 0
    for k, (name, label, born) in enumerate(tabs):
        if k:
            s.put(r, c, ' | ', DIM, F.BARBG)
            c += 3
        fresh = born is not None and t - born < 1.6          # a new tab flashes once
        if born is not None:
            busy = (name == 'specialist-1' and t < 24.3) or (name == 'specialist-2' and t < 24.0)
            s.put(r, c, '●', DOT_WORK if busy else DOT_IDLE, F.BARBG)
            c += 2
        on = name == now
        s.put(r, c, label, YELLOW if fresh else '#ffffff' if on else FG, F.BARBG, bold=on or fresh)
        c += len(label)
    right = 'Ctrl-b w: all windows'
    s.put(r, COLS - len(right) - 1, right, DIM, F.BARBG)


def chrome(ui, t):
    ui.append(['r', 0, 0, W, F.TOP, F.TITLEBG])
    for k, col in enumerate(('#ff5f57', '#febc2e', '#28c840')):
        ui.append(['o', 14 + k * 20, 8, 12, col])
    now = active(t)
    title = f'demo-shop · {now}' if now == 'director' else now
    ui.append(['t', W / 2 - len(title) * 3.6, 7, title, F.TITLEFG, 13, True])


def frame(t):
    s = Screen()
    who = active(t)
    typed = ''
    if who == 'director' and TYPE_A <= t < TYPE_B + 0.2:
        typed = REQUEST[:int(len(REQUEST) * min(1, (t - TYPE_A) / (TYPE_B - TYPE_A)))]
    screen(s, t, who, typed, status(who, t), log_rows(LOGS[who], t, working(who, t)))
    tab_bar(s, t)
    chrome(s.ui, t)
    return {'g': s.runs(), 'ui': s.ui}


if __name__ == '__main__':
    out, last, refs = [], None, []
    for k in range(int(END * FPS)):
        f = frame(k / FPS)
        key = json.dumps(f)
        if key != last:
            out.append(f)
            last = key
        refs.append(len(out) - 1)
    refs += [refs[-1]] * int(HOLD * FPS)
    json.dump({'W': W, 'H': H, 'ox': OX, 'oy': OY, 'cols': COLS, 'rows': ROWS, 'bg': BG,
               'frames': out, 'refs': refs}, open(sys.argv[1], 'w'))
    print(f'{COLS}x{ROWS} grid, {len(refs)} frames, {len(out)} unique')
