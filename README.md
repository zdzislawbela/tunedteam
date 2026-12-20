# Tuned Team

[![Tests](https://github.com/zdzislawbela/tunedteam/actions/workflows/tests.yml/badge.svg)](https://github.com/zdzislawbela/tunedteam/actions/workflows/tests.yml) [![Safe on Pro](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-pro.yml/badge.svg)](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-pro.yml) [![Safe on Max](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-max.yml/badge.svg)](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-max.yml) [![Safe on Team](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-team.yml/badge.svg)](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-team.yml) [![Safe on Enterprise](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-enterprise.yml/badge.svg)](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-enterprise.yml) [![API key](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-api-key.yml/badge.svg)](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-api-key.yml)

Run 2-10 tickets at once with a team of Claude Code sessions: a director you talk to and
specialists that each take a ticket to a merged branch.

- **director**: the only one you talk to. Turns what you want into tickets, hands them to
  the specialists, keeps order between them, handles handoffs and releases.
- **specialists**: each takes one ticket (code, design, copy, research) on its own branch
  and worktree, and is done when that branch is merged.

![The director splits one request into 8 tasks, specialists work in their own worktrees, the director merges one by one](docs/demo.gif)

The director opens a specialist per task, each on its own model and with only the plugins it needs, then merges them one at a time:

![The director picks a model and plugins per task, spawns two specialists and merges them one by one](docs/demo-spawn.gif)

A scripted demo on a made-up project: the director splits one request into tasks and picks a model for each,
a specialist takes its task through a worktree, the full check and "ready to merge", the director merges one by
one and asks you only what needs you, and the `Terminal` tab lists the tasks in progress.

## How one request flows

```mermaid
flowchart LR
  you(("you")) -- "what you want" --> director
  director -- "a task each" --> s1["specialist-1<br>own branch + worktree"]
  director -- "a task each" --> s2["specialist-2<br>own branch + worktree"]
  s1 -- "full check<br>(2 at a time)" --> check["tunedteam check"]
  s1 -- "ready to merge<br>branch + commit" --> director
  s2 -- "blocked: park,<br>take other work" --> state[("team state<br>tasks, findings,<br>parked")]
  director -- "merges one by one" --> main["main"]
  main -- "only when you say release" --> release["release"]
  director -- "only what needs you" --> you
```

You talk only to the director. Specialists talk to the director, not to you and rarely to each other; the
team's state lives in `~/.tunedteam/teams/<repo>/`, which `tunedteam status` and `tasks` read.

## Subagents or Tuned Team?

They do different jobs.

| | Subagent | Tuned Team specialist |
|---|---|---|
| Lives | one task, then ends | all day, across tasks |
| Belongs to | one Claude Code session; ends with it | its own session (tmux); goes on when the director restarts or your terminal closes |
| Context | fresh per task; only its report comes back | its own, kept between tasks, with a handover when it starts fresh |
| You talk to it | no | through the director; you can open its tab |
| Ends with | a report to the parent session | a merged branch |
| Blocked | — | parks the task and takes other work |
| Team state | — | `tunedteam status`, `tasks`, `findings`, parked tasks |

This is how we built it and what we aim for, not a measured comparison or a guarantee.
Subagents are likely cheaper for short tasks; we measured Tuned Team only against one
plain session (see [What it costs](#what-it-costs)).

The **director** keeps order: who takes which ticket, handoffs between specialists, checks
before merge, and the release.

The two work together. The director gives read-only work to its own subagents: a lookup, which
files a task will touch, a review of a diff before merge or release. Whatever edits files goes to a
specialist. Subagents run on Sonnet unless a model is named, show under their window in
`tunedteam status`, and cannot run the team commands that act for their window (`restart`, `done`,
`report`, `park`).

Tools that shape how one piece of work gets done, such as superpowers (brainstorm, plan,
execute with subagents), work inside a specialist's ticket. Layers, not competitors: Tuned Team
runs many tickets side by side; such a tool runs one ticket well.

Two levels on purpose: following Anthropic's "Building effective agents" (start simple,
add a layer only when it measurably helps), and an earlier measurement where a middle
layer of managers cost 2-3x the tokens per commit for about 14% more commits.

## Install

```sh
brew install zdzislawbela/tap/tunedteam
```

Homebrew brings tmux along. Claude Code is installed separately
(`brew install --cask claude-code`). Update with `brew upgrade tunedteam`; what each version
brings is in [CHANGELOG.md](CHANGELOG.md). Works in any
terminal (Terminal, Ghostty and others).

To work on Tuned Team itself instead: clone this repo and run `./install.sh`, which links
`bin/tunedteam` into `~/bin` (needs `tmux`, `claude`, `python3`, `git`).

## Several repos in one team (e.g. a UI and its backend)

At start, after the account, `tunedteam` asks "Connect other repos to this team?". Say yes and tick
the other repos (Space ticks, Enter confirms); the list holds the repos found in `~/repos` (a few
levels deep) and "Other folder…". The answer is remembered per project. Start the team in the repo
you work on most: a frontend developer starts in the UI repo and connects the backend, a backend
developer starts in the backend and connects the UI.

Every agent can then read and change the connected repos (`claude --add-dir`), creates worktrees
in them with `tunedteam worktree --repo <path> <branch>`, and `close-all` checks all of them for
unmerged work. How to run each repo locally belongs in that repo's CLAUDE.md or README: the agents
read it. Something only one copy can run on the Mac (a docker compose stack, a database) gets one
owner at a time, named by the director.

## Two Claude accounts (e.g. work and private)

Claude Code keeps an account in a config folder: `~/.claude` by default, any other
folder through `CLAUDE_CONFIG_DIR`. One-time setup of a second account:

```sh
CLAUDE_CONFIG_DIR=~/.claude-priv claude
```

Log in inside it (`/login`, pick the private account), then exit. From then on
`tunedteam` lists both accounts at start with their email and plan, and remembers
your choice per project. Name extra folders `~/.claude-<something>` and they are found
on their own.

Optional, so plain `claude` in a terminal also picks the right account by folder
(in `~/.zshrc`):

```sh
autoload -U add-zsh-hook
_claude_profile() {
  if [[ $PWD == $HOME/repos/priv* ]]; then export CLAUDE_CONFIG_DIR=$HOME/.claude-priv
  else unset CLAUDE_CONFIG_DIR; fi
}
add-zsh-hook chpwd _claude_profile; _claude_profile
```

## Database and deploy tools (MCP)

At start you choose how agents may use database and deploy tools from your MCP servers
(Supabase, Neon, Vercel and others):

- **ask** (default, the safe choice): agents read freely; every tool that writes, migrates,
  deploys or deletes (`execute_*`, `apply_*`, `run_sql*`, `deploy_*`, `delete_*`, `drop_*`,
  `insert_*`, branch merge/reset/rebase, on any server) is on Claude Code's ask list, so you
  approve each call in that window. This holds in auto mode too. Agents also save the change
  as a file in the repo and show you the exact SQL first. Specialists get these tools denied,
  so their changes go through the director. The common database CLIs run through Bash get the
  same treatment: `psql`, `mysql`, `mongosh`, `supabase db`, `prisma migrate` / `db push`,
  `drizzle-kit push` / `migrate`, `knex migrate`, `sequelize db:migrate` (also through `npx`,
  `pnpm`, `bunx`, `yarn`).
- **full**: agents really do everything on their own, without asking: writes, migrations,
  deploys, deletes. Your job is to point the team at **staging**, never production: the
  database and deploy target the team works on is treated as staging, whatever its name.
  Before SQL that changes data, agents take a backup (or write down the SQL that restores
  it); after it, they run the tests. At start, picking full shows this and asks you to confirm.

The ask list and the deny list are a layer, not a guarantee: they match tool names and
command prefixes only. An MCP tool whose name is not in the list above, a script, an alias or
another client gets past them. **The only hard guarantee is a read-only database user** in
the team's env (`.env.local`, the MCP server's connection string). If your MCP server has a
read-only mode (Supabase does), connect it read-only for the team.

## Paid API key vs subscription

With `ANTHROPIC_API_KEY` in the environment, Claude Code may bill the API instead of
your Max or Pro plan. On an account with a subscription, every Tuned Team window starts
without that variable, so the windows run on the plan and the agents' commands cannot
pick the key up. `tunedteam` also warns at start when it finds the key in your shell or
in the project's `.env*` files, and the team rules tell agents to run their own AI work
(tests, scoring, simulations) through `claude -p` or subagents, and the paid API only with
your yes. Project scripts that read the key from `.env.local` themselves are outside
Tuned Team's reach: block them in the project (see your AGENTS.md).

## Which accounts it is safe on

Every push runs one check per Claude account type ([tests/test_accounts.py](tests/test_accounts.py)); the badges
at the top show the result. A fake `claude` answers `auth status` as that account type, and each window's command is
really started, with `ANTHROPIC_API_KEY` exported in the shell and in `.env.local`, to see what Claude Code would get.

| Account | What is checked | Safe means |
|---|---|---|
| Pro, Max, Team, Enterprise | the plan is read right; `auth status` never sees the key; no window (director, specialists) gets `ANTHROPIC_API_KEY`; no warning | everything runs on your plan, nothing is billed to the paid API |
| API key (Console) | the windows keep the key; the start warns that it costs money and names where the key came from | you pay per token, and you are told so before anything starts |
| any | windows run on the account you picked (`~/.claude` or `~/.claude-*`), never on a `CLAUDE_CONFIG_DIR` left in tmux; a logged-out account logs in first or opens no window | work and private never mix |

Not checked: Bedrock and Vertex (`CLAUDE_CODE_USE_BEDROCK`, `CLAUDE_CODE_USE_VERTEX`), and project scripts that
read the key from `.env.local` themselves (see [Paid API key vs subscription](#paid-api-key-vs-subscription)).
Run it locally: `python3 -m unittest tests.test_accounts`, or one account with `TUNED_ACCOUNT=max`.

## Use

Anywhere:

```sh
tunedteam
```

The first question is the project folder: the current one (if it is a git repo), then
projects you ran a team in, then repos in `~/repos`, or any folder you type.

Every question is a numbered step: a title, one line saying what it decides, and a list you pick from with
the arrow keys and Enter, as in Claude Code (a digit jumps to an option, Esc cancels). An answered step folds into one line (`✓ Most specialists: 6`), so the answers so far
stay on screen. It lists your Claude accounts (`~/.claude`, every `~/.claude-*` folder and your own
`CLAUDE_CONFIG_DIR`, e.g. work and private), asks which one to use (with one account it
skips the question) and logs it in first if needed, so no window opens on a
logged-out account. Then it asks for the most specialists open at once (6 by default), the highest model the
director may pick (see [Models](#models)), whether the Mac stays awake,
database rights, and whether the director says its questions aloud. The director
answers in the language you write in; agents write to each other in English. Then the director opens and you talk to it (tab 0). The team starts with no specialists: the director opens one per task, up to your limit. The last tab, `Terminal`,
is a plain terminal for you in the project folder, for when you have to type something yourself.
"Keep the Mac awake" runs `/usr/bin/caffeinate -i -d` for as long as the team runs: no system or display sleep, no tab, and it ends when the team closes.
Tabs of your own go in `~/.tunedteam/tabs`, one per line as `name: command` (e.g. `logs: npm run logs`):
each opens as a shell with the command typed in, so your aliases work.
All names are in English (`director`, `specialist-N`, `shell`): they are the tab names and
the names commands take. Agents write to each other at `<team>.<name>` (e.g. `myapp.director`),
so teams in different projects never mix; `tunedteam teams` lists the running teams. The team
is named after the project folder; a second project with the same folder name gets `-2`.

Tabs can be clicked. tmux keys: `Ctrl-b w` all windows, `Ctrl-b c` one more terminal of your own, `Ctrl-b 0` the director, `Ctrl-b n` / `p` next / previous,
`Ctrl-b d` detach (the team keeps running; `tunedteam` again attaches).

Each team has its own skin, asked at the start: the tab bar in the theme's color (after Slack's themes:
Aubergine, Lagoon, Jade and more) and a dark shade of it as the background, so it is plain which team a
window belongs to. A new team gets the first skin no other team uses. tmux paints it, so it works in any
terminal, Terminal included; a terminal without 24-bit color shows tmux's nearest of its 256 colors.

Every window shows `model │ ctx %`,
the context turning yellow and red as the window nears its restart point (director ~20%,
specialists ~30%). A specialist shows three lines: its name, task and ETA with the model, context and tunedteam
version at the edge; where it works (`⎇ repo · branch · worktree folder`, with `(+1)` when it has more worktrees
open; the team's repos while it has none); and the Mac. The director has
`repo version branch │ model │ ctx %` as the top line; below it a line about the Mac: a grey `● Mac ok · swap 0.0 GB`, or
only what needs you, with what to do (`▲ 5 dev servers (Node 3, Python 1, Go 1; limit 4): stop 1`, `▲ CPU 160%`, and RAM only when
macOS itself is short of memory or swaps: `▲ RAM 44/48 GB, swap 3.2 GB · most RAM: Google Chrome 9 GB, VM 6 GB,
claude 8 GB: close what you do not need`), measured at most every 10 s, and next to it your plan's use
(`plan 5h 94% until 23:10 · week 41% until Mon 09:00`, yellow from 80%, red from 90%; for you only, no window
slows down); and at the bottom the tunedteam version and what you can
say to it ("tasks", "status", "add a specialist", "test and fix", "release", "close the team").

The tab bar shows who works: `director | ● S1 | ● S2 | …`, the dot green while a specialist works, red while it
waits for you (a question or a permission prompt), grey when idle, refreshed every 5 s.
Put a command in `~/.tunedteam/statusline` to show its first
line there too, e.g. deploys on Vercel: it runs in the project folder, in the background, every
5 minutes.

## Rules

The full rules are in [roles/](roles/): `team.md` for everyone, `director.md`, `specialist.md`.
Some are enforced by tunedteam, the rest are instructions the agents follow:

| Rule | Enforced by |
|---|---|
| a task ends merged, with its worktree and branch gone, before the window starts fresh | `tunedteam done` refuses until then |
| at most 2 full checks at a time | `tunedteam check` waits or exits 3 |
| database writes, migrations and deploys need your yes ("ask" mode) | Claude Code's ask list (director) and deny list (specialists), for listed MCP tool names and DB CLIs only; a read-only DB user is the hard limit |
| nothing closes while work is unmerged | `close-all` needs `--force` |
| a window starts fresh past its restart point (director ~20%, specialists ~30%) | a hook tells the window when it passes it (the model can't see its own status line); the restart itself is done by the agent |
| one task per specialist, one branch per task, every task on its own files | the role |
| at most 4 dev servers, headless browsers | the role |
| release only when you say "release"; the director never releases on its own | the role, and the control mode in every prompt |
| a specialist never merges on its own: it sends "ready to merge", waits for the director's go, and the director lets one merge at a time | the role |
| messages only when the receiver must act, no "ok" or "thanks" | the role |
| nobody holds a blocked task: after about a minute without your answer, or after "goodnight", the task is parked and the specialist takes other work; your questions wait for you in one list | the role, `tunedteam park` |
| no specialist waits for you: questions go to the director, who decides; what only you can give comes in one message, with a fix that stops it coming back | the role, `tunedteam allow` |

## When there is nothing to do

The team waits for your tasks. Say "test and fix" to the director for **test and fix**: the
director gives free specialists a sweep each (UI screens, behavior and edge cases, API, performance,
architecture). A sweep fixes nothing: every problem goes to `tunedteam findings`. Open findings go out as
fix tasks, most severe first, and the split follows the queue: under 3 open, the free specialists sweep;
3 to 10, at most one sweeps; over 10, everybody fixes. A finding that needs the architecture changed comes
to you as one decision. Sweeps use your plan while you are away: pick it when you want that. Past 80% of
your plan's 5-hour or weekly limit the sweeps stop until it resets. Say "test and fix" or "wait" to the
director to switch while the team runs (`tunedteam idle test|wait`); a new start waits again.

## Releases

The director releases only when you say "release", all merged commits together: every release is a deploy,
and a release per merge fills the hosting's deployment storage. You push by hand; the director gives you the exact
command. Finished branches are merged into the base branch through the director, one at a time.

## Scheduled commands

Commands to run every day go to launchd, not to a Claude session: no tokens, and they keep
running with the team closed or the Mac restarted. The first start offers to update Claude Code
every morning when it came from Homebrew.

```sh
tunedteam schedule                                        # list: when, on/off, last run, exit code
tunedteam schedule add claude-update 07:00 brew upgrade --cask claude-code
tunedteam schedule run|log|off|on|rm claude-update
```

Each runs in a login shell (your PATH), its output in `~/.tunedteam/schedule/NAME.log`. The
director uses the same command when you ask for something recurring.

## Commands the agents use

| Command | What it does |
|---|---|
| `tunedteam --version` | the installed version (in a git checkout also commits past the release) |
| `tunedteam tasks` | the tasks in progress, with the specialists, branch, ETA and state of each |
| `tunedteam log [NAME] [-n N] [-f]` | the windows' last tool calls, oldest first (all, or one window; `-f` keeps printing new ones): what each agent ran, edited, read and sent; a subagent's calls are marked `NAME ↳ TYPE`. One file per window in `~/.tunedteam/teams/<repo>/log/`, at most ~10 MB each |
| `tunedteam schedule …` | commands run every day by launchd: list, add, run, log, off, on, rm |
| `tunedteam --inside-out` | how it works under the hood and why, also in [INSIDE-OUT.md](INSIDE-OUT.md) |
| `tunedteam status` | team table: who works, who waits for the owner, context, RAM, ETA; each window's running subagents in a row under it |
| `tunedteam report start\|eta\|done` | a specialist writes its state into the table |
| `tunedteam allow [RULE.. \| --env TEXT]` | permission rules (e.g. `'Bash(npm run dev*)'`) or a note for auto mode's classifier (`--env "QA is the team's staging"`) for every window of the team, so a block does not come back; each window picks it up when it starts fresh. Every window already tells auto mode that it is part of a team and which repos are yours. No arguments: list |
| `tunedteam findings [add TEXT \| take ID \| close ID [NOTE]]` | the team's queue of problems found: specialists add what they find outside their task, the director gives open ones as fix tasks. No arguments: list. `tunedteam status` shows how many are open |
| `tunedteam idle [test \| wait]` | what the team does with nothing to do: test and fix, or wait for you. No arguments: show the mode |
| `tunedteam park "WAITS FOR"` / `unpark N` | a blocked task is put aside, not held: its branch and worktree stay, it goes on the parked list in `tunedteam tasks`, and the window takes other work; `unpark N` takes it back |
| `tunedteam worktree [--repo PATH] BRANCH [BASE]` | new branch + worktree in `<repo>-worktrees.noindex/` next to the repo (`--repo`: a connected repo) (Spotlight skips `.noindex` folders), node_modules cloned, .env.local linked to the main checkout's |
| `tunedteam owner-run < commands` | saves commands the owner has to run as a script and prints one string without spaces in the project folder (`~/repos/myapp/.run/7`, kept out of git): double-click it, copy, paste into the shell tab or after `!` in a window |
| `tunedteam check [--timeout S] [--force] CMD` | runs the full check once one of the 2 machine slots is free (exit 3: no slot, nothing ran); skips it when the same command already passed on the same clean tree (`--force` runs it) |
| `tunedteam worktrees [prune]` | the team's worktrees: owner, branch, state and age; `prune` removes only the merged, clean and unused ones with their branches |
| `tunedteam done [--force]` | task merged: the window restarts with a fresh context; refuses while a worktree this window made or its branch is still there (`--force`: the work went to another window) |
| `tunedteam add [--model M] [--plugins A,B] ["TASK"]` | opens a specialist and gives it the task; refuses above your limit. `--plugins`: only those plugins are on in its window |
| `tunedteam skills` | the plugins and skills a specialist can be given |
| `tunedteam restart NAME\|self` | restarts a window with a fresh context; first waits for its running subagents, at most 10 minutes |
| `tunedteam model [specialist-N fable\|opus\|sonnet]` | restarts a specialist on that model until its `tunedteam done`; no arguments: the team's model, then each window's |
| `tunedteam model team opus\|sonnet` | changes the team's model: free specialists restart on it, busy ones switch at their `tunedteam done` |
| `tunedteam close-all [--force]` | lists unmerged work; with none (or `--force`) closes every window |
| `tunedteam off` | for the owner, in the project folder: lists unmerged work (it stays on disk) and closes the team after a yes |

`statusline`, `speak`, `ctx-check`, `pre-tool` and `subagent` are Claude Code hooks; they are passed to each window with
`claude --settings`, so your own `settings.json` stays untouched.

## Compared with other tools

How Tuned Team differs from tools people use to run many coding agents. Mostly an
opinion from reading the tools' pages and reviews (October 2026), not a benchmark.

| Tool | What it is | Who splits the work | Each task isolated | Notes |
|---|---|---|---|---|
| **Tuned Team** | terminal (tmux), one command | the agents: the director hands out and checks the work; you talk only to the director | git worktree per task | roles, quality gate before merge, machine limits (2 checks, 4 dev servers), read-aloud |
| Claude Squad | terminal (tmux) with a session switcher | you: you prompt each agent and review each diff | git worktree per session | session manager, no coordination between agents; AGPL-3.0 |
| Claude Code agent teams | built into Claude Code, experimental | a lead agent | worktree support | off by default; more tokens than subagents |
| Claude desktop app (nested sessions, projects; "Claude 2.0") | Anthropic's desktop app | a main session starts sub-sessions that report back to it; you can pin one session to ask what the others wait on | not described | sub-sessions are chats you can open and need the computer awake; cloud projects keep working with the laptop closed, on Anthropic's servers |
| VS Code + Claude Code panels | Electron editor | you | your own scripts | every panel is drawn by one window process |
| Cursor 3 (Agents Window) | Electron editor (VS Code fork) | you | worktree per agent | same Electron model as VS Code; paid plans |
| OpenAI Codex app | desktop app | you | built-in worktrees | another model and plan |
| Conductor | Mac app | you | worktree per workspace | GUI around worktrees: chat, diff, checks, PR |
| workmux, dmux | small terminal tools | you | worktree per task | windows and worktrees only |

In short: the window-and-worktree layer is the same everywhere (tmux or an app around
git worktrees). What Tuned Team adds is the coordination: agents hand out and check the
work, so one person can run 16 of them without switching between windows.

## How it works

Technical map of processes, tmux, files and failures: [docs/architecture.md](docs/architecture.md).

- Roles: `roles/team.md` (rules for everyone) plus `roles/director.md` or
  `roles/specialist.md`, passed with `--append-system-prompt-file`.
- The director's handover before a fresh start goes to `~/.tunedteam/teams/<repo>/handover.md`.
- State per team: `~/.tunedteam/teams/<repo>/` (answers, reports, generated prompts and settings).
- Every agent is a Claude Code session in its own tmux window, so the team keeps running when you
  close the terminal. tmux is an implementation detail: any terminal multiplexer would do.
- tmux runs its own server (`tmux -L tuned`) with `tmux.conf` from this repo, so your own tmux is untouched.
- Every window starts in auto mode. Speaking aloud uses macOS `say`, with a Polish voice
for text with Polish letters.

## Models

The director always runs on Opus. The director picks the model of every specialist, task by task.
`tunedteam model team sonnet` (or `opus`) changes it for a running team: free specialists restart on it at
once, busy ones keep theirs until their `tunedteam done`.

The director also picks a model per task before handing it out: Sonnet for simple work (changelog, docs,
copy, screenshot retakes, cleanup, small UI fixes), Opus for live or realtime features, the database,
security and logic across many files. It switches only a free specialist, with
`tunedteam model specialist-N sonnet|opus`; a busy window never restarts just to change its model.

Fable, the largest model, goes to one specialist for one task, and only when you pick it at start as the highest
model. The director then uses it on its own for a task that needs it (an architecture decision, a change across
several repos, a task a specialist sent back as a blocker after 3 rounds without gain).

The switch is `tunedteam model specialist-N fable`: the window restarts on Fable, keeps it over restarts,
and returns to the team's model at its `tunedteam done`. `tunedteam status` shows every window's model.

## What it costs

Tuned Team saves your time, not tokens. Measured on our own teams (October 2026, not a benchmark),
against one Claude Code session doing the same kind of tasks one after another:

- about 2x the output tokens and 1.4x the input tokens per changed line of code;
- in return, several tasks at once: 3 on average, 15 at the peak.

The extra goes on coordination: every message wakes its receiver over its whole context, and the
director reads the reports. The rules keep it down: messages only when the receiver must act, no
acknowledgements, and a check that already passed on the same tree is not run again.

To use less of your plan: Sonnet for the specialists (`tunedteam model team sonnet`), a lower limit of specialists, and a
plain session for a single small task.

## When not to use it

- One small task: a plain Claude Code session does it for less.
- Tasks that all change the same files: they wait for each other anyway.
- A project with no tests or checks: specialists merge on green, and with nothing to check,
  green says little.

## Limits

One laptop runs at most 2 full checks and 4 dev servers at a time, whatever the team size.
Each window is a full Claude Code session: many windows use memory and your plan's usage limits.

## Design decisions

- **Two levels, not three.** A director and specialists only. An earlier version had managers in between: 2 to
  3 times the tokens per commit for about 14% more commits, so the layer went.
- **tmux, not an editor.** Every agent is a plain `claude` process in a tmux window: the team keeps running
  when the terminal closes, any terminal works, and there is no window process drawing every panel. It started
  as a VS Code extension and moved to the terminal for these reasons.
- **One script, no daemon.** `bin/tunedteam` is a Python script that runs for a moment and exits; tmux and the
  agents are what keep running. Nothing to restart, nothing to crash in the background.
- **A worktree and a branch per task, merged one by one.** Agents never edit the same checkout, and the
  director merges in order, so a red check stops one branch, not the team.
- **Limits for one laptop.** At most 2 full checks and 4 dev servers at a time, because a laptop that swaps
  makes every agent slow.
- **Messages cost a turn.** Every message wakes its receiver over its whole context, so the rules allow a
  message only when the receiver must act; progress goes into the status table instead.
- **Enforce what a command can; say plainly what is only a rule.** `done`, `check`, `close-all` and the
  permission lists hold by code; the rest is the role prompt (see [Rules](#rules)).
- **The plan, not the API.** On a subscription, windows start without `ANTHROPIC_API_KEY`, so a team cannot run up an API bill by
  accident.

## How it was built

Tuned Team is built with itself. Its code, tests and docs were written by Claude Code agents (most commits
carry a Claude co-author line), working as a director and specialists on this repository and on the product it
was made for. The owner decides what it does, tries every version on real work, and reviews what goes in.
Rules that agents kept breaking became commands (`done` refusing unmerged work, `check` slots), which is why the
table above says which rules are enforced.

## License

MIT, see [LICENSE](LICENSE).
