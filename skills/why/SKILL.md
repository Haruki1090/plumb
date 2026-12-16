---
name: why
description: "Recover why code or a decision exists when explicitly invoked with why, naze, doshite kono sekkei, or riyu wo oshiete."
disable-model-invocation: true
---

# Explain why it is this way

Run the read-only investigation in `playbooks/investigation.md`. Treat the decision record, not today's code shape, as the source for motivation.

Find the introducing commit, then follow later changes, reverts, review discussion, issue links, and relevant design records available within the authorized repository or connected read-only source. Use code only to identify what decision needs explaining and whether the old constraint still exists.

Separate the answer into:

- **recorded**: the author or reviewer stated the reason;
- **inferred**: the sequence of changes supports a reason but nobody recorded it;
- **unknown**: the available record does not answer.

Cite commits, review items, documents, and `path:line` locations. Quote sparingly and preserve the source's meaning. Do not convert a plausible explanation into fact, and do not invent a rationale because the current design looks sensible.

Return the reason, the alternatives or tradeoffs the record shows, what changed later, and what the record leaves unanswered.
