# A session card: plumb in context without being asked

Decision: the owner asked on 2026-11-28 for plumb to route models and hold its rules "without my
having to think about it", the way pstack does. The shape below follows from that request; the
owner's merge into `main` is still the gate.

## The problem, measured

From the owner's transcripts, November 2026 (273 main sessions with at least one owner turn;
counted by a one-off script over the owner's local transcripts, which stays out of the repository;
the pull request that lands this spec states the method):

| Fact | Count |
|---|---|
| Sessions where any plumb skill or playbook was opened | 62 |
| ... of those, sessions where the owner never wrote "plumb" | **0** |
| Sessions where the router (`plumb:plumb`) was opened | 12 |
| `Agent` calls to `general-purpose` with no `model` (run on the main session's model) | 38 of 362 |

plumb's content is not what is missing: `docs/scope.md` records that the principles, playbooks,
worker rules and role keys are ported. What is missing is the path by which they reach the
model. The owner fills that gap by hand: by typing "plumb", and by restating the role split in
the personal `CLAUDE.md`.

## Where each harness puts its rules

| When it enters context | pstack | plumb before this change |
|---|---|---|
| Every session, no action | `rules/pstack-models.md`: one resolved model line per role | nothing |
| One entry the owner types | `/poteto-mode`: situation -> action triggers, principle index, playbook list | the router, opened only when the model chooses to; its description says "when asked to use plumb" |
| Each delegation | `worker.md` first line in every kickoff; `poteto-agent` pins its model and rereads the router | `docs/worker-rules.md` line added by a hook when `worker.rules.types` lists the type; the model must look up `plumb-config` for every route |
| On demand | principle skills, playbooks | principles, playbooks |

pstack's one-entry design is not copied: the owner decided on 2026-11-24 that plumb skills stay
model-invoked, and plumb's corpus names no model (rules 1, 10, 12). The row plumb lacks is the
first one, and it can be built from what plumb already owns.

## End state

- A plugin `SessionStart` hook (matcher `startup|resume|clear|compact`) prints a card as
  `additionalContext`. The card is generated each time from `~/.claude/plumb/config` and the
  plugin's own paths, so it cannot drift from either.
- The card holds only what makes the right move cheaper than the wrong one:
  1. a line that tells a delegate (a session a brief started) to skip it;
  2. the entry rule: non-trivial work opens the router at its absolute path and puts the chosen
     playbook's steps in the todo list or the reply;
  3. the direct routes for the jobs the router already names (PR, review, verify, queue, bug,
     prose for a person);
  4. each role resolved to where it runs, with the exact `Agent` fields where the route is a
     subagent, and "main session stands in" for an unset role;
  5. the worker-rules first line, built by the same code as the hook's marker, so a prompt the
     model writes is one the hook leaves alone;
  6. the judge line and the evidence rule.
- `session.card = off` in the config, or `PLUMB_SESSION_CARD=off` in the environment, prints
  nothing. Any error prints nothing and exits 0.
- `plumb-prompt-weight` counts the card's bytes instead of "output size unknown".
- `scripts/check-harness.sh` caps the card generated from a fixture config.

## Acceptance

1. `bash scripts/selftest.sh` exits 0, with tests for: the card on an empty config, on a full
   config, with each off switch, the marker line equal to `agent-route.py`'s, and a broken config
   path still exiting 0.
2. `bash scripts/check-harness.sh` adds no `NG` line that `main` at `0ee75c8` does not have.
3. A headless A/B over real first messages from the owner that do not say "plumb": with the card,
   the session opens a plumb entry (router, playbook or plumb skill) where the first message calls
   for one, and any `Agent` call carries `model` and, for a listed type, the worker-rules line in
   the input the model wrote. Without the card it does not. If the two arms do not differ, the
   card does not ship.
4. `docs/enforcement.tsv` has a row for the card, and `docs/scope.md` records the
   `rules/pstack-models.md` row as taken.

## Rejected

- **Widening the router's description.** The description budget has 25 bytes left (rule 16),
  and a description fires a skill; it does not carry resolved routes.
- **Writing `~/.claude/rules/plumb.md` from `plumb:configure`.** It is a second copy of the config
  that goes stale when the config changes; the hook reads the config every session.
- **A hook that sets `model` on every `Agent` call.** A hook that rewrites an `Agent` input loses
  the auto-mode verdict and the call is refused once (measured 2026-11-26). The card makes the
  model write the fields itself; the existing hooks stay as the backstop.
- **Off by default.** `worker.rules.types` is off by default because it rewrites prompts; the card
  rewrites nothing, and an install that does not want it sets one key.
