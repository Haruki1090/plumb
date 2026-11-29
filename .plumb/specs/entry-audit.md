# Did the entry fire in real sessions

Decision: on 2026-11-29 the owner approved a weekly table of whether plumb's entry fired when it
was due, read in `plumb:retro`. The owner's merge into `main` is still the gate.

## The problem

`plumb-process-eval` measures the entry on fixed prompts in a fixture repository. It cannot say what
happens in the owner's real sessions, where prompts are longer, work spans many turns, and the card
competes with everything else in context. The 0.35.0 entry gives each task a visible line,
`playbook: <file>` or `playbook: skip: <reason>`, so a transcript now records what the session said
was due. Nothing reads it.

## End state

A read-only command, `plumb-entry-audit`, reads Claude Code transcripts on this machine and prints
one table of how the entry behaved. It never prints prompt text, file contents or paths outside the
plugin; only counts, the playbook file names and session ids.

- **Input:** `--since YYYY-MM-DD` (required), `--until` (default today), `--projects-dir` (default
  `~/.claude/projects`, repeatable, so another account's directory can be added). `--json` prints the
  rows instead of the table.
- **What counts as a session:** a top-level `*.jsonl` transcript whose first timestamp is in the
  period, with at least one human message (a user message whose text does not start with `<`).
  Sidechain records (`isSidechain`) are not the main session and are skipped. A session whose first
  human message starts with the process eval's prompts (`evals/process/cases.csv`) is skipped, so
  eval runs do not count as real work.
- **What it reads, per session:**
  - every `playbook:` line in the main session's assistant text, with the same `line_re` the process
    eval uses (import it from `scripts/process-eval.py`; do not copy the regex);
  - what the main session opened, with the same `opened_by` as the process eval. The plugin
    directory is any path under `.../plugins/cache/plumb/plumb/<version>/` or the plumb checkout the
    command runs from; resolve both and pass each to `opened_by`;
  - whether the session changed files (an `Edit`, `Write` or `NotebookEdit` call, or a Bash
    `git commit`) and whether it delegated (an `Agent` call);
  - the plumb version, from the card's first line in the session (`plumb session card (plumb X;`)
    or, failing that, the version in the cache path the session opened. `unknown` otherwise.
- **The table**, per plumb version and in total:

  | Row | Meaning |
  |---|---|
  | sessions | sessions in the period |
  | with the card | sessions whose context shows the session card |
  | named a playbook | at least one `playbook: <file>` line |
  | named and opened it | every named file was opened in the same session |
  | named, not opened | a named file never opened (list the file names and counts) |
  | skipped | at least one `playbook: skip:` line and no named file |
  | skipped, then changed files or delegated | the skip proxy worth a look |
  | no line | changed files or delegated, and wrote no `playbook:` line at all |

  Each count shows `n/sessions`. `named and opened it` also shows `n/named`.
- **`plumb:retro`** gets one Numbers row, `Entry fired (named and opened / named; no line)`, and one
  sentence on where it comes from: `plumb-entry-audit --since <period start>` on the owner's machine;
  in a cloud session the transcripts are absent, so the row reads `not read: no local transcripts`
  under step 0's rule.
- `docs/commands.md` is not on main yet; add the command to the router's command table in `SKILL.md`
  in one row, and a row in `docs/enforcement.tsv` only if it holds a rule (it does not: leave it).
- CHANGELOG: one bullet under the topmost released heading.

## Acceptance

1. `scripts/test-entry-audit.py` runs on synthetic transcripts under a temporary directory and checks
   every row above, the eval-prompt skip, the sidechain skip, the version detection, `--json`, and
   that no prompt text reaches stdout (plant a unique string in a prompt and assert it is absent).
   It is wired into `scripts/selftest.sh` the way `test-process-eval.py` is.
2. `bash scripts/selftest.sh` and `bash scripts/check-harness.sh` exit 0 with no new `NG`.
3. Run on this machine with `--since 2026-11-22`, it exits 0 and prints the table; the numbers go in
   the PR body only, not into the repository.
4. No network, no writes outside stdout.

## Not in this change

- Judging whether the named playbook was the right one. That needs a judge over the prompt, and the
  process eval already measures it on fixed prompts.
- Running it in the cloud routine.
