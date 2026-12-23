# Lane brief

Write one file per lane from this template. **Keep the headings exactly** — `plumb-lead-grade`
checks for them, and a missing heading is the first sign of a brief that will come back wrong.
Do not paste coordinator history; hand over only what this lane needs.

**When the lane fixes something, fill Inventory before Range.** A bug report or a review finding names
one instance; the range comes from every hit of its kind. Handed over one instance at a time, the
rest come back one review round at a time. Run the search yourself and paste its hits: "check for
others" in the brief is not an inventory. If one place can remove the whole kind, the brief names
that place instead of a fix per hit.

```markdown
# Lane <item>: <short title>

## Range
Files and areas this lane may change. Anything else is out of range.

## Material
The failing output, repro steps, lines involved, issue text, the base SHA read.

## Inventory
The kind of problem in one line, wider than the instance reported. The searches that list every
instance, over the whole repository, documents and tests included: `git grep` for each wording it
takes, or a listing of the parts when the text is not in the source (a binary file, generated
output). For a behaviour that was removed or changed, search what the old behaviour told people,
not only its name. Every hit, marked fix or leave with the reason. Not a fix: `none`, with the reason.

## Do not touch
Surfaces other lanes own, shared files held back for a later barrier, public interfaces.

## Acceptance
Observable conditions for done, and the exact checks to run. For a fix, rerun the
Inventory searches at the final commit: every hit is fixed, or marked leave with its reason.

## Return
- Commit locally on this branch. Do not push, open a PR, or create spec or plan files.
- Do not open extra panes or tabs.
- Stop and write the report instead of deciding when the range or acceptance is unclear, or when
  the same check fails twice for the same reason.
- An instance the Inventory missed goes in the report, with the search that finds it.
- Write the report to <absolute path>: what changed, checks run with exit status, open caveats.
- Reply with the report path only.
```
