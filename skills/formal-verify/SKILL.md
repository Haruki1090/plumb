---
name: formal-verify
description: "Build or refresh a project-specific formal check."
disable-model-invocation: true
---

# Formal verify

Read playbooks/properties-tests-cannot-reach.md. Select one high-impact invariant and the implementation boundaries it covers. For maintenance compare changes since the verified revision and map each affected transition back to code.

Reuse the project toolchain. Model initial conditions, permitted transitions, concurrency, assumptions and explicit bounds. Run a negative control on a disposable copy with a known violation and show the counterexample. Restore the correct model and rerun before claiming coverage. Do not weaken a property to get a pass.

When asked to install a project skill, record model paths, tool versions, exact commands, expected results, failure triage and recheck triggers in the project skill directory. Report stale or uncovered transitions and the distinction between a bounded check and proof.
