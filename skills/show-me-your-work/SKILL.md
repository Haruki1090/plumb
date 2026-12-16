---
name: show-me-your-work
description: "Keep an auditable decision trail for long work when explicitly invoked with show-me-your-work, katei wo nokoshite, sagyo kiroku wo tsukete, or handan wo kiroku shite."
disable-model-invocation: true
---

# Keep a decision trail

Use one append-only TSV log for the run. Resolve the installed plugin root as described by the current runtime, then create the run directory with `plumb-path run --mkdir` and the log with `plumb-decision-log`.

Choose columns that match the work. At minimum retain a unit or phase, the decision, the evidence pointer, the observed result, and any ruling. Start the log before the first non-trivial decision. Add a row for forks, accepted or rejected units, verifier results, reverts, blockers, and scope rulings. Skip routine commands that did not change a decision.

Evidence is a resolvable pointer such as a commit, `path:line`, test output artifact, trace, screenshot, or report. Do not paste narratives, secrets, credentials, private transcript text, or user data into the log. Record uncertainty as `INCONCLUSIVE` rather than rounding it up.

The log is local by default. Commit it only when the user asked for a durable trail or the active playbook requires it. This skill does not authorize commits, publication, messages, or external writes.

Before handoff, run `plumb-decision-log <log> --audit`. Add a superseding row for a wrong entry; never rewrite history. Return the log path, its covered phases, unresolved rulings, and the audit command and status.
