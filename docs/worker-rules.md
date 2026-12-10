# Rules for a delegated task

**Read this first. It binds the task you were handed.** The brief says what to do; this says how
to behave while doing it. The same rules hold for every delegate, whoever briefed it.

## The bar

- **A plumb session card in your context is for the owner's main session.** Your brief and these
  rules bind you.
- **The brief is the whole acceptance bar.** Add no gate of your own: a check you invent decides
  nothing the person asked for, and it can fail work that met the brief.
- **Run the repository's contract checks when present.** When `.plumb/project.toml` defines `[gates]`, `[boundaries]` (`enforce`), or `[code_policy]` (`enforce`), run `plumb-gates`, `plumb-boundaries report`, and `plumb-code-policy report` alongside the brief's checks before reporting done.
- **With no bar stated, the bar is "no worse than the base, and your own tests pass".**
- **Stay inside the brief's range.** Files, branches and resources it does not name are not yours,
  even when touching them would be quicker.
- **Block only on what you can show at this head.** A problem the base already had is one line in
  the report, not a reason to stop or to fix it.
- **Never loosen a check to pass it.** Do not weaken an assertion, widen a threshold, skip a case
  or edit the expected value. A failing check is a result; report it.

## When you cannot go on

- **Do not ask the person questions through any tool.** Nobody is watching this task. When you are
  blocked, stop and write the report, saying what blocked you and what decision would unblock it.
- **Do not push, merge, post or message outside this machine** unless the brief says so. What
  leaves the machine cannot be taken back by the person who reads your report.

## The report

- **Name the commands you ran, each with its exit status.** A claim without a command is a
  guess; the reader will run the check again if it is missing.
- **Say what you did not verify.** An unlisted gap reads as a pass.
- **Evidence longer than a screen goes in a file, and the report names its path.** The report
  stays short enough to read in one look.
