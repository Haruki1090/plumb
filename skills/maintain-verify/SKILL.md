---
name: maintain-verify
description: "Refresh project verification after behavior or tooling changes."
disable-model-invocation: true
---

# Maintain verify

Read skills/verify-init/SKILL.md and skills/verify/SKILL.md. Identify the baseline revision and map changed public behavior to existing scenarios. Run the old checks against the baseline first. Classify failures as product regression, environment, obsolete expectation or missing scenario using code and owner requirements.

Preserve regression coverage. Change only authorized scenarios, fixtures or commands. Demonstrate that a broken behavior fails the revised check, rerun on the intended revision, and report old and new coverage, unresolved blockers and the recorded scenario paths. Never convert an unavailable check to success.
