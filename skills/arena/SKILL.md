---
name: arena
description: "Compare independent candidates on the same task, select a base and verify the result."
disable-model-invocation: true
---

# Arena

Use the root SKILL.md runtime adapter and docs/role-map.md. Record the artifact, common base revision, constraints and acceptance command. Freeze three to six measurable criteria before opening candidates. Mark non-negotiable failures separately.

1. Give at least two authorized runners identical inputs and separate worktrees or output directories. Use playbooks/worktree-setup.md for code and cap concurrency at the available slots. No publication. Keep candidates blind to each other. With fewer than two outputs, report the missing comparison.
2. Wait for each result. Verify the claimed base and execute the same acceptance check for each. Record failures and timeouts. Mask author labels. Ask a read-only judge from another family to score by criterion if available. Report unavailable independence.
3. Choose the passing base with the strongest evidence. If none passes, show the failed criteria and stop integration. Bring in a competing change only when a named check improves without another regressing.
4. Rerun all checks on the combined result and return the score table, selected path, discarded tradeoffs and evidence. Leave owner edits untouched.
