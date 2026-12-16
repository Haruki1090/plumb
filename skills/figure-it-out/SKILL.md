---
name: figure-it-out
description: "Design and run an auditable workflow for work with no narrower playbook when explicitly invoked with figure-it-out, ii kanji ni susumete, yarikata kara kangaete, or saigo made susumete."
disable-model-invocation: true
---

# Figure out the workflow

Read the playbook index in the repository's root `SKILL.md` first. If an existing playbook fits, use it and stop this fallback. State which close candidates were considered and why they did not fit before using `playbooks/designing-a-run.md`.

Frame the run before changing the target:

1. a falsifiable done predicate and the command or observation that decides it;
2. the measured size of the work;
3. a rigor level based on the cost and reversibility of a wrong result;
4. the unknowns ordered by uncertainty.

Build or select the verifier first. Capture the untouched baseline and demonstrate that the verifier detects a known bad input or deliberate reversible violation. Do not accept a zero-item scan as success.

Break the run into the smallest independently verifiable units. Use `plumb:graph` only when dependencies or shared resources make a linear sequence unclear. Delegate only when separately authorized by the user or required by the selected playbook. Keep a local `plumb-decision-log` with one row per decision, evidence, outcome and follow-up.

For each unit, state the hypothesis, make the smallest authorized change, run the verifier, and close it as `VERIFIED`, `NOT VERIFIED`, or `INCONCLUSIVE`. Revert or repair a unit that did not advance the predicate. After two failures based on the same assumption, test that assumption before another attempt.

This skill does not broaden permissions. Stop before external publication, production changes, destructive operations, or an unresolved product choice not covered by the request.

Return the designed workflow, predicate and final evidence, unit verdicts, decision-log path, unresolved uncertainty, and a one-line playbook proposal if this workflow will recur.
