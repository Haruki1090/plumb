---
name: mode
description: "Apply plumb's focused working mode when explicitly invoked with mode, plumb mode, plumb fudo de, or kono modode susumete."
disable-model-invocation: true
---

# Plumb mode

Start by stating the user's goal and the smallest coherent result that meets it. Then work through the result and its relevant checks.

Read the repository's root `SKILL.md` before choosing a workflow. In an OpenAI coding runtime, also read `docs/openai-runtime.md`; it adapts roles, tools, paths, and return values without replacing the shared playbooks. Use the narrowest matching playbook. For work with no matching row, use `playbooks/designing-a-run.md`.

Keep these rules active for the invocation:

- Preserve the user's scope and existing authorization. A workflow does not authorize publishing, deployment, external messages, destructive changes, or unrelated cleanup.
- Prefer the smallest change that proves the requested outcome. Read a named principle in full only when its decision criterion applies, and say which decision it changed.
- Delegate only when the user asked for agents or the selected playbook requires a role. Apply the runtime adapter when it does.
- For non-trivial work, keep the required independent-judge line visible. A same-family second pass is useful but does not satisfy a different-family requirement.
- Run checks you can run yourself. Report claims as measured, inferred, or guessed, and name what was not checked.
- Use `docs/writing.md`, or `docs/writing-ja.md` for Japanese prose, for material written for a person.

Choose the checks that match the task as it evolves. At a new public boundary, sketch the types and error paths before editing callers. For a performance claim verify the work actually ran, compare identical inputs, and give the sample range. For a repeated failure show a failing case and move the rule into a check. For long work use a local decision log. Re-evaluate the route when the user changes the goal or a read-only task grows into a change. A continuation of the same task keeps its existing evidence.

For explicit controls see `docs/controls.md`. When comparing candidates isolate their writes, set common success criteria before reading results and verify the integrated output. Keep an unavailable role visible. Never substitute a second opinion for a different-family verdict.

Return the result first, followed by the evidence, remaining uncertainty, and the next authorized step if one remains.
