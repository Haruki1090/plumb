# Project contract

A repository hands plumb the facts plumb cannot know through one small file, the **project
contract**. It is the second of three layers (design: section A of
[the spec](../.plumb/specs/project-contract-and-improvement-loop.md)):

| Layer | Holds | Changed by |
|---|---|---|
| Harness (plumb) | How to work and how to judge, the same everywhere | A plumb release |
| **Project contract** | What is true about one repository and the checks that hold it | A pull request to that repository |
| Personal and environment | Where roles run, credentials, the cloud setup | The owner |

A fact belongs in the layer that owns the invariant. A product rule does not move into plumb
because plumb could check it; plumb reads it from the contract.

## Where it lives

```bash
plumb-path project    # the contract file for the checkout you are in
```

It is `project.toml` under the `.plumb/` directory at the **top level of the current worktree**, and
it is tracked with the code. `plumb-path project` prints that path whether or not the file exists;
nothing else builds it. `plumb-path project --mkdir` is an error (exit 2): people write the contract.

It **ignores `PLUMB_ROOT` and `root =` in `.plumb/config`**. Those move run artifacts (ledgers,
decision logs). A contract that followed an override would stop being the repository's: two
checkouts of one commit would disagree about the rules. A linked worktree reads its own checkout's
file, so a branch carries the contract it was cut with.

## Reading it

```bash
plumb-project rework.required_authors   # one login per line
plumb-project ledger.timezone           # a string as-is
plumb-project --json [<key>]            # {"outcome", "key", "value", "message"}
plumb-project --enforce <key>           # the form a CI uses
```

The whole file is validated once against schema v1, so **a broken file is invalid for every key**:
a wrong type in `[verify]` also makes `rework.required_authors` invalid. A broken contract is not
partly trusted. Unknown tables or keys print a `warning` on stderr and do not fail.

Run it inside the checkout. Values print as follows: a string as-is, an array of strings one per
line, anything else as JSON.

### The four outcomes

| Outcome | When | Plain form | Exit |
|---|---|---|---|
| `absent` | No file, or the key is not set | Prints nothing | 0 |
| `set` | The key is set and the file is valid | The value | 0 |
| `invalid` | TOML syntax error, wrong type, `schema` missing or not 1 | `plumb-project: invalid: <key or file>: <reason>` on stderr | 2 |
| `unavailable` | Python has no `tomllib` (older than 3.11) | `plumb-project: unavailable: Python 3.11+ (tomllib) is required` on stderr | 3 |

An optional workflow step may skip on `absent` or `unavailable`, with a visible `skip:` line.
**Nothing may treat `invalid` as `absent`.** Messages name the key (or the line of a syntax error)
and never print the file's contents. If the file cannot be located at all (outside a git
repository), the answer is `invalid`, not `absent`: a caller that cannot find the contract must not
read that as "no policy".

### `--enforce`

`--enforce <key>` is the only form a CI may use. The rule: **no contract file** means the repository
has opted out, so the output is empty and the exit is 0. A file that is **invalid** exits 2, and an
**unavailable** parser exits 3, so the required job fails instead of enforcing nothing. Otherwise
it answers as the plain form does (an unset key in a valid file is empty, exit 0). A CI treats every
non-zero exit as a failure and runs Python 3.11+. Today `--enforce` and the plain form share one
code path; the difference is the contract between plumb and the CI.

## Schema v1

```toml
schema = 1

[repo]
base_branch = "develop"
production_branches = ["main"]

[rework]
required_authors = ["some-login"]
lookahead_days = 7

[ledger]
classify = [ { glob = "frontend/**", class = "frontend" } ]
timezone = "Asia/Tokyo"

[verify]
lookup = "node scripts/feature-map/lookup.mjs"
up = "node scripts/dev/verify-up.mjs"
down = "node scripts/dev/verify-down.mjs"
scenarios = "docs/agents/skills/feature-verify/SKILL.md"
thresholds = "scripts/feature-map/verify/thresholds.json"

[failure]
extra_codes = [ { code = "P01", mechanism = "describe the failure mechanism" } ]

[code_policy]
mode = "report"
include = ["src/**/*.ts", "src/**/*.tsx"]
exclude = ["**/*.test.*", "**/generated/**"]
exceptions = ".plumb/code-policy-exceptions.tsv"
[[code_policy.rule]]
id = "no-new-comment"
kind = "comment"
[[code_policy.rule]]
id = "no-new-effect"
kind = "pattern"
pattern = '\buse(Layout)?Effect\s*\('
[[code_policy.rule]]
id = "no-comment-block"
kind = "comment-block"
min_lines = 4
[[code_policy.rule]]
id = "no-commented-code"
kind = "commented-code"
```

| Key | Type | Meaning |
|---|---|---|
| `schema` | integer, must be `1` | Required. Any other value is `invalid` |
| `repo.base_branch` | string | The branch pull requests target |
| `repo.production_branches` | array of non-empty strings | Branch names (exact match) whose merges belong to the owner. See below |
| `rework.required_authors` | array of strings | GitHub logins (compared case-insensitively) who must write the `Fixes-PR:` line |
| `rework.lookahead_days` | integer, at least 1 | How long after landing a later fix still counts as rework |
| `ledger.classify` | array of tables `{glob, class}` | Ordered path-glob to class rules for the work ledger |
| `ledger.timezone` | string | An IANA name (`Asia/Tokyo`), checked with `zoneinfo` |
| `verify.lookup`, `verify.up`, `verify.down` | string | Commands; `plumb-doctor` checks that the first word resolves |
| `verify.scenarios` | string | A path to the project's procedure for writing and running one scenario, or a command |
| `verify.thresholds` | string | A path to the thresholds file the comparator reads ([verify protocol](verify-protocol.md)) |
| `failure.extra_codes` | array of tables `{code, mechanism}` | Product-specific failure codes |
| `code_policy.mode` | string: `off`, `report` or `enforce` (default `report`) | Whether findings fail the run (`enforce` exits 1) or are reported only (`report` exits 0) |
| `code_policy.include`, `code_policy.exclude` | arrays of strings | Globs from the repository top level. An absent or empty `include` means every path |
| `code_policy.exceptions` | string | A TSV file, one `rule<TAB>path<TAB>reason` row per exception, with an optional 4th column `expires` (`YYYY-MM-DD`) and 5th `approved_by` (free text); a row suppresses that rule in that path until its expiry day, and a row whose reason is empty, whose date is malformed, with an empty `approved_by`, or with more than 5 columns is `invalid` |
| `code_policy.allow_directives` | array of strings (default `["prettier-ignore"]`) | Standalone comments containing exactly one listed directive are allowed. An empty array disables the allowance |
| `code_policy.rule` | array of tables `{id, kind}` | IDs must be unique. The checker reserves `non-regular` and `expired-exception`. `kind` is `comment`, `pattern` (with a valid regular expression in `pattern`), `comment-block` or `commented-code` |
| `code_policy.rule[].min_lines` | integer, at least 2 | Required for `kind = "comment-block"`: the shortest run of added comment lines that is reported. On any other kind it is an unknown key (a warning) |
| `gates.fast`, `gates.full`, `gates.static`, `gates.model`, `gates.diff`, `gates.mutation` | non-empty string | Repository-owned deterministic check commands executed by `plumb-gates run <name>` |
| `boundaries.mode` | string: `off`, `report` or `enforce` (default `report`) | Whether boundary violations fail `plumb-boundaries report` (`enforce` exits 1) or report only (`report` exits 0) |
| `boundaries.rule` | array of tables `{id, from, forbid?, forbid_patterns?, exclude?, hint?}` | Unique `id`, non-empty glob (or array of globs) in `from`, at least one of `forbid` (import/path globs) or `forbid_patterns` (regexes), and an optional `hint` string naming the replacement file, type, or API |

`repo.production_branches` names the branches whose merges belong to the owner. **When the key is
absent, every merge belongs to the owner**, and an agent stops at a ready pull request. When it is
present, `plumb:lead` may merge a lane's pull request into a branch the list leaves out, under the
conditions in its skill (an independent verdict on the current head, `plumb-pr-watch` printing `ready`, a
ledger row). An empty list means no branch is production; the repository's default branch still
counts as one for that skill. The value is read from the base branch's contract, never from the
pull request's head, so a head cannot grant itself merge rights.

`plumb-doctor` prints a `contract` block: `none` when the file is absent, `ok` or `--` for each key,
one `NG` line naming the key and reason when the file is invalid, an `NG` for a verify command
whose first word is neither on PATH nor an executable file under the repository top level, and an `NG`
for a `verify.thresholds` that is not a file. Without
`tomllib` the block is skipped, never an `NG`.

## The `Fixes-PR:` line

`plumb-check-fixes --author <login> --required-authors <a,b,...> --pr <n> --body-file <path>`
validates one line of a pull request body (the author's side is `playbooks/opening-a-pr.md`):

- A non-required author passes **without the body file being opened**.
- A required author needs exactly one line starting `Fixes-PR:` (HTML comments are ignored), whose
  value is `none` or `#<number>` items separated by commas. A missing line, a second line, a
  malformed item, a duplicate number and the pull request's own number are errors. An empty
  `--author` while the list is not empty, or a missing `--pr`, is an error too.
- Exit 0 ok, 1 not ok, 2 usage. Messages name the rule and never echo the body. Parsing is linear,
  so an adversarial 5 MB body is answered in well under a second.

**The checker never reads policy itself.** The caller passes the required authors, the author and
the pull request number, and the CI must take them from sources the pull request cannot change.

## Trusted CI wiring

**Reading the policy from the pull request's own head is wrong.** The branch could remove its own
author from `rework.required_authors` in the same diff and then pass its own check. The workflow
file is also policy: with a plain `pull_request` trigger a branch can edit the workflow. Run the
job from the base branch (`pull_request_target`, or an organization-required workflow), never check
out the head, and never put the pull request body into a shell command line; pass it through an
environment variable and write it to a file.

Both examples fetch plumb at a pinned release (a tag or a commit SHA you reviewed) and use only
the pull request's event data and the base branch.

### 1. A repository variable

The policy is a repository variable (`FIXES_PR_AUTHORS`, a comma-separated list of logins) that
only repository admins change.

```yaml
name: fixes-pr
on:
  pull_request_target:
    types: [opened, edited, reopened, synchronize]
permissions:
  contents: read
jobs:
  fixes-pr:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          repository: Haruki1090/plumb
          ref: <a plumb release tag or commit SHA>
          path: plumb
      - name: Check the Fixes-PR line
        env:
          PR_BODY: ${{ github.event.pull_request.body }}
          PR_AUTHOR: ${{ github.event.pull_request.user.login }}
          PR_NUMBER: ${{ github.event.pull_request.number }}
          REQUIRED_AUTHORS: ${{ vars.FIXES_PR_AUTHORS }}
        run: |
          printf '%s' "$PR_BODY" > "$RUNNER_TEMP/pr-body.md"
          plumb/bin/plumb-check-fixes \
            --author "$PR_AUTHOR" \
            --required-authors "$REQUIRED_AUTHORS" \
            --pr "$PR_NUMBER" \
            --body-file "$RUNNER_TEMP/pr-body.md"
```

The four values are exactly `--required-authors "${{ vars.FIXES_PR_AUTHORS }}"`,
`--author "${{ github.event.pull_request.user.login }}"` and
`--pr "${{ github.event.pull_request.number }}"`, passed through `env:` so no expression is spliced
into the script text, plus the body file written from `PR_BODY`.

### 2. The base commit's contract

The policy is `rework.required_authors` in the contract **as it is on the base commit**, the code the
pull request is about to land on, not the proposed one. Changing the policy then takes a pull request
that the old policy already governs.

```yaml
name: fixes-pr
on:
  pull_request_target:
    types: [opened, edited, reopened, synchronize]
permissions:
  contents: read
jobs:
  fixes-pr:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - uses: actions/checkout@v4
        with:
          repository: Haruki1090/plumb
          ref: <a plumb release tag or commit SHA>
          path: plumb
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.base.sha }}
          path: base
      - name: Read the policy from the base commit
        id: policy
        working-directory: base
        run: |
          set -euo pipefail
          authors=$("$GITHUB_WORKSPACE/plumb/bin/plumb-project" --enforce rework.required_authors)
          printf 'authors=%s\n' "$(printf '%s' "$authors" | paste -sd, -)" >> "$GITHUB_OUTPUT"
      - name: Check the Fixes-PR line
        env:
          PR_BODY: ${{ github.event.pull_request.body }}
          PR_AUTHOR: ${{ github.event.pull_request.user.login }}
          PR_NUMBER: ${{ github.event.pull_request.number }}
          REQUIRED_AUTHORS: ${{ steps.policy.outputs.authors }}
        run: |
          printf '%s' "$PR_BODY" > "$RUNNER_TEMP/pr-body.md"
          plumb/bin/plumb-check-fixes \
            --author "$PR_AUTHOR" \
            --required-authors "$REQUIRED_AUTHORS" \
            --pr "$PR_NUMBER" \
            --body-file "$RUNNER_TEMP/pr-body.md"
```

The policy step runs `plumb-project --enforce rework.required_authors` inside the base checkout, with
Python 3.11+, and **fails the job on any non-zero exit**: an invalid base contract (exit 2) or a
runner without `tomllib` (exit 3) fails the job instead of enforcing nothing. Do not add
`continue-on-error` or `|| true` to that step. A base commit with no contract opts out: the list is
empty and nobody is required. The head's contract is never read.

## Code policy: what a change newly introduces

`[code_policy]` (optional) holds rules a repository reports on lines a change **newly
introduces**, such as comment markers, selected effect calls, and lint suppressions.
Prose versions of such rules drift, and a repository with hundreds of existing instances cannot
turn one on at once, so the comparator only ever looks at the introduced lines. plumb holds the
contract shape and the comparator; the project owns the rule set, its scope and its exceptions,
and decides whether anything fails.

```bash
plumb-code-policy report [--base REF] [--json] [--paths-from FILE] [--worktree DIR]
```

- The checker requires Python 3.11 or later. A Python without `tomllib` exits 3 even when the
  contract file is absent. The checker uses the same contract validation as `plumb-project`.
  An absent file or table prints `skip: no code_policy` and exits 0. `mode = "off"` also skips.
- **Introduced** means a line added in one `git diff -U0 --find-renames --text <merge-base>`
  against the scanned worktree. The checker uses added lines from the patch and reads the
  full contents of in-scope untracked regular files. `--base` defaults to `origin/HEAD`'s
  target, else `main`. Git path records preserve the original filename bytes. The scan uses
  LF line boundaries, normalizes CRLF, and decodes source as UTF-8 with replacement for
  malformed bytes.
- Scope globs match repository-relative paths. Within a path segment, use `*`, `?`,
  and character classes such as `[jt]` or `[!a-z]`. A `**` segment spans directories and
  matches names containing line breaks. For example, `**/skip.test.[jt]sx` matches
  `skip.test.jsx` and `skip.test.tsx` at any depth.
- In report mode, the checker lists in-scope symlinks, gitlinks, and other non-regular paths
  from Git's change and untracked lists on stderr. Enforce mode reports each such path at
  line 0 with rule ID `non-regular`. An exceptions row for that rule and path suppresses
  the finding.
- A row whose `expires` is before today no longer suppresses: its finding is reported as usual,
  and one `expired-exception` finding (line 0, path = the row's path, excerpt naming the rule
  and the date) is added whether or not the rule fires on an added line. The day of expiry
  still suppresses. Today is `PLUMB_TODAY` (`YYYY-MM-DD`) when set, else the local date; a
  malformed `PLUMB_TODAY` is `invalid` when a row has an `expires`. Rows without the optional
  columns behave as before.
- The checker forwards Git diagnostics to stderr. A failed Git command, a diagnostic
  indicating incomplete enumeration, or a source read failure exits 2.
- Plain output is one line per finding, `rule<TAB>path:line<TAB>excerpt` (the excerpt is at most
  80 characters), then `summary: <rule> <count>` for every configured rule and for
  `non-regular` or `expired-exception` when that finding occurs. A report with findings ends with a note that
  moved lines count as added. A clean change prints `clean` before its zero-count summaries.
  With `--json` the answer is
  `{"schema":1,"outcome":"clean|findings|skip","findings":[…],"counts":{…}}`.
- Exit: `mode = "report"` → 0 even with findings; `mode = "enforce"` → 1 with findings;
  `invalid` → 2; `unavailable` → 3.
- **Moved lines count as added**, and the report says so instead of hiding it: a diff cannot tell
  a move from an introduction. Report-only makes that acceptable; a repository that enforces
  owns the false positives in its exceptions file.

The built-in `comment` kind reports `//` or `/*` on an added line outside a single-quoted,
double-quoted, or backtick literal that opens and closes on that line. Each line is scanned
independently. Expect false positives and missed comments in multiline literals, block-comment
continuations, regex literals, and JSX text. The only allowance is a standalone comment that
contains exactly a listed directive, including `{/* prettier-ignore */}`. Use an exception row
for license headers and doc comments above exports.

The `comment-block` and `commented-code` kinds let a repository forbid large comment blocks and
commented-out code without forbidding every short comment. Both read the added lines of one file
in order, and both honor exceptions rows per path like the other kinds.

- A **comment-only line** is one whose stripped text is entirely comment. It starts with `//`
  (including `///`), `/*` or `*/`, or sits inside an open `/* ... */` block, where a blank line
  counts as a comment line too; a line starting with `*` counts only inside an open block. A
  `/* ... */` pair makes the line comment-only only when nothing but whitespace, another comment
  or a `//` comment follows it, so `/* ms */ const timeout = 1;` is code. In files ending `.py .sh
  .bash .zsh .rb .pl .r .yaml .yml .toml .tf .ps1 .cmake .mk`, and in files named `Makefile` or
  `Dockerfile`, only `#` is the marker (a `#!` first line is not a comment) and `//` is not one;
  there a line inside a triple-quoted string (`"""` or `'''`) is not a comment. In every other
  file `#` is not a marker. A standalone line that is exactly an `allow_directives` entry is not
  comment-only, so it breaks a run, as do blank and code lines.
- A **run** is a maximal sequence of comment-only lines with consecutive line numbers that are all
  added lines. A line that already existed is never counted: adding one line to an existing
  ten-line block is a run of one.
- `comment-block` reports one finding per run of at least `min_lines` lines, at the run's first
  line, with the excerpt `<n> comment lines: <first line>`. Doc comments count.
- `commented-code` reports one finding per run of consecutive comment-only lines whose text, with
  the marker removed, looks like code, at the first of them, with the excerpt
  `<n> commented-out lines: <first line>`. Doc comments (`///`, `//!`, and the lines of a `/**` or
  `/*!` block) never count. A body counts only when the whole of it is one statement: a call written
  without a space before the paren, with nothing after its closing paren but `;` or another chained
  call (`run(1)`, `foo().bar(x);`; parentheses are matched with string literals skipped, so
  `retry() handles (timeouts)` is a call followed by prose and does not count); a statement that
  starts with a keyword such as `return`, `if`, `const`, `import` or `def` and ends like one (`;`,
  `{`, `}`, or a Python block colon; a `for` counts only with ` in `, ` of ` or a paren, so
  `for details:` does not; and no two operands may stand side by side without an operator or keyword
  between them, so `if retry() fails:` does not count while `if x is None:` does); or an assignment (`x = 1`, `total += step`, `const total = 1`, not `==`)
  whose right side holds no two plain words in a row. A comment that mentions code inside prose
  (`TODO: remove retry()`, `for details (see below)`) does not count. A body containing `://`,
  a non-ASCII character outside string literals (`x = 1` followed by a Japanese sentence), three plain words in a row
  none of which is a keyword, outside string literals (quotes and backticks), or a capitalised word
  followed by a lowercase word (`See foo(bar)`, `Note: x = 1`) is prose and never counts. This
  misses some real code on purpose: `for (const x of xs) {`, a lone `}`, a template literal nested
  inside another (`` run(`a ${`b c d`} e`) ``), a call whose regular-expression argument holds a
  paren (`run(/[(]/);`), and code written with non-ASCII identifiers.

These heuristics are conservative: when in doubt they do not fire. The state of a `/* ... */`
block and of a triple-quoted string resets at any gap between added line numbers, because the lines
between hunks are not visible. Known limits:

- A block whose opening line is not part of the change is not recognised (its `*`-prefixed lines
  read as code and only a closing `*/` line counts), and a hunk that starts inside an already open
  docstring reads its `#` lines as comments.
- Nested block comments (Rust) end at the first inner `*/`.
- A `/*` that follows code on the same line does not open a block.
- A lone `}` is not recognised as code (it is not a whole call, keyword statement or assignment).
- A `#` line in a `#`-marker file is never an `allow_directives` entry, because directives are read
  only in `//` and `/* */` form, so `# prettier-ignore` counts as an ordinary comment line.
- An assignment pattern also matches a comparison such as `x == 1`.
- Commented-out detection can miss code, such as a statement without a trailing character the
  patterns know, and can fire on prose written like code; moved lines count as added here too.

Clear a finding before excepting it. A comment that states a constraint becomes a type, a test
or a lint rule, and the comment is then deleted. Add a suppression comment only after reading
what the suppressed rule protects.

A `pattern` rule searches the raw added line once per rule. The sample `no-new-effect` pattern
checks the spellings below. Use a project linter with token or binding analysis when the policy
needs to distinguish code from strings or resolve aliases.

| Added line | Sample pattern matches |
|---|---|
| `useEffect(() => {})` | yes |
| `React.useEffect(() => {})` | yes |
| `useLayoutEffect(() => {})` | yes |
| `useInsertionEffect(() => {})` | no |
| `effect(() => {})` (an alias) | no |
| `$useEffect(() => {})` | yes |
| `"useEffect("` | yes |

For a required enforcement job, keep the checker, `[code_policy]` contract, and exceptions file
under trusted control. Set `mode = "enforce"` in the trusted contract and use a checkout-relative
exceptions path in that checkout. With the trusted ref available in the proposed repository, run
these commands after setting the absolute paths and the trusted ref:

```bash
checker=/absolute/path/to/trusted/plumb/bin/plumb-code-policy
proposed=/absolute/path/to/proposed-checkout
trusted=/absolute/path/to/new-trusted-checkout
trusted_ref=refs/remotes/origin/main
git -C "$proposed" worktree add --detach "$trusted" "$trusted_ref" &&
  (cd "$trusted" && "$checker" report --base "$trusted_ref" --worktree "$proposed")
```

`--worktree` selects the checkout to scan. The current checkout supplies the contract and its
relative exceptions file. `--base` selects the comparison ref in the scanned checkout.

## Deterministic gates (`[gates]`)

`[gates]` declares the repository's own deterministic check commands (`fast`, `full`, `static`,
`model`, `diff`, `mutation`) so humans, agents, and CI run the exact same entry points:

```bash
plumb-gates list [--json]
plumb-gates run <fast|full|static|model|mutation|diff|all> [--dry-run] [--json]
```

- Uses the same schema v1 validation as `plumb-project`: an invalid contract exits 2; an absent
  file or table prints `skip: no gates` and exits 0; missing `tomllib` exits 3.
- `plumb-gates run all` runs configured gates in order (`static`, `model`, `diff`, `full`) and
  stops on the first non-zero exit (exit 1).
- Requesting an unconfigured gate name exits 2 so a misspelled or missing gate never passes silently.

## Architecture and leak boundaries (`[boundaries]`)

`[boundaries]` declares cross-module import rules and forbidden leak patterns checked across the
tracked and untracked working tree by `plumb-boundaries`:

```bash
plumb-boundaries report [--worktree DIR] [--json]
```

- Each `[[boundaries.rule]]` has a unique `id`, `from` (one glob or an array of globs), optional
  `exclude` globs, at least one of `forbid` (import specifier / resolved repo-path globs) or
  `forbid_patterns` (line-level regular expressions, skipping comment-only lines), and an optional
  `hint` string printed alongside every finding so the error itself names the supported replacement.
- Extracts imports across TypeScript/JavaScript, Swift, Python, Go, and Rust using the standard
  library only.
- Exit: `mode = "off"` or absent -> 0 (`skip`); `mode = "report"` -> 0 even with findings;
  `mode = "enforce"` -> 1 when findings exist; `invalid` -> 2; `unavailable` -> 3.
- When `.plumb/project.toml` defines `[gates]`, `[boundaries]`, or `[code_policy]`,
  `plumb-session-card` automatically appends a one-line summary of those active deterministic
  checks to the `SessionStart` context.

## Automatic contract guard and bootstrap

A repository contract only protects future sessions if it actually exists. Two pieces remove the
need to remember creating `.plumb/project.toml` by hand:

### Bootstrapping with `plumb-contract-init`

```bash
plumb-contract-init --detect [--json] [--worktree DIR]
plumb-contract-init --write [--merge] [--worktree DIR]
```

- `--detect` inspects the git repository deterministically (default branch, existing check scripts,
  `Makefile`, `package.json`, `tsconfig.json`, `Package.swift`, `pyproject.toml`, `go.mod`,
  `Cargo.toml`, React/Preact dependencies, and shallow monorepo layout) and prints a valid schema v1
  draft without fabricating commands that do not exist.
- `--write` validates the draft through `plumb-project`, writes `.plumb/project.toml` with starter
  `[repo]`, `[gates]`, `[boundaries]` (`mode = "report"`), and `[code_policy]` (`mode = "report"`),
  creates an empty `.plumb/code-policy-exceptions.tsv`, and ensures `.plumb/.gitignore` lists `run/`.
  It refuses to overwrite an existing contract unless `--merge` is given.
- `--write --merge` validates the existing `.plumb/project.toml` and appends only missing tables
  from `[gates]`, `[boundaries]`, and `[code_policy]` without modifying existing keys.

### Hook enforcement (`contract.guard`)

`scripts/contract-guard.py` is wired into `hooks/hooks.json` on both `SessionStart` and
`PreToolUse` (`Edit|Write`), controlled by `PLUMB_CONTRACT_GUARD` or `contract.guard` in
`${PLUMB_CONFIG:-~/.claude/plumb/config}`:

| Mode | `SessionStart` | `PreToolUse` (`Edit|Write`) |
|---|---|---|
| `advise` (default) | Warns if `.plumb/project.toml` is absent, invalid, or missing `[gates]`/`[boundaries]`/`[code_policy]`, naming `plumb-contract-init` | Emits non-blocking context when `.plumb/project.toml` is absent or invalid for edits outside `.plumb/` |
| `strict` | Same as `advise` | Refuses (`permissionDecision: "deny"`) edits to files outside `.plumb/` while `.plumb/project.toml` is absent or invalid; edits under `.plumb/` remain allowed so the agent can create or fix the contract on the spot |
| `off` | Silent | Silent |

The hook stays silent outside a git repository, when `PLUMB_LANE` is set, when `.plumb/project.toml`
already defines all three deterministic sections, or when Python lacks `tomllib`.
