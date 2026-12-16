---
name: statechart
description: "Inspect a model or proof and diagram validated transitions and gaps."
disable-model-invocation: true
---

# Statechart

Locate the model, toolchain and pinned options. Read playbooks/properties-tests-cannot-reach.md. Use the repository check in an isolated local environment. Record the revision, bounds, assumptions and exit status. If unavailable, label the diagram as source inspection only.

For state machines give initial states, guards, effects and invariants in a Mermaid stateDiagram-v2. Map each edge to a source clause. For a violation list the smallest observed trace with changed variables and first broken invariant. Claim shortest only if the search guarantees it. For proofs use a Mermaid dependency graph of lemmas, axioms and unproved obligations. Separate checked statements, trusted assumptions and unchecked code. Give the reproduction command.
