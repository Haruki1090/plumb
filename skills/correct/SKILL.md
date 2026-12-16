---
name: correct
description: "Turn repeated repository mistakes into enforced rules when explicitly invoked with correct, correct shite, onaji machigai wo fuseide, or nido to okosanai de."
disable-model-invocation: true
---

# Correct repeated mistakes

Change the repository so the same mistake is rejected before review. Use `plumb:failure-to-rule` for one concrete failure. Use `playbooks/hardening-a-repo.md` when several recurring classes or enforcement layers are in scope.

## Establish the classes

Read the scoped evidence: corrections supplied by the user, relevant commits and reverts, review findings available in the repository or connected forge, and nearby agent instructions. A class is recurring only when at least two concrete instances support it. Do not search unrelated private histories.

For each class, record the instances, the invariant they violated, and the earliest boundary that can reject it.

## Enforce at the strongest practical layer

Prefer, in order:

1. one supported architecture with obsolete paths removed;
2. types or schemas that cannot represent the invalid state;
3. a deterministic static check whose error names the supported replacement;
4. a behavior test that fails on the mistake;
5. prose only for judgment no executable check can decide.

Make the smallest in-scope change at the highest workable layer. Preserve unrelated behavior and user changes. Do not weaken an existing gate or broaden the cleanup to unproven sibling cases.

## Prove the rule

For every new enforcement, run it once against a real instance or deliberate minimal violation and capture the expected failure. Restore the valid state and run the same check successfully. Run the repository contract checks named by `.plumb/project.toml` and the relevant local test or lint entry point.

Return each mistake class, its evidence, the layer chosen, why a stronger layer was impractical, the failing and passing commands, and any class left unenforced.
