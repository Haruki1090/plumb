---
name: swarm
description: "Partition independent work or race solutions with bounded concurrency."
disable-model-invocation: true
---

# Swarm

Accept a goal, number of workers, and strategy (partition, race, or mixed). Default to partition. Read playbooks/fan-out.md and the root runtime adapter. Record the completion test, available slots, worker roles, per-worker write paths and dependencies before launching anything. Limit the count to available capacity and queue the rest.

Partition distinct outputs. For a race give each worker the same input and its own workspace. Agree on first verified pass or rank all before the race. For a mixed run race within each partition. Use the same base and proof command in each brief.

Track each launch, refusal, retry, result and missing output. On first verified pass stop only redundant workers you own, collect their final states, and keep completed artifacts. Never retry a failed write without checking what it changed. Run the integration check after resolving overlaps. Return one row per worker with scope, evidence and disposition, then one overall result. With no authorized runner, report that limit and perform the independent slices locally in sequence.
