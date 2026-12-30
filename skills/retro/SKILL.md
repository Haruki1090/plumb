---
name: retro
description: The weekly look back over agent work in one repository (rework, cost, failures, and at most three changes). Use when asked for "the weekly retro", "look back at last week", "how did the agents do", "what did this week cost" or "what should we change in how we work". Not for one failure (plumb:failure-to-rule) or one pull request (plumb:pr-review).
---

# The weekly retro

Read the numbers for one repository and one period, and decide what to change next. The tools
gather; this skill reads and chooses. It changes nothing by itself: no code, no labels, no issues,
no pull requests.

The period is last Monday to Sunday in the contract's `ledger.timezone` unless the owner names one.
Write everything under `plumb-path run`, in `retro/<since>/`, never in the tracked tree; the one
exception is step 5, which keeps the week in the owner's private ledger store.

## 0. Check what is there, and say what is not

Run each, from inside the checkout, and keep its exit status:

```bash
plumb-project rework.required_authors   # who is in the rework cohort (0 and empty: no cohort)
plumb-config ledger.store               # empty: cost covers this machine only
gh api user --jq .login                 # GitHub REST reachable
```

- `plumb-project` exits 2 or 3: **stop**, report its stderr line. A broken contract is never read as
  "no policy".
- `gh api` fails: **stop**, report that GitHub is unreachable. Do not fill numbers from memory.
- No `required_authors`: continue without the rework rate and say so in the review.
- No `ledger.store`: continue; the review says cloud sessions are not covered.

## 1. Gather

```bash
OUT="$(plumb-path run --mkdir)/retro/$SINCE"; mkdir -p "$OUT"
plumb-ledger changes  --repo <owner/name> --since <SINCE minus 14 days> --until <today> --out "$OUT/changes.jsonl"
plumb-ledger rework   --changes "$OUT/changes.jsonl" --since "$SINCE" --until "$UNTIL" --json > "$OUT/rework.json"
plumb-ledger prs      --repo <owner/name> --since <SINCE minus 14 days> --out "$OUT/prs.json"
plumb-ledger report   --repo <owner/name> --since "$SINCE" --until "$UNTIL" --prs "$OUT/prs.json" --changes "$OUT/changes.jsonl" --rework "$OUT/rework.json" --json > "$OUT/cost.json"
plumb-ledger views    --repo <owner/name> --since "$SINCE" --until "$UNTIL" --prs "$OUT/prs.json" --changes "$OUT/changes.jsonl" --out "$OUT/views"
plumb-ledger failures --repo <owner/name> --since "$SINCE" --until "$UNTIL" --json > "$OUT/failures.json"
```

`views` writes the same period as tables (`README.md`, `tasks`, `days`, `models` and `agents` as
`.md` and `.csv`, `sessions.csv`): active time and cost per task, and what was not attributed. `--changes`
lets it move a request made on the base branch, or before the branch existed, to the one landed
pull request its cloud session produced; the README says how many it moved and how many it left.
Read the tables rather than reprinting them: the review cites a task by its pull request number.
`Entry fired` comes from `plumb-entry-audit --since "$SINCE" --until "$UNTIL"` on the owner's machine; in a
cloud session the transcripts are absent, so the row reads `not read: no local transcripts` under step 0's rule.

Changes run from 14 days before the period to today: the cohort is still only what landed in the
period (`rework` bounds it), but a fix that landed after the period and inside its look-ahead window
must be in the file, or its original is counted clean. The report is scoped to this repository with
`--repo`; requests of other repositories and those whose repository is unknown are counted beside
it, never added. If any
command fails, stop there and report the command and the first line of its stderr; never estimate
the missing number. Records and bodies stay in `$OUT`: the review carries numbers and pull request
numbers only.

Labelled failure records are not the whole picture. Mine the period's history for repeated failures
nobody labelled: reverts, review comments asking for the same kind of change, and comments in code
that explain a workaround. **Two occurrences of the same mechanism make a pattern; one is an
anecdote.** Apply **principle-explain-the-number** to the rework rate and the cost figures before
they drive a change.

## 2. Read last week's proposals

Open the previous week's note: `retro/<owner>/<name>/<previous ISO week>.md` in the store, this
repository's own path (step 5 writes it; fetch the store's default branch, `plumb-config
ledger.store`), else the previous `retro/<since>/review.md` under `plumb-path run`. Never read
another repository's note: one store can serve several. For each proposal record its state (adopted, declined, not started) and
whether its number moved. A proposal adopted four weeks ago whose number did not move is a finding
of this week. With neither, say there is no earlier week.

## 3. Choose at most three

Look for, in this order:

- **Rework.** The changes fixed within the look-ahead window, and the failure codes
  (`docs/failure-taxonomy.md`) that recur. Failures with no code or no layer are a finding too:
  classify them with `plumb:failure-to-rule`, not here.
- **Cost.** First the two figures in the views' README under "Where the cost was spent": the cost of
  the whole period per merged pull request, and the share spent on base branches. The merged count is
  the whole repository's; when others merge there too, divide the cost by the rework cohort
  (`rework.json`, `cohort`) and say which one the review uses. Compare weeks by
  these, not by the cost of a pull request's branch: that one falls when work moves to the base
  branch and nothing got cheaper. A base-branch share that grows is a coverage finding. Then the most expensive tasks, the frontier share, which roles and agent types spend most,
  and which token kind dominates (an hour-long cache write that dominates is fixed by splitting
  sessions, not by changing models).
- **Agents.** In `agents.md`, the subagent types whose model is the same as the main thread's for
  the period: an agent type runs on the main model when neither the call, its definition nor
  `CLAUDE_CODE_SUBAGENT_MODEL` decides its model, and the table cannot show which it is. Pick the types that cost most, and check whether they set a model. The fix is
  the owner's configuration (`docs/role-map.md`), so a proposal names it and the owner decides.
- **Time.** Active hours per task beside its cost (`tasks.md`): a task that cost little but took a
  long stretch of active time, or the reverse, and the spans that are far longer than the active
  time. Active time counts a stretch of requests with no gap over 30 minutes; it is effort, not the
  calendar.
- **Coverage.** Unknown attribution, unknown cost, ambiguous tasks and pending exports. A number you
  cannot attribute is not a number you can act on.

Each proposal names: what to change, the **layer** that owns it (`docs/failure-taxonomy.md`, "Layers"),
the number that will show whether it worked and when to look again (four weeks by default), and,
for a CI rule, that it reaches everyone and is the repository owners' call. Run the experiment with
`playbooks/hillclimb.md` or `playbooks/evaluating-an-agent.md` and log the decision with
`plumb-decision-log`; this skill does not grow its own experiments. Working a failure out in detail
is `plumb:failure-to-rule`.

Read the period's cause records (`plumb:root-fix`, step 5) where the repository keeps them: a cause that
returned after its guard landed, or a procedure misfit on two records, comes before a new proposal.

Prefer a proposal that moves a correction from a sentence to a check (an API change, a CI rule, a
hook or a script). When a sentence is the only option, say why.

Count `Corrections encoded` from the failure records closed in the period: the change that closed
each is a check when it adds or changes code, a test, a hook, a script, a lint or CI rule, and a sentence
when it changes only Markdown. A record with no linked closing change counts as unknown.

## 4. Write `review.md`

```markdown
# Retro <SINCE> – <UNTIL> (<repository>)

## Numbers
| | This week | Last week |
|---|---|---|
| Cost (list price applied to recorded tokens) | | |
| Active hours | | |
| Frontier share | | |
| Landed changes | | |
| Reworked within the window (cohort) | | |
| Cohort changes with a readable Fixes-PR line | | |
| Failures (agent-failure), by layer | | |
| Recurring review findings (same mechanism, 2 or more) | | |
| Corrections encoded: check / sentence | | |
| Entry fired (named and opened / named; no line; judge line / changed) | | |
| Unknown: attribution / cost / failure code | | |
| Coverage (pending exports, store) | | |

## Costliest tasks (top 5)
| Task | Cost | Main model | Note |

## Failures by code
| Code | Count | Records |

## Last week's proposals
| # | Proposal | State | Did the number move |

## Proposals (at most three)
| # | Change | Layer | Number to watch | When | State |
```

Report the same in short form. Say which machine the local records came from and whether the store
was read. Costs are list prices applied to recorded tokens: on a flat-rate plan they compare tasks
and models, they are not the bill.

## 5. Keep the week in the store

With `plumb-config ledger.store` set, the week is kept next to the records so the next retro can read
it. Clone the store's default branch (it holds only generated views and retro notes), copy the
views to `views/<owner>/<name>/<ISO week>/` and `review.md` to `retro/<owner>/<name>/<ISO week>.md`
(the repository in the path, so that two repositories sharing one store do not overwrite each
other), commit and push the default branch:

```bash
REPO=<owner/name>
WEEK=$(python3 -c 'import datetime, sys; print(datetime.date.fromisoformat(sys.argv[1]).strftime("%G-W%V"))' "$SINCE")
git clone --quiet --depth 1 "$(plumb-config ledger.store)" "$OUT/store"
BRANCH=$(git -C "$OUT/store" symbolic-ref --short HEAD)
case "$BRANCH" in plumb-ledger/*) echo "store default branch is a session branch: $BRANCH" >&2; exit 1 ;; esac
mkdir -p "$OUT/store/views/$REPO/$WEEK" "$OUT/store/retro/$REPO"
cp "$OUT"/views/* "$OUT/store/views/$REPO/$WEEK/" && cp "$OUT/review.md" "$OUT/store/retro/$REPO/$WEEK.md"
git -C "$OUT/store" add views retro
git -C "$OUT/store" commit --quiet -m "retro $REPO $WEEK" && git -C "$OUT/store" push --quiet origin HEAD
```

This is the one write outside `$OUT`, and it goes only to the owner's private store, never to a
product repository. If the store's default branch is a session branch (`plumb-ledger/<runtime>/<session>`, which
happens when an empty repository is first filled by an export), stop and say so: the next export of
that session replaces the branch and would drop the notes. Make a default branch outside
`plumb-ledger/` first. A period that is not one Monday-to-Sunday week goes to `<SINCE>..<UNTIL>` in
place of `<ISO week>`. If the push fails, say so and leave the files in `$OUT`. With no store set,
write nothing and print the same.

## How this skill is judged

By the share of its proposals that are adopted, and whether the adopted ones move their number
within four weeks. Two weeks in a row with nothing adopted means the proposals are wrongly sized or
aimed: change how they are chosen.
