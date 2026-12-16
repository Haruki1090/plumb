---
name: architect
description: "Design types and module boundaries before implementation."
disable-model-invocation: true
---

# Architect

Trace one real call from input through persistence to output. Name the invariant, invalid states, current owner and smallest public interface. Check existing callers and conventions before proposing types. Sketch signatures, errors, data ownership and migration order. Compare a second shape on the same failure example.

For a design request return that sketch with a falsifying test and stop. For authorized implementation read playbooks/writing-a-plan.md, divide by independently testable interfaces and revisit the sketch as callers are migrated. Check that the rejected state fails at the intended boundary. Return the remaining old callers and evidence for each invariant.
