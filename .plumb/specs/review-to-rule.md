# A finding that comes back becomes a check

Decision: on 2026-11-29 the owner asked to put into structure what the pstack material showed. The
owner's merge into `main` is still the gate.

## The problem

pstack's author describes how the Grok Bot team got agents to merge most of their own pull requests
(the "All Code Is Slop" talk, AI Engineer 2026):

- Every correction to an agent becomes a lint rule or an API change, so it is not left as a sentence.
  Their lint rules grew from 7 to 167 in four months.
- A comment or a Markdown rule does not stop the next change. A check does, at the moment the code
  breaks it.
- Fix the inner loop first, and only then automate. Reverts were tracked at about 0.5% of 11,000
  pull requests a month.

A practitioner who follows the same approach runs a review, then sends every finding of Medium or
above through "encode lessons in structure", so the same finding does not come back.

plumb holds each piece separately, but nothing joins them:

- `plumb:pr-review` ends at the verdict. Nothing asks whether the same finding has come up before.
- `plumb:failure-to-rule` starts only when someone hands it a failure.
- `plumb:retro` mines "review comments asking for the same kind of change", but its Numbers table
  has no row for them. It also does not show how many corrections were turned into a check rather
  than into a sentence.

## End state

- **`plumb:pr-review` gets a short step before the report is returned, "5-x. Did this come back?"**
  - For each BLOCK and FIX finding, look for the same mechanism earlier in this repository: the
    failure records (`plumb-ledger failures`), and earlier review comments and fix commits for the
    same path or pattern (`gh` search over pull request review comments, `git log -S` / `-G`).
  - **Two occurrences of one mechanism make it recurring**, the same bar as the retro.
  - A recurring finding is listed in a new `Recurring` section of the report template. Each entry
    names the earlier occurrences, and the finding is handed to `plumb:failure-to-rule` with the
    layer order that skill already holds: API or module boundary, then a check, then a sentence.
  - A finding seen for the first time gets no section entry; the section reads `none` when empty.
  - The step reads and reports only. It does not file issues, post comments, or change rules
    without the owner.
  - Keep the step short. The skill is already about 20 KB, and size costs reasoning. Aim for about
    15 lines, plus about 8 in the template.
- **`plumb:retro`'s Numbers table gets two rows:**
  - `Recurring review findings (same mechanism, 2 or more)`: the count the history mining already
    finds.
  - `Corrections encoded: check / sentence`: of the failures and recurring findings worked this
    period, how many ended in a deterministic layer (an API change, a CI rule, a hook, a script)
    and how many ended in prose. Take it from the failure records' `layer` and the drafted change.
  - In "3. Choose at most three", one sentence: prefer a proposal that moves a correction from a
    sentence to a check, and say why when a sentence is the only option.
- **`plumb:failure-to-rule`** gets one line in its Report block, `Earlier occurrences: <n> (list)`,
  when it was started from a recurring finding. Its "same failure elsewhere" step already covers the
  search, so do not duplicate it.
- `docs/failure-taxonomy.md`: if it lists the entry points into `failure-to-rule`, add the review's
  recurring finding as one.
- CHANGELOG: one bullet. No `description:` line changes (rule 16 budget).

## Acceptance

1. `bash scripts/selftest.sh` and `bash scripts/check-harness.sh` exit 0, with no new `NG` line.
   `claude plugin validate .` passes.
2. The pr-review template's English structure words stay as they are. `Recurring` is added with the
   same rule (kept in English).
3. Any test or fixture that parses the review template (grep `scripts/` for `Residual risk accepted`
   or `What I did not look at`) still passes, and covers the new section if it checks sections.
4. The change adds no more than about 1.5 KB across the three skills.

## Not in this change

- A scheduled weekly routine. That needs the owner's consent to create a standing schedule.
- Turning any of plumb's own prose-only rules into checks. That is a separate change, measured with
  `plumb-process-eval`.
