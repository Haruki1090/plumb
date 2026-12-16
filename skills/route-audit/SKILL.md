---
name: route-audit
description: "Audit actual local skill and agent activity without exporting conversations."
disable-model-invocation: true
---

# Route audit

Use the requested local dates, defaulting to today. Run the bundled bin/plumb-route-audit with --since YYYY-MM-DD and --until YYYY-MM-DD. Keep reports local. Read docs/controls.md for scope.

Compare each runtime to docs/role-map.md and the runtime adapter. Separate requested roles from confirmed launches, tool errors and missing outcomes. Check whether a refusal was followed by a permitted fallback. Distinguish judge self-reports from independent evidence. Do not infer missed triggers from a zero count alone. Return denominators, examples without prompt text, blind spots and the smallest change worth testing.
