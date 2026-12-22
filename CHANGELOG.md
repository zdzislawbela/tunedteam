# Changelog

What each version of Tuned Team brings. Update with `brew upgrade tunedteam`.

## 0.2.50 (2026-12-22)

- `exit` in the shell tab closes it also right after a failed or cancelled command. Before, the tab stayed as a
  dead pane ("Pane is dead (status 130)"), and with it the team's tmux session and the Mac kept awake.
- A question with two answers (connect other repos, keep the Mac awake, Opus or Fable…) stands on one line:
  `Connect other repos   ❯ no   yes, pick them`, ←/→ move between the answers.
  Every question of the start does so, longer ones scroll sideways (‹ ›); the number of specialists is picked too.
- Esc no longer ends the start: it lists your answers with a ❯, ↑/↓ pick one and Enter changes it; the answers
  after it stay. A second Esc returns to the open question. Ctrl-C and q still cancel.
- Ctrl-C wipes the open question: the answers stay and one line says `✗ Cancelled. Nothing started.` The screen is
  never cleared, so what was in the terminal before stays.
- The database question says what it is about, and agents can run some kinds of changes alone: pick "agents run
  some alone", ↓ to the ticks (data writes, migrations, deletes, deploys), Space ticks. The rest still waits for
  your yes. A team started before keeps its all-or-nothing answer.
- The status lines stand in three columns (left, middle, right), and the Mac line shows meters: `RAM ▰▰▰▱▱ 20/32 GB
  · CPU ▰▱▱▱▱ 11% · GPU ▱▱▱▱▱ 8% · 65°C`. GPU and temperature come from `macmon` (`brew install macmon`, no sudo);
  without it the GPU comes from ioreg and there is no temperature. Alarms (swap and what holds the RAM, dev
  servers) stand in the middle.
- A specialist starts with only what its task needs. Given nothing, it gets no plugins, no skills of your account and
  no MCP servers (the project's skills and Claude Code's own stay). Before, a specialist the director opened without
  `--plugins` got all of them: 105 skills, 22 MCP servers, 677 tools and about 64k tokens in each request. With
  `--plugins superpowers --mcp supabase` it has 39 skills, 1 server, 53 tools and 34k tokens.
- `--plugins` takes whole plugins, also the ones synced from your claude.ai account (`design`, `learnings`), a single
  skill of a plugin (`superpowers:systematic-debugging`: the window gets a copy of the plugin with only that skill)
  and skills of your account (`docx`, `tuned-board`). `all` gives everything a specialist may have.
- `tunedteam add --mcp C,D` gives MCP servers: the project's, yours, and claude.ai connectors (`Figma`, `Gmail`…).
  The others are off in the window, a connector never signed in to included.
- vercel is the director's only: a specialist does not get it, not even with `all`. Deploys stay with the director.
- The director starts with vercel and the project's MCP servers instead of everything (54k tokens a request
  instead of 64k). `tunedteam kit director --mcp Gmail` widens it.
- `tunedteam kit NAME --plugins A --mcp B` adds to a window's kit (`--only` replaces it) and restarts the window on
  the same conversation (`claude --resume`), so a specialist that misses something keeps its work.
  `tunedteam kit` lists every window's kit.
- `tunedteam skills` lists the skills from claude.ai, your own skills and the MCP servers too, and marks vercel.

## 0.2.49 (2026-12-20)

- The team starts with the director alone. The director opens a specialist per task with
  `tunedteam add [--model M] "task"`, up to the limit you type at start (6 by default).
- The director always picks the model of each specialist; the start asks only for the highest one it may pick (Opus or Fable).
- Gone from the start: the lazygit tab, the specialists' model and the "nothing to do" question
  (`tunedteam idle` still switches test and fix).
- A specialist never merges on its own: it sends "ready to merge", waits for the director's go and reports
  "merged", so two merges never overlap.
- The director releases only when you say "release". The start no longer asks who decides on push and release.
- `tunedteam add --plugins A,B` starts a specialist with only those plugins on (the rest are off in its window,
  which keeps their skills out of its context); `tunedteam skills` lists what can be given. Plugins synced from
  your Claude account (`@synced`) are not in the list yet and stay on.
- The start's questions look like Claude Code's own: a ❯ on the row, numbered options, a line with the keys under
  the list; a digit jumps to an option and Esc cancels. The number and the full-rights questions fold into one line
  like the others, and the folder step no longer shows a double colon.
- README rewritten shorter, in full sentences: what Tuned Team is (a layer above Claude Code, which is the
  harness), how it wraps Claude Code in tmux (the server, the sessions, one `claude` per window and what each
  flag carries) in place of the request-flow diagram, and a comparison with Claude Code's own agent teams.
- Both demos: the input box and status lines sit at the bottom of the window, as in Claude Code; the old demo
  has no lazygit tab any more, and a specialist's status line matches the current one.
- `Ctrl-b Q` closes the team of the window you press it in after a y/n, with no model and so no tokens; other
  teams on the same tmux server keep running. `tunedteam close-session NAME` is what the key runs.
- A second demo, `docs/demo-spawn.gif`: the director picks a model and plugins per task, spawns specialists and
  merges them one at a time (`docs/demo/spawn.py` draws it; the rebuild steps are in its docstring).
- A specialist's status line keeps the model and context on the first line, next to its name and task; the
  tunedteam version moves to the line with the Mac.
- Fixed: Ctrl-C (or `q`) in a start question ended in a Python traceback; it now says "Cancelled. Nothing started."
  and exits with 130.
- Fixed: with connected repos, a window's first message was read as one more `--add-dir` folder.

- `tunedteam model team sonnet` (or `opus`) changes the team's model without a new team: free specialists restart
  on it at once, busy ones finish their task on the old one and switch at their `tunedteam done`. A Fable given for
  one task stays. `tunedteam model` shows the team's model on its first line, `tunedteam status` in its header.
- The director picks a model for each task: Sonnet for simple work (changelog, docs, copy, screenshot retakes,
  cleanup, small UI fixes), Opus for live features, the database, security and logic across many files. It
  switches a free specialist before handing the task over and never restarts a busy one for it. Running directors
  get the rule at their next restart.
- Context on Sonnet counts against its real 1M window, as on Opus, so a Sonnet specialist restarts at about
  300k tokens too. When Claude Code reports a smaller window for a Sonnet, that one counts.
- The owner's own shell tab is called `Terminal` in the tab bar and the window title (it was `shell · last
  resort`); commands still name it `shell`.
- Dev servers are counted by kind: Node (next, vite, nuxt, astro, npm/pnpm/yarn/bun dev or start, …), Python
  (uvicorn, gunicorn, flask run, manage.py runserver, fastapi, streamlit) and Go (go run, air). The alarm names them
  (`5 dev servers (Node 3, Python 1, Go 1; limit 4)`), `tunedteam status` shows them with the running Docker
  containers, which do not count against the limit.
- The limit of 2 full checks counts `tunedteam check` runs, whatever they run (npm, pytest, go test, make): it
  counted only `npm run check` before.
- GitHub Actions: the full test suite on macOS, and one check per Claude account type (Pro, Max, Team, Enterprise,
  API key) with its own badge in the README: on a plan no window gets `ANTHROPIC_API_KEY`, on an API key account
  the start warns that it costs money, and windows run on the account you picked.
- A new demo in the README shows the orchestration: tasks with a model each, worktrees, the full check, "ready to
  merge", the director merging one by one, and `tunedteam tasks` in the Terminal tab.

## 0.2.48 (2026-11-27)

- No plan brake: past 80% and 90% of the plan no window is told to stop sweeps, new tasks or subagents any more.
  The plan's use stays in view instead, at the bottom of every window: `plan 5h 94% until 23:10 · week 41%
  until Mon 09:00`, yellow from 80%, red from 90%. Running windows drop the brake rules from their prompts at
  their next restart.

## 0.2.47 (2026-11-26)

- The tab bar's dot comes first: `● S1 | ● S2 | …`. The "● 8 working ○ 3 free" line is gone from the status
  lines: it counted an open task as work even when the window stood still, so it disagreed with the dots, which
  show who works now.

- The RAM alarm no longer fires on "used" alone: macOS fills free RAM with caches on purpose, so 39/48 GB used
  is normal. It shows only when macOS reports memory pressure or swaps, and names the apps that hold the most
  RAM (`most RAM: Google Chrome 9 GB, VM 6 GB, claude 8 GB`), since team windows are rarely the cause. The Mac
  line always shows the swap: `● Mac ok · swap 0.0 GB`.

## 0.2.46 (2026-11-26)

- The director's status line: the tunedteam version comes first on the line of commands, and the team's repos
  on the first line are split by `│`, like the model and context next to them.

## 0.2.45 (2026-11-26)

- The director's status line shows the tunedteam version at the end of the line of commands, no longer on the
  first line next to the context.

## 0.2.44 (2026-11-26)

- More room on the tab bar: the director's tab reads just `director` (no index, no "· you talk here"), and the
  team's name is gone from the bar's left end; the status line above shows both.

## 0.2.43 (2026-11-26)

- Shorter tabs: a specialist's tab reads `S3 ●` instead of `3 specialist-3`, tabs split by ` | `, so a big team
  fits the bar. The dot shows its state, refreshed every 5 s: green works, red waits for you (a question or a
  permission prompt, the sandbox's too), grey idle. Windows keep their names (`specialist-3`) for commands and
  addresses. Running teams get the new bar within a few seconds, no restart needed.

- Database "ask" mode no longer gives full rights: the "full database rights" line is only in "full" mode, and
  the common DB-write commands (psql, mysql, mongosh, supabase db, prisma migrate, drizzle-kit, knex,
  sequelize; also through npx/pnpm/bunx/yarn) join the MCP write tools: the director asks, specialists are
  refused. A read-only DB user in the team's env is still the only hard guarantee.

- Database "full" mode no longer lets agents deploy: deploys follow the control mode.

- Prompt fixes: inside the team, team and role rules win over ask-first rules in the owner's CLAUDE.md (steps
  sent to the owner still wait for a yes); a restart waits for running subagents (up to 10 min); `.env.local`
  in a worktree is a link to the main checkout's, so an edit changes every worktree.

## 0.2.42 (2026-11-19)

- Teams in Claude Code's sandbox reach tmux: each window's settings allow the team's tmux socket. Before, the
  sandbox blocked it silently and `tunedteam done`, `restart` and `status` saw no windows ('No window
  "specialist-N"'). A blocked socket now shows tmux's error and the way out. Restart running teams to pick it up.

- Subagents are visible and kept in bounds. `tunedteam status` shows each running subagent under its window
  (type, what, minutes); `tunedteam log` marks their tool calls (`director ↳ Explore`). The context and plan
  warnings go to the window only, never into a subagent. A subagent gets the team's rules when it starts and
  cannot run `tunedteam restart|done|report|park`: it shares its window's name, so these would act for the whole
  window. `tunedteam restart` waits for the window's running subagents (at most 10 minutes) before it starts the
  window fresh.
- Subagents run on Sonnet unless the call or the agent's definition names another model.
- The director gives read-only work to subagents (lookups, which files a task touches, a diff review before
  merge or release) and everything that edits files to a specialist.
- The team's skin (tab bar and background color) works in any terminal, Terminal included: tmux paints it
  now. The start asks for it everywhere, not only in iTerm2.
- iTerm2's own setup is gone: no layout question, no native iTerm2 tabs (`tmux -CC`). iTerm2 shows the
  team like any other terminal, with the tmux tab bar at the bottom.

## 0.2.41 (2026-11-11)

- `tunedteam` attaches to a running team from a terminal that is already inside another tmux (the default
  `tmux`, an editor's terminal). Before, it ran `switch-client` there: it failed with "no current client", or
  moved another window that showed a team to this one.
- `tunedteam off`: the owner closes the folder's team. It lists the unmerged work, says it stays on disk, and
  closes after a yes. Agents keep using `tunedteam close-all`.

## 0.2.40 (2026-11-10)

- The start no longer recommends iTerm2 in other terminals. iTerm2 itself works as before.

## 0.2.39 (2026-11-10)

- Fable for one task. `tunedteam model specialist-N fable` restarts a specialist on Fable; the window returns
  to the team's model at its `tunedteam done`. The start asks when the director uses it: only when you ask,
  or also on its own for the tasks that need the largest model. The director stays on Opus.
- A specialist's status line has four lines: name, task and ETA with the model and context; its worktree
  (`⎇ repo · branch · folder`); the team; the Mac. `tunedteam status` has Model and Worktree columns.
- Context percent counts Fable against its 1M window.
- The start's questions are numbered steps with one line of explanation each; an answered step folds into
  `✓ title: answer`.
- New start step "Lazygit tab": this repo, this repo and the connected repos, or off.
- New start step "Keep the Mac awake": `caffeinate -i -d` for as long as the team runs.

## 0.2.38 (2026-11-02)

- With connected repos, the start asks whether each gets a lazygit tab. The default is no, because lazygit opens
  the repo's main checkout, not an agent's worktree. The team remembers the answer for its next start.

## 0.2.37 (2026-11-01)

- `tunedteam worktrees` shows every worktree of the team with its owner, branch, state and age.
  `tunedteam worktrees prune` removes only the merged, clean and unused ones with their branches. It keeps
  anything with uncommitted files, a running task or process, a parked task, or less than an hour old.
- `tunedteam done` now sees every worktree the window made, also after a second worktree or a restart.
  `tunedteam done --force` lets go of work handed to another window.

## 0.2.36 (2026-11-01)

- A killed window no longer disappears. It stays open with its exit code or signal (`signal=term`), and the
  death goes to `~/.tunedteam/pane-deaths.log` with the time, team and window. A clean exit closes the window
  as before. `tunedteam restart <window>` brings a dead window back.
- Agents stop a dev server by its listening port only, so they no longer kill browsers and tests connected to
  that port, or a teammate's server.

## 0.2.35 (2026-10-25)

- A brake on your plan. Past 80% of the 5-hour or weekly limit the team gives no sweeps, adds no
  specialists and uses only Haiku or Sonnet subagents; past 90% it starts no new tasks, running ones
  finish or park, and the director tells you once with the reset time. Back under 80%, work goes on.
  The director's Mac line shows it (`▲ plan week 83%: no sweeps`), `tunedteam status` shows the use.
- Say "test and fix" or "wait" to the director to switch what the team does with nothing to do
  (`tunedteam idle test|wait`). "test and fix" is on the director's line of things to say.

## 0.2.34 (2026-10-24)

- Nobody holds a blocked task. When a task waits for you (about a minute without your answer, or after
  "goodnight"), the specialist commits what it has, parks the task with `tunedteam park` and takes other
  work. Parked tasks are listed in `tunedteam tasks`; `tunedteam unpark N` gives one back once you answer.
- While you are away the director asks nothing more and keeps your questions for one short list.

## 0.2.33 (2026-10-24)

- New start question: what the team does when it has nothing to do. "Test and fix": free specialists
  sweep one area each (UI, behavior, API, performance, architecture) and only record problems; open
  findings go out as fix tasks. The split follows the queue: under 3 open, the free ones sweep; 3 to 10,
  at most one sweeps; over 10, everybody fixes. An architecture change comes to you as one decision.
- New `tunedteam findings`: the team's queue of problems found (add, take, close, list). It outlives
  restarts; `tunedteam status` shows how many are open. Specialists record problems outside their task
  there instead of fixing them on the side.

## 0.2.32 (2026-10-23)

- No specialist waits for you. Specialists send questions to the director, who decides on its own,
  product and technical choices included. What only you can give (a secret, a yes for production)
  comes in one message, each item with a fix that stops it coming back.
- The director makes sure each specialist can do its task before it starts: dependencies, .env,
  test accounts, tokens, a dev server slot, permissions.
- Fewer auto-mode refusals: every window tells auto mode it is part of a team and which repos are
  yours. After 3 refusals in a row auto mode stops for a human; this keeps windows from getting there.
- New `tunedteam allow`: a permission rule (`tunedteam allow 'Bash(npm run dev*)'`) or a note for
  auto mode (`tunedteam allow --env "QA is the team's staging"`) for every window of the team,
  approved once.
- Every task says how to check it is done (a test or a behavior); specialists merge only once it holds.
- This changelog. `release.sh` refuses a version without an entry here.

Earlier versions: see `git log`.
