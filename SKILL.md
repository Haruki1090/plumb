---
name: plumb
description: Route complex engineering work to plumb playbooks and principles. Use when asked to "use plumb" or "follow the principles", or when the task needs an explicit engineering workflow.
---

# plumb

## Runtime adapter

Claude Code remains the canonical runtime for this harness. When the current session is an OpenAI
coding agent, read `docs/openai-runtime.md` before applying any instruction about roles, agent return
values, tools, configuration paths, or command lookup. That document translates the execution surface;
it does not replace the playbooks or principles below.

## Apply only the relevant workflow

Use the requested outcome, existing authorization, and task risk to select one playbook below. A one-line change, non-engineering work, or a procedure the repository owns can proceed directly; a status check or a next-action request goes to `plumb:catch-up`. Read a principle in full when its decision criterion applies; name it alongside the decision it changes, without narrating every rule.

The current session remains responsible for integration. Runtime role mapping is in `docs/role-map.md`; read it when assigning roles, including the first line a delegated prompt carries when `worker.rules.types` lists its type. For non-trivial plumb work, keep one visible judge line: run the configured independent review or record `skip: <reason>`. A skip does not stop safe, authorized work or establish independent verification.

When you report, mark each claim as measured, inferred or guessed. When you write prose for a person (a report, a pull request body, a commit message, a document), read and follow `docs/writing.md`, or `docs/writing-ja.md` when the prose is in Japanese. Do not hand the owner a check you could run yourself: run it and report the output. Asked for a judgment, give the one you hold, including "no" and "this should not be built".

Continue through the requested deliverable and relevant checks. Ask only for unresolved choices that change scope, permissions, or the result. Existing approval remains valid; a playbook does not authorize external publication or messages. An explicit plan/review gate requested by the user still applies.

## The playbook index

If your work has one of the shapes below, **read that playbook in full before you start**.
Then copy its steps, as written, into the session's todo list (into your reply when the session has
no todo tool) and keep each line until it is done or reads `skip: <reason>`. A step that never became
a line is the one that gets skipped without a word.
Playbooks name principles; read a named principle in full when you apply it.

### Investigate (changes no code)

| Job | Playbook |
|---|---|
| How does this work, why is it this way, is it really safe, which of the two do we take | `playbooks/investigation.md` |
| A live process leaks, spins, or runs slow | `playbooks/runtime-forensics.md` |
| Read a profile / trace / spindump / heapsnapshot someone handed you | `playbooks/trace-forensics.md` |

### Change

| Job | Playbook |
|---|---|
| **Fix a bug** (it crashes, it is flaky, it came back after you fixed it) | `playbooks/fixing-a-bug.md` |
| Fix one slow thing, once | `playbooks/perf-issue.md` |
| Push one metric down, continuously | `playbooks/hillclimb.md` |
| Change the structure without changing the behavior | `playbooks/refactoring.md` |
| **Decide the shape of something you have not built yet** (what to build is still open) | `playbooks/shaping-the-work.md` |
| **Turn an approved shape into steps someone else can execute** | `playbooks/writing-a-plan.md` |
| **Land those steps, one task at a time** | `playbooks/running-a-plan.md` |
| Write tests, or repair existing ones | `playbooks/writing-tests.md` |
| Establish a promise tests cannot reach: an ordering, an invariant over every state, a protocol, a whole input space | `playbooks/properties-tests-cannot-reach.md` |
| Push agent judgment into deterministic checks across a repository (types, boundaries, dead code, properties, models, simulation, `.plumb/project.toml`) | `playbooks/hardening-a-repo.md` |
| Buy a design decision with an implementation you throw away | `playbooks/prototype.md` |
| Hand independent work out to parallel roles | `playbooks/fan-out.md` |
| Call a tool that needs several calls per answer, or the same call over many items | `playbooks/batching-chatty-tools.md` |
| **Work that fits no row in this index**: frame it, build and baseline the verifier, then run it as a loop | `playbooks/designing-a-run.md` |

### Ship

| Job | Playbook |
|---|---|
| **Close out a branch** (decide between merge / PR / leave it) | `playbooks/closing-a-branch.md` |
| Open a PR | `plumb:open-pr` (lines the repository requires), then `playbooks/opening-a-pr.md` |
| Get it green and land it | `playbooks/landing-a-stack.md` |
| Write prose a person reads: a report, a pull request body, a commit message, a document | `docs/writing.md` (English), `docs/writing-ja.md` (Japanese); rules are cited by id |

### Keep going

| Job | Playbook |
|---|---|
| **Work a queue as the coordinator** (review the open PRs; implement the assigned issues one by one) | `plumb:lead` |
| **Clear a backlog of defects by cause** (one sentence from the owner; one cause, one pull request, a guard that stops its return) | `plumb:root-fix` |
| Keep it running overnight; run until it is done | `playbooks/autonomous-run.md` |
| Come back to a run that kept going: what changed, every decision waiting on the owner, what moves without them (read-only) | `plumb:catch-up` |
| Rebuild a topic that spans several sessions, each thread's state checked against git and the forge (read-only) | `plumb:recall` |
| Stop safely; compaction is close | `playbooks/pause-safely.md` |
| Pick up where another session left off | `playbooks/session-pickup.md` |
| Set up an isolated workspace | `playbooks/worktree-setup.md` |
| Clean up worktrees and disk | `playbooks/worktree-cleanup.md` |

### Look, and hold the line

| Job | Playbook |
|---|---|
| Review a PR (as the one who approves it) | `plumb:pr-review` |
| **Ask for review and answer what comes back** (as the author) | `playbooks/being-reviewed.md` |
| Add a different model family's axis to that review | `plumb:interrogate` |
| Check whether the environment plumb claims still exists | `plumb:doctor` |
| Set plumb up on this machine: settle roles, pane driver and stack tool in the config file, after showing the diff | `plumb:configure` |
| **Check that a change works in the running app, or has not regressed against its base** ("verify this", "does it still work", "compare against base"; a dosa-kakunin request in Japanese is the same request) | `plumb:verify` (the repository's own verification through its contract; formats in `docs/verify-protocol.md`) |
| **Give a repository with no `[verify]` contract its first working one** ("set up verification for this repo", "we have no verify contract") | `plumb:verify-init` |
| See what a session spent its context on | `plumb-session-audit` |
| Whether the entry fired in real sessions: which playbook each named, whether it opened it, and the sessions that changed files with no `playbook:` line | `plumb-entry-audit --since <date>` |
| Whether a change to the card, the router or a playbook changed what sessions do (which playbook they open, whether they delegate, the `judge:` line), arm against arm | `plumb-process-eval`; when and what it costs are in `docs/evals.md` |
| Where a running `plumb:lead` queue stands (lanes, what landed by fact, what remains), after compaction or on resume | `plumb-run-view` |
| What is waiting: every open pull request by how long it has waited and on whom (verified but still draft, ready but unmerged, idle draft), and what merged but was not promoted | `plumb-stalled` |
| Which running cockpit lanes have probably stopped, judged from their last event, commit and report file | `plumb-lane stale` |
| The state of one pull request as one word and an exit code (conflicts, threads, failing, pending, draft, ready, merged, closed) | `plumb-pr-watch` |
| Check a pull request body mechanically before opening it (sections, order, length, long blocks) | `plumb-check-pr-body` |
| Whether the commits, pull requests and files a decision log cites exist | `plumb-decision-log <log> --audit` |
| What changed upstream since the commit NOTICE records, and which upstream items have no recorded decision | `plumb-upstream-diff`; the decisions are in `docs/scope.md` |
| Which rules a check, a hook or a command holds, and which rest on prose alone | `plumb-enforcement`; a new hard rule gets a row in `docs/enforcement.tsv` in the same change |
| Whether a sidecar agent file fell behind its `agents/*.md` source | `plumb-sidecar-agents-check` |
| Read the repository's project contract (rework authors, verify commands, ledger classes, gates, boundaries) | `plumb-project`; the schema and the CI wiring are in `docs/project-contract.md` |
| Inspect a repository and draft, write, or merge its `.plumb/project.toml` contract (`[gates]`, `[boundaries]`, `[code_policy]`) | `plumb-contract-init` |
| List or run the repository's deterministic gates (`fast`, `full`, `static`, `model`, `diff`, `mutation`) | `plumb-gates` |
| Check import, package, and leak boundaries declared in `.plumb/project.toml` | `plumb-boundaries` |
| Check whether a clean rebase kept the exact verified patch (`git patch-id --stable`) | `plumb-patch-id` |
| Check the `Fixes-PR:` line of a pull request body | `plumb-check-fixes` |
| Which changes landed, which were fixed later (rework rate), and what each task cost | `plumb-ledger`; records, store and coverage are in `docs/ledger.md` |
| The weekly look back: rework, cost, failures, and at most three changes | `plumb:retro` |
| Set plumb up for a cloud session (setup script, config, cost export) | `docs/cloud-setup.md`; the script it runs is `plumb-bootstrap` |
| Turn one agent failure into the change that stops it next time | `plumb:failure-to-rule`; codes and layers are in `docs/failure-taxonomy.md` |
| After a session: what should change so the next one goes better (applies nothing until approved) | `plumb:reflect` |
| Decide which configuration of a playbook to run, with a number | `playbooks/evaluating-an-agent.md` |

### Decide, and design

| Job | Playbook |
|---|---|
| Coordinate dependencies, parallel work, or multiple sources of truth with an execution graph | `plumb:graph` |
| How to use plumb, which playbook fits, why it did not do something (answers and hands back a prompt; never starts the work) | `plumb:help` |
| **Hand a branching decision back to the owner** (2+ options, and the choice changes what gets built) | `plumb:decision-brief` |
| **Explain one task, change or incident as a page of figures** (what is wrong, how it gets fixed, where it stands) | `plumb:visual-brief` |

### What plumb has no playbook for

**Shaping the work, writing the plan, running the plan, fixing a bug and writing tests are
all plumb's own playbooks now.** Enter through the "Change" section above. Not one line in
this router forwards to an outside plugin any more.

| Job | Where |
|---|---|
| **Write or repair a skill** | Claude Code's skill-authoring conventions -> `claude plugin validate` -> `plumb:doctor` |
| Who to hand it to | `docs/role-map.md` |
| Driving panes and other agents | whatever `pane.driver` points at (unset: run it in the foreground) |
| The wake-up mechanism (when you wake) | `/loop` and `ScheduleWakeup`. **The discipline lives in `playbooks/autonomous-run.md`** |

Which upstream playbooks were not ported, and why, is in `docs/scope.md`.

## Artifact paths

When writing or retiring a spec, plan, or run ledger, read `docs/artifact-lifecycle.md`. Resolve paths with `plumb-path`; do not create a second source of truth.

## The principle index

**Principles are not skills.** They live in `principles/<name>.md` as plain documents
(`principle-prove-it-works` is `principles/prove-it-works.md`).

They are not skills so that **they cannot fire on their own**. Stopping them with a flag also
seals the path that opens them from this index — which is exactly what had happened on
2026-08-29. **Stop them with structure instead: this index is the only way in, and it opens.**

Read the full text of a principle you are applying. A summary is not enough.

### Core

- **principle-laziness-protocol** — Lean toward deleting and toward the smallest change. When refactoring; when you feel the urge to add an abstraction
- **principle-foundational-thinking** — Settle the core types and data structures before the logic
- **principle-redesign-from-first-principles** — Design a new requirement as though it had been a premise since day one
- **principle-subtract-before-you-add** — Strip the dead weight first, then build on the base that got simpler
- **principle-minimize-reader-load** — Count the layers between question and answer, and the hidden state the reader has to carry
- **principle-outcome-oriented-execution** — Converge a migration on the target design. Do not leave a disposable compatibility layer behind
- **principle-experience-first** — Take the experience of the person using it over what is convenient to implement
- **principle-exhaust-the-design-space** — On a decision with no precedent, build 2-3 competing options and compare them
- **principle-build-the-lever** — Do not do it by hand. Build the tool that does it and the tool that proves it. The tool becomes an artifact the reviewer can re-run

### Architecture

- **principle-model-the-domain** — Express the domain in structure, not in conditionals scattered around
- **principle-boundary-discipline** — Concentrate guards at the boundary. Trust the types inside
- **principle-type-system-discipline** — Make invalid states unrepresentable: brand your types, parse external data at the boundary, do not lie to the compiler, exhaust your variants, derive from the canonical schema
- **principle-make-operations-idempotent** — Converge on the same end state even after a half-finished run
- **principle-migrate-callers-then-delete-legacy-apis** — Migrate the callers and delete the old API in the same wave
- **principle-separate-before-serializing-shared-state** — Remove the sharing first. Serialize only when there is a real invariant

### Verification

- **principle-prove-it-works** — Verify against the real thing. Do not settle for a proxy or for "the build passed"
- **principle-fix-root-causes** — Trace a symptom to its root cause. Reproduce it first
- **principle-sequence-verifiable-units** — Verify each unit before you move to the next. The ordering is itself your proof to the reviewer. In Notion, split work into tasks you can estimate and finish independently
- **principle-gate-claims-on-evidence** — Put a gate immediately before you write "done". If you did not run it, do not claim it
- **principle-explain-the-number** — Before a measured number enters a claim: the decision it is for, what limits it, and its run count, spread and error count
- **principle-attack-the-premise** — When a second fix on the same assumption fails at the same gate, stop fixing and test the assumption
- **principle-spend-on-the-outcome** — Name the cost term a lever moved, measure it from the session, and state the spend per unit of finished work

### Delegation

- **principle-guard-the-context-window** — When large output, long files, repeat reads, or a fan-out plan are about to fill the context. Push the bulky work to a subagent and keep only the summary in the main session
- **principle-never-block-on-the-human** — Push reversible work forward, then show the result and let them correct it

### Meta

- **principle-encode-lessons-in-structure** — If you have written the same instruction twice, make it a lint, a check, or a script instead of prose

## Owner-selected controls

See [the control guide](docs/controls.md) for explicit requests including mode, sharpen,
arena, swarm, correct and route-audit. Honor the requested control's output boundary.
Keep the automatic routes above for ordinary work.
