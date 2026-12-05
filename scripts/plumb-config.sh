#!/usr/bin/env bash
# Resolve per-user configuration in one place. Per-repository configuration belongs to
# plumb-path.sh and is a separate thing. Mix them and "which target I prefer" scatters across
# every project.
#
#   plumb-config.sh <key> [default]
#
# It lives at ~/.claude/plumb/config (override with PLUMB_CONFIG). The format is plain key = value.
# A line whose first non-blank character is # is a comment. So is the rest of a line after
# whitespace followed by # (`role.judge = codex exec   # another family`). A value wrapped in
# matching double or single quotes loses the quotes and keeps everything inside them, # included.
#
#   role.judge   = <command>
#   role.bulk    = <command>
#   role.implementer = <command>   started in a pane through pane.driver (docs/role-map.md)
#   pane.driver  = <command>
#   stack.tool   = gh-stack
#   role.explorer.model     = <alias>   sonnet, opus, haiku or fable: the model the PreToolUse hook
#                                        (scripts/agent-route.py) gives an Explore call that names
#                                        none. A value that is not an alias is ignored. It lives
#                                        here so that no document has to carry a model name
#                                        (docs/role-map.md)
#   role.implementer.model  = <model>   the model name for the implementer's Task fallback (docs/role-map.md)
#   cost.session_budget_usd = <usd>     expected spend for one session; plumb-statusline-cost
#                                        colours the running cost at 50 / 80 / 100 % of it
#   cost.jpy_per_usd        = <rate>    adds a yen figure beside the dollar one
#   ledger.capture          = on        turn on the Stop hook that records each request's tokens
#                                        and attribution (off unless exactly `on`; docs/ledger.md)
#   ledger.store            = <git URL> the owner's private repository the records are exported
#                                        to, one ref per session; unset keeps them local
#   ledger.export           = on-stop   with capture on and a store set, push this session's new
#                                        records at the end of every turn, in the background
#                                        (for a cloud session, whose container can vanish without a
#                                        session-end event); `manual` (the default) pushes only when
#                                        `plumb-ledger export` is run
#   ledger.runtimes         = codex     the runtimes `plumb-ledger capture --sweep` (and the Stop hook,
#                                        after the Claude capture) reads, separated by commas or white
#                                        space; default `claude,codex,opencode` (claude is not swept)
#   worker.rules.types      = <types>   comma-separated subagent type names (for example `implementer`)
#                                        whose prompts the Agent hook gives the worker-rules line;
#                                        unset = off
#   pane.route.types        = <types>   comma-separated subagent type names whose Agent call the hook
#                                        refuses, so the work starts as a pane lane. Needs pane.driver,
#                                        role.implementer and pane.session.env; a `pane: skip: <reason>`
#                                        line in the prompt lets the call through (docs/role-map.md);
#                                        unset = off
#   pane.session.env        = <NAME>    the name of the environment variable the pane driver sets
#                                        inside a session it manages; the refusal applies only while
#                                        that variable is non-empty; unset = off
#   pane.launch             = <line>    how to start role.implementer as a lane through the driver;
#                                        the refusal prints it verbatim
#   pane.wait               = <line>    how to wait on lanes; the refusal prints it verbatim
#                                        With Rex as the driver, for example:
#                                          pane.driver      = rex
#                                          pane.session.env = REX_BLOCK
#                                          pane.launch      = rex run --focus=false --label lane-<item> -c <worktree> --json -- <implementer> "<brief>"
#                                          pane.wait        = plumb-pane wait <block id>
#   session.card            = off       print no session card at the start of a session
#                                        (scripts/session-card.py; on unless `off`;
#                                        PLUMB_SESSION_CARD=off in the environment does the same)
#
# **"Not configured" is not an error.** Unset still exits 0 and returns the default.
# Exit 1 here and every caller ends up writing || true, which hides the real failures.
#
# **An empty value (`key = ` with nothing on the right) means the same as unset.** No separate
# meaning is assigned to it. The role and pane keys mean "the main session stands in" when unset,
# the model key means "inherit", and the cost keys mean "do not show it", so an empty value has
# no need to carry "explicitly disabled".
set -uo pipefail

usage() { echo "usage: plumb-config <key> [default]   (reads \${PLUMB_CONFIG:-~/.claude/plumb/config})"; }
case "${1:-}" in -h|--help) usage; exit 0 ;; esac
key="${1:-}"
def="${2:-}"
[ -n "$key" ] || { usage >&2; exit 2; }

file="${PLUMB_CONFIG:-$HOME/.claude/plumb/config}"
val=""
if [ -f "$file" ]; then
  # Match the key as a literal, not as a regular expression. Assemble it into a sed pattern and a
  # key holding [ or * gets reinterpreted as a bracket expression and matches an unrelated line.
  val=$(awk -v k="$key" '
    { line = $0; sub(/\r$/, "", line); sub(/^[[:space:]]+/, "", line) }
    index(line, k) == 1 {
      rest = substr(line, length(k) + 1)
      sub(/^[[:space:]]*/, "", rest)
      if (substr(rest, 1, 1) == "=") {
        sub(/^=[[:space:]]*/, "", rest)
        q = substr(rest, 1, 1)
        e = 0
        if (q == "\"" || q == "\047") e = index(substr(rest, 2), q)
        if (e > 0) {
          rest = substr(rest, 2, e - 1)       # quoted: keep the inside verbatim
        } else {
          # Find where the value ends in one pass, then cut once: before the first # that starts it
          # or follows white space, and before any trailing white space. A regular expression
          # searching the rest for that is retried from every position: quadratic on a long run.
          n = split(rest, chr, "")            # bytes; characters in an awk that reads UTF-8 whole
          nbsp = "\302\240"                   # U+00A0
          last = 0                            # the last element the value keeps
          gap = 1                             # a # here starts a comment
          for (i = 1; i <= n; i++) {
            c = chr[i]
            if (length(nbsp) == 1) blank = (c ~ /[[:space:]]/)
            # Split into bytes: the system awk on macOS stops with an error when it matches one
            # byte of a longer character, so no byte is matched against a regular expression.
            # U+00A0 is the one space beyond ASCII, where the locale counts it.
            else if (c == "\302" && chr[i + 1] == "\240" && nbsp ~ /^[[:space:]]$/) { blank = 1; i++ }
            else blank = index(" \t\r\n\013\014", c)
            if (blank) { gap = 1; continue }
            if (c == "#" && gap) break
            last = i
            gap = 0
          }
          rest = substr(rest, 1, last)
        }
        print rest
        exit
      }
    }' "$file")
fi

printf '%s\n' "${val:-$def}"
