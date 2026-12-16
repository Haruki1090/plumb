---
name: automate-me
description: "Create or revise one personal working-mode skill when explicitly invoked with automate-me, watashi no yarikata wo skill ni, konomi wo jidoka shite, or mode wo tsukutte."
disable-model-invocation: true
---

# Turn working preferences into a mode skill

Create or update exactly one personal `-mode` skill. Use the current conversation and examples the user supplied. Inspect other conversation history only with explicit permission and only within the named workspace or source.

1. Find an existing matching mode skill in the user-authorized project or personal skill location. Update it when the user asked to update; do not create a competing source of truth.
2. Extract repeated, consequential preferences. Separate explicit user rules from patterns inferred from examples. Do not encode a one-off correction as a universal rule without supporting evidence.
3. Group only the rules that change agent behavior, such as response form, autonomy limits, verification, delegation, code discipline, or delivery process. Drop generic advice.
4. Draft one concise skill using the current runtime's skill-authoring conventions. Make its description discriminate the user's handle or explicit mode invocation. Preserve authorization boundaries and keep explicit-only invocation unless the user requested automatic selection.
5. Show any inferred rule and its evidence before treating it as the user's standing preference. Apply feedback in place.
6. Run the installed skill validator and any repository skill checks that cover the target.

If project versus personal installation is unresolved, prepare the draft without installing it and ask one concise location question. Do not publish, open a pull request, or read unrelated private transcripts unless the user separately authorizes that action.

Return the skill path or draft, the preferences encoded and their evidence class, validation commands and results, and unresolved preferences left out.
