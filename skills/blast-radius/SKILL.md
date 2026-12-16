---
name: blast-radius
description: "Find what a change could break beyond its diff when explicitly invoked with blast-radius, eikyo hani, nani ga kowareru, or hoka eno eikyo wo shirabete."
disable-model-invocation: true
---

# Analyze blast radius

This is a read-only investigation under `playbooks/investigation.md`. Do not turn findings into fixes unless the user separately asks for implementation.

Read the diff, its commits, and the symbols it changes. State the behavior change that callers can observe. Then identify the one or two safety predicates on which the change depends.

Follow coupling that ordinary symbol search misses: serialized data, database columns, configuration, generated code, language boundaries, asynchronous ordering, lifecycle cleanup, feature flags, pinned dependency behavior, and downstream readers. Use the actual pinned source or protocol rather than a remembered API.

For each safety predicate, seek the strongest cheap evidence:

1. a traceable source location;
2. a worked counterexample that cannot reach the bad state;
3. an existing test or a temporary script that runs the real code;
4. a reproduction in the running application when the request and environment authorize it.

Keep temporary probes outside the repository unless the user asked for a committed regression test. Record exact commands and exit status. A search with no matches is evidence only for the searched scope.

Return the observed behavior change, each safety predicate with its evidence level, confirmed risks with likelihood and impact, cleared risks with proof, unproven assumptions, and the cheapest pre-merge check that would catch the highest-cost failure.
