---
name: how
description: "Explain how code works and where it belongs when explicitly invoked with how, dono yo ni ugoku, shikumi wo oshiete, or doko ga motsu beki."
disable-model-invocation: true
---

# Explain how it works

Run a read-only investigation using `playbooks/investigation.md`. If the target is ambiguous, state the interpretation and proceed with the most likely scoped target.

Trace the system from its entry point through the real execution path. Identify:

- the package or module that owns the behavior;
- the data shape crossing each important boundary;
- state changes, I/O, and other side effects;
- error, retry, cancellation, and cleanup paths;
- configuration, generated code, wire formats, or downstream consumers that a symbol search would miss.

Read the implementations behind wrappers instead of inferring behavior from names. Run a focused read-only command when it resolves an uncertainty. Cite every material claim as `path:line`; label anything not established by the source as inference.

Return a compact mental model, the end-to-end flow, ownership boundaries, and the traps a maintainer must preserve. Do not slide into design or implementation. If a change is requested after the explanation, re-enter through the matching change playbook.
