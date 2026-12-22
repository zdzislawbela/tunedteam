# Tuned Team

[![Tests](https://github.com/zdzislawbela/tunedteam/actions/workflows/tests.yml/badge.svg)](https://github.com/zdzislawbela/tunedteam/actions/workflows/tests.yml) [![Safe on Pro](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-pro.yml/badge.svg)](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-pro.yml) [![Safe on Max](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-max.yml/badge.svg)](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-max.yml) [![Safe on Team](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-team.yml/badge.svg)](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-team.yml) [![Safe on Enterprise](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-enterprise.yml/badge.svg)](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-enterprise.yml) [![API key](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-api-key.yml/badge.svg)](https://github.com/zdzislawbela/tunedteam/actions/workflows/account-api-key.yml)

Tuned Team runs 2-10 tickets at once with a team of Claude Code sessions. You talk to one of them, the
director. The director turns what you want into tickets and opens a specialist for each one. Every specialist
takes its ticket to a merged branch.

![The director splits one request into tasks, specialists work in their own worktrees, the director merges one by one](docs/demo.gif)

The director opens a specialist per ticket, each on its own model and with only the plugins it needs, and
merges them one at a time:

![The director picks a model and plugins per ticket, spawns two specialists and merges them one by one](docs/demo-spawn.gif)

## What it is

Tuned Team is a layer above Claude Code, not a replacement for it. Claude Code is the harness: in each window
it runs the agent loop, the tools, the permissions and the context. Tuned Team starts many of those sessions
and adds the rules of a team around them: a branch and worktree per ticket, a model and plugin set per
ticket, merges one at a time, limits on what the laptop runs at once, and the team's state on disk.

It is not a model, an agent loop or a window manager of its own. Today it runs Claude Code only, not Codex
or other agents.

## How it wraps Claude Code in tmux

`bin/tunedteam` is one Python script. It runs for a moment when you or an agent call it, and then exits. What
keeps running is tmux and the `claude` processes in it.

```text
tmux server "tuned" (its own socket and tmux.conf; your own tmux is untouched)
├── session "myapp"            one team per project folder
│   ├── window director        claude, the one you talk to
│   ├── window specialist-1    claude, opened by the director for a ticket
│   ├── window specialist-N    ...up to the limit you set
│   └── window shell           a plain terminal for you ("Terminal")
└── session "other-project"    another team, side by side
```

Every window is a plain `claude` process started roughly like this:

```sh
TUNED_TEAM=myapp TUNED_NAME=specialist-3 \
claude -n myapp.specialist-3 \
  --model sonnet \
  --permission-mode auto \
  --settings ~/.tunedteam/teams/myapp/settings/specialist-3.json \
  --append-system-prompt-file ~/.tunedteam/teams/myapp/prompts/specialist-3.md \
  --add-dir <connected repo> \
  -- "Task from the director: ..."
```

Each flag carries one part of the wrapping:

- **The prompt file** is built from [roles/](roles/): `team.md` for everyone, plus `director.md` or
  `specialist.md`, plus your answers from the start (language, database rights, models, release rule).
- **The settings file** is passed per window, so your own `settings.json` stays untouched. It sets the status
  line, the hooks (`ctx-check` after every tool call, `pre-tool` before Bash and Agent calls, `subagent` when a
  subagent starts or stops, `speak` for reading aloud), the ask or deny lists for database and deploy tools,
  a note for auto mode's classifier, and which plugins are on in this window.
- **The environment** tells every `tunedteam` command which window called it (`TUNED_TEAM`, `TUNED_NAME`). On a
  subscription the window starts without `ANTHROPIC_API_KEY`, so it runs on your plan.
- **The model and the first message** come from the director's `tunedteam add --model M --plugins A,B --mcp C,D "TASK"`.

Because the parent of every `claude` is the tmux server, the team keeps running when you close the terminal.
`tunedteam` again attaches to it. The technical map, with failures and files, is in
[docs/architecture.md](docs/architecture.md).

## Install

```sh
brew install zdzislawbela/tap/tunedteam
```

Homebrew brings tmux along. Install Claude Code separately (`brew install --cask claude-code`). Update with
`brew upgrade tunedteam`; [CHANGELOG.md](CHANGELOG.md) lists what each version brings. It works in any terminal.

To work on Tuned Team itself, clone this repo and run `./install.sh`. It links `bin/tunedteam` into `~/bin` and
needs `tmux`, `claude`, `python3` and `git`.

## Use

Run `tunedteam` anywhere. The start asks a few questions, each on one line with its answers beside it: ←/→ or a
digit move, Enter confirms and Ctrl-C cancels. Esc lists your answers: ↑/↓ and Enter change one, the others
stay; a second Esc returns to the question. An answered question folds into one line.

1. The project folder.
2. The Claude account to use, if you have more than one. A logged-out account logs in first.
3. Other repos to connect to the team, if any.
4. The most specialists open at once (6 by default).
5. The highest model the director may pick: Opus or Fable.
6. Whether the Mac stays awake while the team runs.
7. How agents may change the database and deploy: ask you first, or run some kinds alone on staging (data writes,
   migrations, deletes, deploys).
8. Whether the director says its questions aloud.
9. The team's skin, the color of its tab bar.

The team starts with the director only. The director opens a specialist per ticket, up to your limit. The
director answers in the language you write in; agents write to each other in English.

The tab bar shows `director | ● S1 | ● S2 | … | Terminal`. A specialist's dot is green while it works, red while
it waits for you and grey when it is idle. The tabs can be clicked. These tmux keys help:

| Key | What it does |
|---|---|
| `Ctrl-b w` | lists all windows |
| `Ctrl-b 0` | goes to the director |
| `Ctrl-b n` / `p` | goes to the next or previous window |
| `Ctrl-b c` | opens one more terminal of your own |
| `Ctrl-b d` | detaches; the team keeps running |
| `Ctrl-b Q` | closes this team after a yes, without the model and without tokens; other teams keep running |

Every window shows its model and how full its context is. The context turns yellow and red as the window nears
its restart point (about 20% for the director, 30% for a specialist). A specialist also shows its ticket, its
branch and worktree, and the state of the Mac. The director shows the state of the Mac and how much of your
plan is used.

Tabs of your own go in `~/.tunedteam/tabs`, one per line as `name: command`. A command in
`~/.tunedteam/statusline` shows its first line in the director's status line, refreshed every 5 minutes.

## Models

The director always runs on Opus and picks the model of every specialist, ticket by ticket. It picks Sonnet for
simple work (changelog, docs, copy, small UI fixes) and Opus for the database, security, realtime features and
logic across many files. It gives Fable to one specialist for one ticket, and only when you allowed Fable at the
start.

`tunedteam model specialist-N fable|opus|sonnet` restarts a free specialist on that model until its ticket is
done. `tunedteam model team opus|sonnet` changes the default for the whole team.

## Rules

The rules are in [roles/](roles/). Some are enforced by `tunedteam` itself, and the rest are instructions the
agents follow.

| Rule | Enforced by |
|---|---|
| A ticket ends merged, with its worktree and branch gone, before the window starts fresh. | `tunedteam done` refuses until then. |
| A specialist never merges on its own. It reports "ready to merge", waits for the director's go, and the director lets one merge at a time. | the role |
| The director releases only when you say "release". | the role, in every prompt |
| At most 2 full checks run at a time. | `tunedteam check` waits or exits 3. |
| Database writes, migrations and deploys need your yes in "ask" mode. | Claude Code's ask list (director) and deny list (specialists) |
| Nothing closes while work is unmerged. | `close-all` needs `--force`. |
| A window starts fresh past its restart point. | A hook tells the window; the agent restarts itself. |
| At most 4 dev servers run at a time. | the role |
| Agents send a message only when the receiver must act. | the role |
| A blocked ticket is parked, and the specialist takes other work. | the role, `tunedteam park` |

The ask and deny lists match tool names and command prefixes only, so a script or an alias can get past them.
The only hard guarantee for a database is a read-only user in the team's environment.

## Several repos, accounts and keys

**Several repos.** At the start you can connect other repos, for example a backend to its UI. Every agent can
then read and change them (`claude --add-dir`) and create worktrees in them with
`tunedteam worktree --repo <path> <branch>`. Start the team in the repo you work on most.

**Two Claude accounts.** Claude Code keeps an account in a config folder: `~/.claude` by default, any other
folder through `CLAUDE_CONFIG_DIR`. To add a second account, run `CLAUDE_CONFIG_DIR=~/.claude-priv claude` once
and log in. From then on `tunedteam` lists both accounts at the start and remembers your choice per project.

**A paid API key.** With `ANTHROPIC_API_KEY` in the environment, Claude Code may bill the API instead of your
plan. On a subscription every window starts without that key, and the start warns when it finds one in your
shell or in the project's `.env*` files. Project scripts that read the key themselves are outside Tuned Team's
reach. Every push checks this per account type (Pro, Max, Team, Enterprise and API key); the badges at the top
show the result, and [tests/test_accounts.py](tests/test_accounts.py) shows what is checked.

## Commands

The agents use these commands, and you can too.

| Command | What it does |
|---|---|
| `tunedteam status` | shows who works, who waits for you, context, RAM and ETA |
| `tunedteam tasks` | lists the tickets in progress with their specialist, branch, ETA and state |
| `tunedteam log [NAME] [-f]` | shows the windows' last tool calls |
| `tunedteam add [--model M] [--plugins A,B] [--mcp C,D] "TASK"` | opens a specialist with that ticket and only the plugins, skills and MCP servers it needs, up to your limit |
| `tunedteam skills` | lists the plugins, skills and MCP servers a window can be given |
| `tunedteam kit [NAME --plugins A --mcp B]` | adds to a window's kit and restarts it on the same conversation (no args: every window's kit) |
| `tunedteam worktree [--repo PATH] BRANCH` | creates a branch and a worktree next to the repo |
| `tunedteam check CMD` | runs the full check when one of the 2 slots is free, and skips it if it already passed on the same tree |
| `tunedteam report start\|eta\|done` | lets a specialist write its state into the table |
| `tunedteam findings` | keeps the team's queue of problems found outside a ticket |
| `tunedteam park "WAITS FOR"` / `unpark N` | puts a blocked ticket aside and takes it back |
| `tunedteam allow RULE` | adds a permission rule for every window of the team |
| `tunedteam done` | restarts a specialist fresh once its ticket is merged |
| `tunedteam restart NAME` | restarts a window with a fresh context |
| `tunedteam schedule …` | runs a command every day through launchd, with no tokens |
| `tunedteam close-all` / `tunedteam off` | closes the team; both list unmerged work first |

## Compared with other tools

**Subagents.** A subagent lives for one task inside one Claude Code session and returns a report. A specialist
lives all day in its own window, keeps its context between tickets and ends each ticket with a merged branch.
The two work together: the director gives read-only work to its own subagents, and whatever edits files goes
to a specialist.

**Claude Code agent teams.** Claude Code has its own [agent teams](https://code.claude.com/docs/en/agent-teams),
which are experimental and off by default. They can show each teammate in a tmux pane, but tmux there is only
the display. The difference is in the rules around the work:

| | Claude Code agent teams | Tuned Team |
|---|---|---|
| Model per agent | yes, fixed when it starts | yes, the director picks one per ticket |
| Skills and plugins per agent | no; teammates load your project's and user's skills | yes; a specialist gets only the plugins, skills and MCP servers the director picks |
| Permissions per agent | no; a teammate starts with the lead's mode | ask or deny lists per role |
| Files | shared; the docs advise splitting the work so teammates don't overwrite each other | a branch and worktree per ticket |
| Merging | not covered | one at a time through the director |
| A full context | not described | the window restarts fresh with a handover |
| Closing your terminal | in-process teammates stay stopped after a resume | the team keeps running |

This comes from the agent teams page (December 2026); it is not a measured comparison.

**Other tools.** Claude Squad, Conductor, Cursor's Agents Window, workmux and dmux also run many agents, each in
its own worktree. In those tools you prompt each agent and review each diff yourself. Tuned Team adds the
coordination: the director hands out the tickets and checks and merges the work, so you talk to one window.

## What it costs

Tuned Team saves your time, not tokens. On our own teams (October 2026, not a benchmark) it used about 2x the
output tokens and 1.4x the input tokens per changed line of code compared with one session doing the same kind
of tasks one after another. In return it ran 3 tasks at once on average, and 15 at the peak. The extra goes on
coordination, because every message wakes its receiver over its whole context.

To use less of your plan, run specialists on Sonnet, set a lower limit, and use a plain session for a single
small task.

## When not to use it

A plain Claude Code session is better for one small task. Tasks that all change the same files wait for each
other anyway. A project with no tests gains little, because specialists merge on a green check.

## Design decisions

- **Two levels, not three.** An earlier version had managers between the director and the specialists. It
  cost 2 to 3 times the tokens per commit for about 14% more commits, so that layer went.
- **tmux, not an editor.** The team keeps running when the terminal closes, and any terminal works. Tuned Team
  started as a VS Code extension and moved to the terminal for these reasons.
- **One script, no daemon.** Nothing runs in the background except tmux and the agents.
- **A worktree per ticket, merged one by one.** Agents never edit the same checkout, and a red check stops one
  branch, not the team.
- **Enforce what a command can.** `done`, `check`, `close-all` and the permission lists hold by code, and the
  [Rules](#rules) table says which rules are only instructions.

## How it was built

Tuned Team is built with itself. Claude Code agents wrote its code, tests and docs, working as a director and
specialists on this repository. The owner decides what it does, tries every version on real work and reviews
what goes in. Rules that agents kept breaking became commands, which is why the Rules table says what is
enforced.

## License

MIT, see [LICENSE](LICENSE).
