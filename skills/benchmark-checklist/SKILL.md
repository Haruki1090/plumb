---
name: benchmark-checklist
description: "Check whether a measured speedup or regression is credible."
disable-model-invocation: true
---

# Benchmark checklist

Write the exact claim with workload, unit and percentile. Inspect the timed region, warmup, cache state, machine load, resource limits and competing work. Confirm the result was consumed, work counts match, and neither side silently failed, timed out or skipped data.

Use identical inputs and realistic concurrency. Alternate baseline and candidate, retaining each run. Compare ranges and a central statistic. Identify the limiting resource from a profile and measure the end-to-end effect. For an explicitly requested estimate label a single run as such. Report inconclusive when noise obscures the difference or correctness, tuning or bottleneck evidence is missing. Give the rerun command, sample count, units, range and failures.
