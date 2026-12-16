# Explicit controls

Use `/plumb:mode` in Claude Code or `$plumb:mode` in Codex followed by the task. Use the
same prefix for an individual control. If a host does not list a control, check the installed
version and reload its plugin inventory. The controls are opt-in. Existing automatic entries
such as catch-up, verify and pr-review remain available.

| Intent | Entry | Result |
|---|---|---|
| Clarify a request | sharpen, reframe, in-your-own-words | A revised prompt, terminology or understanding check |
| Trace a decision | how, why, teach | Code path, historical evidence or a combined explanation |
| Design a change | architect, blast-radius, figure-it-out | Interface sketch, impacted consumers or a scoped workflow |
| Control parallel work | swarm, arena | Partitioned results or competing solutions scored against one rubric |
| Check behavior | tdd, benchmark-checklist, formal-verify, statechart, maintain-verify | Regression proof, timing evidence, model checks or refreshed scenarios |
| Improve the harness | correct, no-prose, no-comments, automate-me | Repeated failures, enforceable rules or proposed personal preferences |
| Explain or record work | bro, unslop, show-me-your-work | Plain wording, edited text or a decision log |
| Check actual use | route-audit | Local counts by runtime and role |

Examples in Japanese

- `/plumb:sharpen 決済のリトライを安全にしたい。依頼文だけ直して`
- `$plumb:arena 同じ入力を使って二つのパーサーを比較し、既存テストと速度で選んで`
- `/plumb:correct 最近繰り返した失敗を調べ、再現したものを回帰テストにして`

## Measuring adoption

Run `bin/plumb-route-audit --since YYYY-MM-DD --until YYYY-MM-DD --json` from the
plugin root. Dates select sessions by their local start day. Inspect agent requests,
observable tool outcomes, skill references and the final judge report separately.
Terminal-launched workers and subsequent task completion need separate evidence.
A count of zero does not establish a missed trigger. Use `plumb-entry-audit` to
check Claude playbook declarations and `plumb-process-eval` for controlled comparisons.

To adjust selectable reasoning levels use `plumb:configure` and the
[effort ladder](role-map.md#effort-budget). Explicit models and fixed agent settings win.

## Upstream comparison

Reviewed [pstack 0.15.51](https://github.com/cursor/plugins/tree/d8673a0a0bdd7a08a73751ab4563b884f3bd621c/pstack)
including its [Claude Code adapter](https://github.com/cursor/plugins/blob/d8673a0a0bdd7a08a73751ab4563b884f3bd621c/pstack/docs/harness/claude-code.md).
The controls above adapt its workflows to the local role map. The mode entry corresponds to
poteto-mode. Configure covers the setup budget and role selection. Existing help, catch-up,
verify-init, verify, interrogate, recall and reflect cover the matching workflows.
Formal verification creation and maintenance share formal-verify. Writing guidance remains
in docs/writing.md and docs/writing-ja.md. The video, bot UI and TypeScript-specific helpers
have no dedicated entry here. This release does not install an external runtime or services.

## Local installations

Local snapshots stay pinned until the marketplace is refreshed. A new snapshot needs a new
version for the hosts to update their caches. Keep a backup of both prior plugin packages and
the optional user agents. Use the host installers to change versions. After installation, inspect
the host's hook trust status. A changed plugin can require approval before any startup instructions
are injected. Review the commands before granting trust.
