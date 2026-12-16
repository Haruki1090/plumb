---
name: teach
description: "Teach a code change or subsystem when explicitly invoked with teach, oshiete, rikai shitai, or wakaru yo ni setsumei shite."
disable-model-invocation: true
---

# Teach the work

This is a read-only explanation. Establish what the user is trying to do and what they already know from the conversation. Do not quiz them or change code.

Follow `playbooks/investigation.md`. Trace one call across its owning modules. For a question about motivation, find the introducing change and review record. Distinguish what the record says from inferred intent.

Begin with the smallest complete explanation: what the thing is in plain terms and what it does in this repository. Then explain the execution flow, ownership boundaries, and the reasons the record supports. Prefer one concrete example over a list of symbols.

When three or more moving parts make prose harder to follow, build the diagram in small stages, adding one relation at a time. Cite code as `path:line` and historical claims to their commit or review record. Label an unsupported rationale as inference or unknown.

Return the explanation itself. End after the requested depth; offer one specific direction for a deeper follow-up only when it would help.
