# Rex as plumb's pane driver, in place of hc

Status: accepted 2026-12-05. The owner decided that plumb ends up on Rex alone (no long-term hc
support) and left the place of the wait helper to the agent, who chose `plumb-pane` in plumb.
Written from Claude Code sessions running inside Rex 1.0.1.

## Why

The owner is moving day-to-day work into Rex (superlogical, `rex` CLI 1.0.1). plumb's visible lanes
are wired to Herdr's `hc` only through the owner's config (`pane.driver = hc`,
`pane.session.env = HC_TERMINAL_ID`, `pane.launch`, `pane.wait`). Inside Rex, `HC_TERMINAL_ID` is not
set, so the pane route in `scripts/agent-route.py` is off and implementer work silently becomes an
in-process subagent the owner cannot watch. The session card still says "started in a new pane through
hc", which is wrong in that session.

pstack has no pane driver: Cursor shows its own subagents. What plumb takes from pstack is the
discipline (go deep first, parallel workers on worktrees, one worker-rules file, verify on base and
head). The visible lane is plumb's own answer to the UI Cursor gives pstack for free, so the driver is
plumb's to design; it is not an upstream item.

## What plumb already has

The core is driver-neutral. `docs/role-map.md` ("Observable terminal execution", "When the hook refuses
an Agent call") and `scripts/plumb-config.sh` speak of `pane.driver`, a managed-session marker, a launch
line and a wait line. No playbook names `hc`. Because the end state is one driver, the config keeps its
single-driver shape: switching is a config edit, not code.

## Phase 0 results (measured 2026-12-05, Rex 1.0.1, Claude Code 2.1.337)

- Agent state: `rex do -b B com.superlogical.terminal.program_status` returns `{"records": [...]}`.
  Programs report it themselves with OSC 7501. Documented states (`rex api describe` on that method):
  `idle`, `working`, `done`, `blocked` (waiting for the user; `kind` = `permission` / `question` /
  `auth`), `error`; unknown values are to be read as `idle`. The agent's record has no `id`; records with
  an `id` are its background tasks.
- Observed for a Sonnet lane: `idle` right after launch, then `working` (with `msg` naming the step),
  `done` at the end of each turn; `blocked` with `msg: answer: <question> (<choices>)` while an
  AskUserQuestion was open; after `rex send` into an idle agent, `done` stays up to ~1 s before
  `working`. A message sent while it works is queued by Claude Code.
- `rex events -s <session> --json` carries `block_event` / `program_status_changed` with the record.
- A closed or unknown block: `rex do` exits 3, `Error: block target ... not found`. A plain shell block
  returns `{"records": []}`.
- Launch: `rex run --focus=false --label lane-x -c <worktree> --json -- <cmd>` returns
  `.block_ids[0]`; a new worktree under the plumb checkout started without a trust prompt.
- Alert: Rex 1.0.1 lists no notification action on the Mac app client. The agent's `blocked` state is
  itself what Rex shows; `osascript -e 'display notification ...'` ran without error from a lane
  (whether it appeared on screen was not checked). Not solved; see phase 4.

## Plan

### Phase 1 (dropped)

Multiple drivers in one config. Not needed once the end state is Rex alone.

### Phase 2: `plumb-pane` (this branch)

`plumb-pane wait BLOCK... [--fresh] [--for S] [--interval S] [--json]` returns when an agent settles:
`done` 0, `blocked` 10, `error` 11, block closed 3, timeout 124. `plumb-pane status BLOCK...` prints the
current state. Text lines `<block>\t<state>\t<kind>\t<msg>`. Offline tests with a fake `rex`.

### Phase 2b: switch the owner's config (after a plumb release carries `plumb-pane`)

    pane.driver      = rex
    pane.session.env = REX_BLOCK
    pane.launch      = 'rex run --focus=false --label lane-<item> -c <worktree の絶対パス> --json -- <role.implementer> "<brief の絶対パス> を読んで、その通りに実行してください。"'
    pane.wait        = plumb-pane wait <block id>（入力を送った直後は --fresh）。exit 10 は本人への質問。

From then on, Herdr sessions lose the pane route (their Agent calls run as subagents). That is the
accepted cost of the move.

### Phase 3: what still assumes Herdr

- The owner's global instructions (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`) send Codex and OpenCode
  roles through `hc-role` "in Herdr Desktop sessions". Rex needs the same: a personal `rex-role`, or
  the instructions say `rex run --focus=false --label <role> -- plumb-ledger run -- codex ...`.
  Personal tooling: the owner's call where it lives.
- `plumb:lead`: one Rex window per lane in the queue's session; the ledger state on the block label
  (`rex block rename`).
- `plumb:verify-init` / `agents/verifier.md`: a CLI/TUI drive recipe on Rex (isolated block,
  `rex send` / `send-key`, `rex capture` as evidence, close only blocks it started). This is the
  "PTY or tmux harness" pstack's verification skill asks for.
- `scripts/doctor.sh`: when `pane.driver = rex`, check `rex whoami` answers and say whether
  `$REX_BLOCK` is set in this shell.

Done 2026-12-06: the owner's instructions use `rex-role` (personal tooling, `~/.local/bin`);
`plumb:lead` needs no code, since the pane route and `plumb-pane wait` already carry its lanes, and
`docs/role-map.md` now names the Rex label (`rex block rename`, measured: the block's `label` changes)
and says Rex has no alert; `plumb:verify-init` names a terminal block as a TUI drive; `scripts/doctor.sh`
checks both items above.

### Phase 4: the Herdr mods, only if still wanted

The plumb-trail panel and the PR-watch mod run in the Herdr app. Rebuild on Rex (`init.lua` actions,
custom events, labels) only for the one the owner names as missed. Alerts belong here.

## Follow pstack in parallel (independent of the phases above)

`NOTICE` records 0.15.48 (`005d8f6`, 2026-11-26). Upstream is 0.15.51 (`aa9d1df`, 2026-12-04).
`plumb-upstream-diff` lists: `skills/no-prose` (new, unrecorded in `docs/scope.md`),
`poteto-mode/playbooks/eval.md`, the `poteto-help` recipes (reframe), `docs/guide/06` and `09`, and the
`statechart` Lean 4 compilation (stays rejected, a runtime plumb does not carry). Moving the `NOTICE`
line forward stays a person's edit after reading.
