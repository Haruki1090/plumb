---
name: no-prose
description: "Replace enforceable agent-facing prose with repository checks when explicitly invoked with no-prose, prose wo herashite, setsumeibun wo kezutte, or bunsho ni tayoranaide."
disable-model-invocation: true
---

# Reduce agent-facing prose

Use the files named by the user. Otherwise scope the work to agent-facing prose changed in the current diff. A repository-wide sweep requires an explicit repository-wide request.

Read `playbooks/hardening-a-repo.md` and the repository contract before editing. Inventory each scoped claim as one of:

- a restatement of code, types, scripts, or an existing check;
- a mechanically decidable rule;
- an irreducible judgment, operational, security, or policy constraint.

Delete restatements. Move mechanically decidable rules to the strongest practical enforcement layer: structure, types or schemas, static checks with actionable errors, then behavior tests. For each new check, demonstrate a minimal violation that fails and the valid state that passes before deleting the prose it replaces.

Keep judgment and risk constraints concise. Do not delete an operational, security, or runtime rule until real enforcement exists and has been exercised. Do not leave duplicate prose beside a working check.

When substantial prose remains and the user asked whether it earns its cost, use `playbooks/evaluating-an-agent.md` with a preregistered comparison. Do not claim an ablation result from word counts or a single unblinded run.

Return the scoped files, bytes before and after when multiple files changed, each claim's disposition, the negative and positive proof for every new check, and remaining prose with the reason it cannot be encoded.
