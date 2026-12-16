---
name: sharpen
description: "Deepen and rewrite a task without widening it when explicitly invoked with sharpen, sharpen shite, motto fukaku, or kadai wo fukamete."
disable-model-invocation: true
---

# Sharpen a task

Use the current request and the raw artifacts it points to. Do not add deliverables, stakeholders, or adjacent cleanup.

1. State the professional standard the request currently omits.
2. Name the least-processed evidence to inspect before acting, such as source, traces, raw data, user behavior, or the introducing commit.
3. Name the concrete methods and tools that fit that evidence.
4. Define the observation or command that could prove the result wrong.
5. Rewrite the request so it asks for that deeper investigation and proof while preserving its original scope, permissions, and output.

If a reversible experiment can settle an implementation choice, route it through `playbooks/prototype.md` and ask the rewritten prompt to recommend from the observed result. Leave product preferences and other choices that evidence cannot settle to the owner.

Return the four-part diagnosis and then the rewritten prompt. Do not implement the rewritten task unless the user also asked for execution.
