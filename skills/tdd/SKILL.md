---
name: tdd
description: "Fix a bug test-first when explicitly invoked with tdd, TDD de, saki ni shippai test wo kaite, or regression test kara hajimete."
disable-model-invocation: true
---

# Test-driven bug fix

Use `playbooks/fixing-a-bug.md` for diagnosis and `playbooks/writing-tests.md` for the regression test. TDD here means the observable failure runs before the production fix.

1. State the intended behavior, current behavior, affected path, and smallest deterministic reproduction.
2. Choose the closest existing test level that can observe the behavior without broad new infrastructure.
3. Add one focused behavior test. Run it before editing production code and capture the exact failure and exit status. A test that passes or fails for another reason is not red evidence.
4. Make the smallest root-cause fix that satisfies the behavior and preserves nearby contracts.
5. Run the same test and capture the passing status. Then run the relevant neighboring repository checks.

Do not weaken assertions, encode the current implementation, or build a large mock system for a small defect. Preserve unrelated test and fixture changes.

If no practical failing test exists, stop calling the work TDD. Report the obstacle and propose the closest executable reproduction. Proceed with that substitute only when the user's request already authorizes a non-TDD fix or they accept the change in method.

Return the red command and failure, the production change, the green command and result, nearby validation, and any behavior the test does not cover.
