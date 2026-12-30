<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/plumb-banner-dark.png">
  <img alt="plumb — a handwritten wordmark with a plumb bob hanging from the letter l" src="assets/plumb-banner.png">
</picture>

# plumb

A Claude-first harness, with an additive Codex adapter, that makes discipline *namable*: every principle has a
name you can call it by, judgment is routed to a different model family than the
one that wrote the code, and **skipping is allowed but never silent** — a skipped
judgment pass leaves a visible `skip: <reason>` line.

## What it adds

plumb is self-contained: 27 playbooks covering the whole arc of a unit of work —
shaping it, planning it, running the plan task by task, fixing what breaks,
writing the tests, hardening deterministic gates, and landing the result. It depends on no other plugin.

- **Visible skip.** Non-trivial plumb work keeps one visible todo line for the
  judgment pass. That line closes one of two ways: the configured independent
  review runs, or the line carries an explicit `skip: <reason>`. A skip does not
  stop safe, authorized work, and it is never reported as independent
  verification — which makes the omission reviewable instead of invisible.
- **Judgment in another family.** The model that wrote the code is the worst
  reviewer of it: it shares the blind spots that produced the bug. plumb routes
  the adversarial pass to a different model family and treats a same-family-only
  verdict as unreviewed.
- **A principle index you call by name.** 25 principles, each with a
  name. A principle is read in full when its decision criterion applies, and
  cited alongside the specific decision it changed rather than narrated rule by
  rule. Naming turns "be careful" into something a reviewer can check. Each
  principle states *why it is hard to keep* — the mechanism that makes people
  and models break it — and how to tell afterwards whether it was kept.
- **A harness that checks its own claims.** Documentation rots silently: a
  playbook names a script that was since renamed, the router indexes a principle
  that was deleted, an agent definition points at a skill that moved.
  `scripts/check-harness.sh` fails on the first two; `scripts/doctor.sh` checks the
  documents and the outer edge besides — whether the tools and skills the docs name
  still exist on this machine. `plumb-session-audit` checks the sessions themselves.
  `plumb-prompt-weight` weighs the fixed prompt those sessions start with, and
  `plumb-statusline-cost` keeps the running cost in the status line.
  The harness has caught real breakage, including a frontmatter flag that had made
  it unreachable from the model.

## What's bundled

Beyond the router, the 27 playbooks and the 25 principles, plumb ships these skills
(all called under the `plumb:` namespace) and their supporting agents:

- **`plumb:pr-review`** — adversarial PR review: cross-checks the PR body against
  the diff, runs bidirectional inventory, and returns confidence × blocking
  separately. Backed by six agents: `pr-diff-reader`, `pr-invariant`, `pr-cutover`,
  `pr-repro`, `pr-refuter`, `pr-blindspot`.
- **`plumb:interrogate`** — adds one adversarial pass in a different model family
  to `plumb:pr-review`'s stage 3. Does not stand on its own.
- **`plumb:lead`** — runs a queue as the coordinator: takes "review the open PRs"
  or "implement the issues assigned to me", drops what already landed, gives each
  unit its own worktree and visible pane, and drives implement → independent
  review → local checks → ready PR. Stops at a ready PR and the owner merges; with
  `repo.production_branches` in the base branch's contract it may merge into a branch outside that
  list once a verdict names the PR's current head.
  `plumb-run-view` prints where its lanes stand (ledger plus pull request facts) as JSON.
  `plumb-stalled` lists every open pull request by how long it has waited and on whom (read-only).
  `plumb-pane` prints the state of an agent running in a Rex block, or waits until it is done, blocked, in error or closed.
  `plumb-lane stale` lists running lanes that have gone quiet for longer than that kind of work takes;
  `plumb-pr-watch` gives one pull request's state as a word and an exit code.
- **`plumb:graph`** — pre-work execution-graph design for goals that are large,
  parallelizable, or need to stay aligned with a source-of-truth doc.
- **`plumb:decision-brief`** — hands a branching decision back to the owner as
  options compared on the same axes, with a recommendation: a compact table for
  a simple choice, a standalone HTML brief when the comparison is complex or
  visual, then one question using the same option labels — instead of a wall of
  prose.
- **`plumb:visual-brief`** — explains one task, change or incident as a single page where figures do
  the explaining: sequence diagrams, moving flows, before-and-after sliders, layered 3D views. It ships
  the drawing kit, and a check that fails a page with more prose than figures can carry.
- **`plumb:doctor`** — checks whether the environment plumb's docs claim (routed
  tools, bundled agents, paths, plugin loading) actually exists on this machine.
- **`plumb:verify-init`** — gives a repository with no `[verify]` contract its first one: finds how
  the repository starts, drives and observes itself, writes the table and one feature, and claims
  nothing it did not see run. `plumb:verify` also keeps the feature map true on request.
- **`plumb:catch-up`** — for an owner coming back: what changed, every decision waiting on them in
  a form one reply settles, what keeps moving, and what could not be read. Read-only.
- **`plumb:recall`** — rebuilds a topic that spans several sessions, each thread tagged with a state
  checked against git and the forge.
- **`plumb:reflect`** — after a session, at most five changes that will still hold in six months,
  each routed to the layer that owns it; nothing is applied until approved.
- **`plumb:help`** — answers how to use plumb and hands back the prompt to send; it never starts
  the work.
- **`plumb:configure`** — settles roles, pane driver and stack tool in the config file, showing the
  diff before it writes.

The `plumb-bench-extract` and `plumb-bench-score` commands build a pruned review corpus and compare
agent configurations by precision, recall, F1, and tokens per review.

To learn how to work with plumb (a first hour, how to ask, recipes, overnight runs, pitfalls), start at [`docs/guide/README.md`](docs/guide/README.md).

## Install

### Claude Code (primary)

    /plugin marketplace add Haruki1090/plumb
    /plugin install plumb@plumb

From a shell instead:

    claude plugin marketplace add Haruki1090/plumb
    claude plugin install plumb@plumb

Nothing else is required. plumb has no plugin dependencies — beyond git and gh,
`scripts/doctor.sh` checks only the tools you chose to route roles to, and reports
`--` for the ones you left unset.

### Codex (sidecar)

Codex uses the same playbooks and principles. Install the plugin directly from its GitHub marketplace:

```bash
codex plugin marketplace add Haruki1090/plumb
codex plugin add plumb@plumb
```

These commands download and register the universal plugin; no clone or local path is required. Start a
new ordinary Codex session and invoke `$plumb:plumb-codex` to use it.

The bundled profile and native custom agents are an optional enhancement. In a new Codex session, invoke
`$plumb:setup`; it resolves the installed plugin automatically and adds only
`~/.codex/plumb.config.toml` and the `plumb-*` agents under `~/.codex/agents/`. It does not edit or
remove the Claude installation, and it refuses to overwrite differing files without explicit approval.
After setup, start the enhanced profile:

```bash
codex --profile plumb
```

For project-scoped configuration instead, ask `$plumb:setup` to install into the active project. Codex
loads project `.codex/` configuration only for trusted projects. See
[`docs/openai-runtime.md`](docs/openai-runtime.md) for the runtime mapping and model-family caveat.

The plugin-qualified `$plumb:plumb-codex` entrypoint reads the unchanged root router and then applies
the Codex execution adapter.

The included profile uses a high-reasoning Sol main thread, medium-reasoning Luna subagents by default,
and a concurrency cap of four. Named agents spend Luna `max` only on bounded judgment and refutation;
ambiguous implementation and integration stay on Sol. Sol and Luna are the same GPT-5.6 family, so this
does not pretend to satisfy plumb's genuinely different-family judge requirement.

### Updating

Claude Code does not auto-update third-party marketplaces by default. To turn it on once, open
`/plugin`, go to the **Marketplaces** tab, select `plumb`, and choose **Enable auto-update**. Claude Code
then checks for a new version at startup; start a new session or run `/reload-plugins` to apply it.

To update by hand instead:

    claude plugin marketplace update plumb
    claude plugin update plumb@plumb

Restart Claude Code afterwards. If you set `DISABLE_AUTOUPDATER`, plugin auto-update stops too; add
`FORCE_AUTOUPDATE_PLUGINS=1` to keep updating plugins while Claude Code itself stays pinned.

For Codex, refresh the marketplace snapshot, then reinstall the plugin:

```bash
codex plugin marketplace upgrade plumb
codex plugin add plumb@plumb
```

If you ran `$plumb:setup`, run it again in a new session so the copied profile and `plumb-*` agents
match the new version; it asks before overwriting files that differ.

## Claude configuration

plumb works with nothing configured. Unset roles fall back to the main session (the
implementer to a subagent), which says so instead of pretending the pass happened.

To route a role elsewhere, write `~/.claude/plumb/config`:

    role.judge   = <command>   # adversarial pass, ideally another model family
    role.bulk    = <command>   # mechanical fan-out
    role.implementer = <command>   # implementer started in a visible pane, e.g. a lighter model tier
    role.implementer.model = <model>  # the implementer's subagent fallback; unset inherits
    pane.driver  = <command>   # terminal multiplexer for long-running work
    stack.tool   = gh-stack    # stacked-PR tooling
    bench.corpus = <directory> # private evaluation corpus (see playbooks/evaluating-an-agent.md)

One `key = value` per line. A line starting with `#` is a comment, and so is
everything after whitespace followed by `#`. Wrap a value in double or single
quotes to keep a `#` or surrounding spaces; the quotes themselves are dropped. A
key with an empty value counts as unset. A role value may be a whole command line
(`role.judge = codex exec`); doctor checks only its first word against PATH.

Claude Code puts the plugin's `bin/` on PATH for its own Bash tool, not for your
login shell. Run `plumb-doctor` from Claude Code's Bash tool, or use the `doctor`
skill; from an ordinary terminal, call it by its path in the plugin cache,
`~/.claude/plugins/cache/plumb/plumb/<version>/bin/plumb-doctor`. It shows what is
wired and what is unset. Unset reads `--`, never `NG` — plumb does not report a
tool you chose not to install as breakage.

Specs, plans and run ledgers go under `<repo>/.plumb/` by default; `plumb-path
--help` lists the kinds and the `PLUMB_ROOT` / `.plumb/config` overrides (`root =`
follows the same format as above). Specs and plans are tracked and stay with the
checkout. `run/` is untracked, so from a linked worktree it resolves to the main
worktree's `.plumb/run` and outlives `git worktree remove`.

Codex model placement lives separately in [`.codex/config.toml`](.codex/config.toml). Keeping the two
configuration surfaces separate is intentional: Claude remains the primary harness, while Codex reuses
the shared behavior through a thin adapter.

For Codex diagnostics, run `PLUMB_RUNTIME=codex <plugin-root>/bin/plumb-doctor`; the loaded skill's path
identifies the plugin root. The runtime adapter documents routing configuration and the explicit
`--runtime codex` session-audit mode for scoped native transcripts.

### Project contract

A repository can hand plumb the facts plumb cannot know through one tracked file, resolved with
`plumb-path project` and read with `plumb-project`: who must write a `Fixes-PR:` line, how to start
the app for verification, how to classify paths. The file is optional; without it nothing changes.
`plumb-doctor` reports it, and `plumb-check-fixes` validates the pull request line in CI. The schema,
the four outcomes and the trusted CI wiring are in [`docs/project-contract.md`](docs/project-contract.md).

### Work ledger and cost per task

`plumb-ledger` counts which landed changes were fixed later (the rework rate, from the `Fixes-PR:`
line) and what each task cost on which models. Cost capture is opt-in (`ledger.capture = on`): a
`Stop` hook records each request's tokens and attribution in the background, under
`~/.claude/plumb/ledger`, and `plumb-ledger export` pushes them to a private repository you name
(`ledger.store`), one ref per session, so cloud sessions are not lost with their container. Records,
the allowlist and coverage are in [`docs/ledger.md`](docs/ledger.md).

### Cloud sessions

A cloud container is new for every session, so plumb comes from the environment's setup script: the
two install commands and `plumb-bootstrap`, which writes the config and checks the judge and the cost
store. With `ledger.export = on-stop`, each session's records leave at the end of every turn, before
the container is reclaimed. The lines, and the container facts behind them, are in
[`docs/cloud-setup.md`](docs/cloud-setup.md).

### The improvement loop

`plumb:root-fix` works a backlog of defects by cause: it groups the open items, checks the cause in the
code, puts in a guard that fails before the fix, and closes the group with one pull request. Its record
is what the next session and `plumb:retro` read first.

An agent failure is recorded the same way everywhere: an `agent-failure` issue or pull request with
one small block naming its code, kind, owning layer, evidence and origin
([`docs/failure-taxonomy.md`](docs/failure-taxonomy.md)). `plumb:retro` reads a week of the ledger,
cost and failures and proposes at most three changes; `plumb:failure-to-rule` takes one failure to
the layer that should stop it, with the number that will show whether it did.

## Language

plumb is written in English throughout — SKILL.md, the 26 playbooks, the 25
principles, the bundled skills and agents, the scripts and the docs/ files. The one exception is
`docs/writing-ja.md`, the writing rules for prose in Japanese, which is written in the language it governs.

It was written in Japanese through v0.5.0 and rewritten in English for release.
The Japanese original is frozen at the tag `v0.5.0-ja` and is not maintained:

    git show v0.5.0-ja:playbooks/fixing-a-bug.md

## License

MIT

## Explicit controls

Start with `/plumb:mode` in Claude Code or `$plumb:mode` in Codex. See the
[control guide](docs/controls.md) for prompt refinement, competing implementations,
recurring mistakes, effort settings and local routing reports.
