# Hardening a repository

**Push agent judgment down into deterministic code the repository owns. Keep prose only for what no tool can decide.**

Use this playbook when tightening a repository's guardrails, onboarding a new codebase onto strict deterministic checks, or turning recurring review findings into self-governing infrastructure (**principle-encode-lessons-in-structure**). For a single defect or recurring agent failure, use `plumb:failure-to-rule` first; for one deep concurrency or protocol invariant, use `playbooks/properties-tests-cannot-reach.md`.

## 1. Inventory the seven layers before adding anything

Read the repository's build, test, typecheck, CI, and contract files (`.plumb/project.toml`, `scripts/`, CI workflows). Score each layer as **enforced** (fails CI), **advisory** (runs locally or reports only), or **prose-only** (relies on an agent remembering):

1. **Codebase shape**: nominal/branded types for IDs and secrets, unrepresentable invalid states, deep module boundaries, pure state cores separated from I/O, dead APIs removed (**principle-type-system-discipline**, **principle-subtract-before-you-add**).
2. **Static analysis**: strict type checking, import and dependency boundary checks (`plumb-boundaries`), unused-export and dead-file detection, secret/leak pattern checks, code policy (`plumb-code-policy`).
3. **Testing**: integration and end-to-end tests over brittle unit mocks, golden/snapshot vectors, property-based tests, cross-implementation differential tests, wire contract tests, and mutation testing (`playbooks/writing-tests.md`).
4. **Formal methods**: bounded exhaustive state-space exploration or model checking for lifecycle, retry, and concurrency races (`playbooks/properties-tests-cannot-reach.md`).
5. **Runtime and simulation**: runtime invariant assertions, deterministic simulation testing (seeded PRNG + virtual clock + fault injection) with seed replay, probes/observability.
6. **Feedback loop**: one hermetic entry point (the repository's single check runner), fast targeted loop for tight edits, CI parity, and `.plumb/project.toml` (`[gates]`, `[boundaries]`, `[code_policy]`, `[verify]`).
7. **Agent judgment**: keep `AGENTS.md` and rules minimal; eval any rule or skill that changes agent routing or behavior (`playbooks/evaluating-an-agent.md`).

## 2. Move the highest-risk prose rules down the ladder first

Take every invariant that currently lives only in prose (architecture docs, `AGENTS.md`, review comments) and push it to the strongest rung available (**principle-encode-lessons-in-structure**):

- **Swap or leak hazard (IDs, keys, tokens, untrusted input)** -> nominal/branded types plus boundary parsers (**principle-boundary-discipline**), pinned with compile-time negative type tests (`@ts-expect-error` / `satisfies` or equivalent) and positive proof witnesses inside verdict/ready types (**principle-type-system-discipline**).
- **Comments hiding workarounds or compiler/linter suppressions** -> enforce `[code_policy]` (`commented-code`, `comment-block`, and suppression patterns such as `@ts-ignore`, `@ts-nocheck`, `eslint-disable`, `as any`, `swiftlint:disable`) with a time-boxed exceptions file (`reason`, `expires`, `approved_by`). Keep comments only for external/platform gotchas that cannot be reshaped; reshape confusing own-code instead of narrating it.
- **Cross-module dependency or forbidden pattern** -> `[boundaries]` in `.plumb/project.toml` (`plumb-boundaries report`) or a repository static checker, with a `hint` naming the exact file, type, or API to use instead so the error itself guides the fix.
- **Dead exports or legacy APIs agents might imitate** -> unused-export check in CI; delete dead code in the same wave (**principle-migrate-callers-then-delete-legacy-apis**).
- **Cross-language or parser/layout/crypto parity** -> seeded property-based and differential test suite over randomized inputs.
- **Lifecycle, alarm, retry, or erasure races** -> extract the pure transition core and run a bounded exhaustive BFS/DFS model checker or seeded deterministic simulator against it.
- **Test blind spots** -> run mutation testing on critical core/validation modules and kill surviving mutants that hide real bugs.

**Use the repository's own runtime and toolchain.** Prefer small, zero-dependency, repo-owned checks that run in CI over heavy external SaaS or tools nobody can run locally.

## 3. Wire the contract so every session inherits the gates

Put the repository's deterministic surface into `.plumb/project.toml` (`docs/project-contract.md`). If the file is missing or lacks deterministic tables, bootstrap it first with `plumb-contract-init --detect`, then `plumb-contract-init --write` (or `plumb-contract-init --write --merge` to append only missing tables without altering existing keys), and tailor each section:

- `[gates]` (`fast`, `full`, `static`, `model`, `diff`, `mutation`) so both humans and agents run the exact same commands through `plumb-gates run <gate>`.
- `[boundaries]` (`mode = "enforce"` once clean) so `plumb-boundaries report` blocks forbidden imports and leak patterns.
- `[code_policy]` so `plumb-code-policy report` catches newly introduced comments, commented-out code, or banned patterns without blocking on legacy debt.

Once `.plumb/project.toml` is present, `plumb-session-card` automatically surfaces these active checks at session start, and delegates run them under `docs/worker-rules.md`. When `.plumb/project.toml` is absent or invalid, the `contract.guard` hook nudges at session start and before edits (or blocks non-`.plumb/` edits under `contract.guard = strict`).

## 4. Prove every new gate can fail

**A check that has only ever passed proves nothing** (**principle-prove-it-works**). For each new checker, boundary rule, property test, model checker, or simulator:

1. Introduce a deliberate violation or mutation (an illegal import, a leaked token, an off-by-one boundary, a dropped retry/alarm transition).
2. Run the check and confirm it fails with an actionable location or minimal counterexample trace/seed.
3. Revert the violation and confirm the full gate passes (`plumb-gates run all` or the repository's check script).

## 5. Audit, delete, and ablate surviving prose

Once checks pass in CI, audit every agent-facing prose file (`AGENTS.md`, rules, skills, architecture notes) claim by claim:

1. **Classify each claim** as: *restates code, types, or an existing check*, *mechanically enforceable*, or *irreducible judgment call*.
2. **Delete restatements and replaced prose completely.** Never leave duplicate prose beside an enforcing check.
3. **Hold operational, runtime, and security guardrails** until real enforcing code exists and has been verified failing on a violation; never delete a safety rule based on a speculative sketch.
4. **Ablate what survives.** When substantial agent-facing prose remains, run a 3-arm blinded ablation (`playbooks/evaluating-an-agent.md`: full instructions vs. domain-only vs. minimal root) against a pre-registered prune threshold and delete every doc or rule that fails to earn its bytes.

**What you return:** the 7-layer before/after matrix, each check added with the mutation or violation that proved it fails, the `.plumb/project.toml` contract keys wired, the prose pruned (bytes before and after when multiple docs changed), and the exact exit output of `plumb-gates`, `plumb-boundaries`, and `plumb-code-policy`.
