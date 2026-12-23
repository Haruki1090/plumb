#!/usr/bin/env bash
# Pin down how plumb's scripts behave. check-harness looks at whether the documents agree;
# this looks at what the scripts return. doctor calls it from the "inside".
set -uo pipefail
case "${1:-}" in
  -h|--help)
    printf 'usage: plumb-selftest [plugin-root]\n\nRuns the script-behaviour checks in a temporary sandbox; exit 1 on any NG.\n'
    exit 0 ;;
esac
root="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
fail=0
# The calling session may have CLAUDE_CONFIG_DIR pointing at the owner's real Claude Code directory. Every
# case below that builds a fake HOME means to test that fake HOME, so start from an unset variable; the
# cases that test CLAUDE_CONFIG_DIR set it themselves, per command.
unset CLAUDE_CONFIG_DIR
ok()  { printf '  %-4s %s\n' "ok" "$1"; }
ng()  { printf '  %-4s %s\n' "NG" "$1"; fail=1; }
eq()  { [ "$2" = "$3" ] && ok "$1" || ng "$1 (expected [$3] / measured [$2])"; }
# suite <ok text> <ng text> <command...>: runs one suite with its stdout kept. On failure, shows the suite's own
# NG lines (its last 15 lines when it has none), at most 20, prefixed "       | " so no tool counts them as selftest's NG lines.
suite() {
  local okt=$1 ngt=$2 out n
  shift 2
  out=$(mktemp "$sandbox_root/suite.XXXXXX")
  if "$@" >"$out"; then
    ok "$okt"
  else
    ng "$ngt"
    n=$(grep -c '^ *NG ' "$out")
    if [ "${n:-0}" -gt 0 ]; then
      grep '^ *NG ' "$out" | sed -n '1,20s/^/       | /p'
    else
      tail -n 15 "$out" | sed 's/^/       | /'
    fi
  fi
  rm -f "$out"
}

echo "plumb selftest: $root"

cfg=$(mktemp)
sandbox_root=$(mktemp -d)
trap 'rm -f "$cfg"; rm -rf "$sandbox_root"' EXIT
# Run from the sandbox, outside any git repository. doctor and the other scripts read the contract
# (.plumb/project.toml) of the repository they are called from, and the cases below narrow PATH on
# purpose: a contract whose verify.up/down names `node` then fails with "node does not resolve".
# A case that needs a repository or another directory makes one and does a cd of its own.
root=$(cd "$root" && pwd)
cd "$sandbox_root"
printf 'role.judge = codex\nrole.bulk   =  cursor-agent  \nrole.explorer.model = tier-x\nrole.implementer = worker-cli --tier y\nrole.implementer.model = tier-y\n' > "$cfg"
eq "plumb-config resolves role.explorer.model" "$(PLUMB_CONFIG=$cfg "$root/bin/plumb-config" role.explorer.model)" "tier-x"
eq "plumb-config resolves role.implementer" "$(PLUMB_CONFIG=$cfg "$root/bin/plumb-config" role.implementer)" "worker-cli --tier y"
eq "plumb-config keeps role.implementer and role.implementer.model apart" "$(PLUMB_CONFIG=$cfg "$root/bin/plumb-config" role.implementer.model)" "tier-y"
eq "plumb-config leaves cost.session_budget_usd empty when unset" "$(PLUMB_CONFIG=$cfg "$root/bin/plumb-config" cost.session_budget_usd)" ""

# Session-audit checks use synthetic transcripts and never read private session content.
if command -v python3 >/dev/null 2>&1; then
  percentile_check=$(python3 -B -c 'import runpy, sys
p = runpy.run_path(sys.argv[1])["percentile"]
assert p(range(1, 11), .9) == 9
assert p(range(1, 21), .9) == 18
assert p(range(1, 11), .5) == 5
assert p([7], .9) == 7 and p([], .9) is None
print("ok")' "$root/scripts/session-audit.py" 2>/dev/null)
  eq "session-audit uses nearest-rank percentiles at exact boundaries" "$percentile_check" "ok"
  unsupported_dir="$sandbox_root/unsupported-session"
  mkdir -p "$unsupported_dir"
  printf '%s\n' '{"type":"response_item","payload":{"type":"message","role":"assistant"}}' \
    > "$unsupported_dir/session.jsonl"
  "$root/bin/plumb-session-audit" --transcripts "$unsupported_dir" --all --json >/dev/null 2>&1
  eq "session-audit refuses zero recognized usage instead of reporting free work" "$?" "2"
  printf '%s\n' '{"type":"assistant","message":{"usage":{}}}' > "$unsupported_dir/session.jsonl"
  "$root/bin/plumb-session-audit" --transcripts "$unsupported_dir" --all --json >/dev/null 2>&1
  eq "session-audit refuses an empty usage object" "$?" "2"
  printf '%s\n' '{"type":"assistant","message":{"usage":{"input_tokens":10,"output_tokens":2}}}' \
    > "$unsupported_dir/session.jsonl"
  partial_totals=$("$root/bin/plumb-session-audit" --transcripts "$unsupported_dir" --all --json \
    | python3 -c 'import json, sys
t = json.load(sys.stdin)["token_totals"]
print("ok" if t == {"input":10,"output":2,"cache_read":None,"cache_creation":None} else "wrong")')
  eq "session-audit preserves missing cost fields as unavailable" "$partial_totals" "ok"
  printf '%s\n' \
    '{"type":"assistant","message":{"usage":{"input_tokens":10,"cache_read_input_tokens":0,"cache_creation_input_tokens":0,"output_tokens":7,"output_tokens_details":{"thinking_tokens":2},"cache_creation":{"ephemeral_1h_input_tokens":5,"ephemeral_5m_input_tokens":0}}}}' \
    '{"type":"assistant","message":{"usage":{"input_tokens":10}}}' > "$unsupported_dir/session.jsonl"
  partial_display=$("$root/bin/plumb-session-audit" --transcripts "$unsupported_dir" --all --json \
    | python3 -c 'import json, sys
r = json.load(sys.stdin)
assert all(v is None for v in r["output_tokens"].values())
assert all(v is None for v in r["cache_creation"].values())
print("ok")' 2>/dev/null)
  eq "session-audit display metrics do not present partial sums as totals" "$partial_display" "ok"
  audit_dir="$sandbox_root/session-audit"
  mkdir -p "$audit_dir/clean-session/subagents"
  large_tool_result=$(printf '%*s' 110 '')
  unicode_tool_result=$(printf '\343\201\202%.0s' {1..30})
  printf '%s\n' \
    '{"type":"user","message":{"content":"first human prompt"}}' \
    '{"type":"assistant","requestId":"shared-request","timestamp":"2026-09-02T00:00:00Z","sessionId":"clean-session","isSidechain":false,"message":{"id":"message-split","model":"unsafe/model name","usage":{"input_tokens":50,"cache_creation_input_tokens":0,"cache_read_input_tokens":11,"output_tokens":10,"output_tokens_details":{"thinking_tokens":2},"cache_creation":{"ephemeral_1h_input_tokens":0,"ephemeral_5m_input_tokens":0}}}}' \
    '{"type":"assistant","requestId":"shared-request","timestamp":"2026-09-02T00:00:00Z","sessionId":"clean-session","isSidechain":false,"message":{"id":"message-split","model":"unsafe/model name","usage":{"input_tokens":50,"cache_creation_input_tokens":0,"cache_read_input_tokens":11,"output_tokens":10,"output_tokens_details":{"thinking_tokens":2},"cache_creation":{"ephemeral_1h_input_tokens":0,"ephemeral_5m_input_tokens":0}}}}' \
    '{"type":"assistant","requestId":"shared-request","timestamp":"2026-09-02T00:00:00Z","sessionId":"clean-session","isSidechain":false,"message":{"id":"message-split","model":"unsafe/model name","usage":{"input_tokens":50,"cache_creation_input_tokens":0,"cache_read_input_tokens":11,"output_tokens":10,"output_tokens_details":{"thinking_tokens":2},"cache_creation":{"ephemeral_1h_input_tokens":0,"ephemeral_5m_input_tokens":0}}}}' \
    '{"type":"assistant","timestamp":"2026-09-02T00:01:00Z","sessionId":"clean-session","isSidechain":false,"message":{"id":"message-fallback","model":"alpha","usage":{"input_tokens":40,"cache_creation_input_tokens":0,"cache_read_input_tokens":0,"output_tokens":7,"output_tokens_details":{"thinking_tokens":1},"cache_creation":{"ephemeral_1h_input_tokens":0,"ephemeral_5m_input_tokens":0}}}}' \
    '{"type":"assistant","timestamp":"2026-09-02T00:01:00Z","sessionId":"clean-session","isSidechain":false,"message":{"id":"message-fallback","model":"alpha","usage":{"input_tokens":40,"cache_creation_input_tokens":0,"cache_read_input_tokens":0,"output_tokens":7,"output_tokens_details":{"thinking_tokens":1},"cache_creation":{"ephemeral_1h_input_tokens":0,"ephemeral_5m_input_tokens":0}}}}' \
    '{"type":"assistant","timestamp":"2026-09-02T00:02:00Z","sessionId":"clean-session","isSidechain":false,"message":{"model":"alpha","usage":{"input_tokens":30,"cache_creation_input_tokens":0,"cache_read_input_tokens":0,"output_tokens":3,"output_tokens_details":{"thinking_tokens":1},"cache_creation":{"ephemeral_1h_input_tokens":0,"ephemeral_5m_input_tokens":0}}}}' \
    '{"type":"assistant","timestamp":"2026-09-02T00:03:00Z","sessionId":"clean-session","isSidechain":false,"message":{"model":"alpha","usage":{"input_tokens":20,"cache_creation_input_tokens":0,"cache_read_input_tokens":0,"output_tokens":4,"output_tokens_details":{"thinking_tokens":1},"cache_creation":{"ephemeral_1h_input_tokens":0,"ephemeral_5m_input_tokens":0}}}}' \
    '{"type":"assistant","requestId":"synthetic-request","timestamp":"2026-09-02T00:04:00Z","sessionId":"clean-session","isSidechain":false,"message":{"id":"synthetic-message","model":"<synthetic>","usage":{"input_tokens":999,"cache_creation_input_tokens":0,"cache_read_input_tokens":0,"output_tokens":99,"output_tokens_details":{"thinking_tokens":99},"cache_creation":{"ephemeral_1h_input_tokens":0,"ephemeral_5m_input_tokens":0}}}}' \
    '{"type":"assistant","requestId":"synthetic-request","timestamp":"2026-09-02T00:04:00Z","sessionId":"clean-session","isSidechain":false,"message":{"id":"synthetic-message","model":"<synthetic>","usage":{"input_tokens":999,"cache_creation_input_tokens":0,"cache_read_input_tokens":0,"output_tokens":99,"output_tokens_details":{"thinking_tokens":99},"cache_creation":{"ephemeral_1h_input_tokens":0,"ephemeral_5m_input_tokens":0}}}}' \
    '{"type":"assistant","requestId":"synthetic-request","timestamp":"2026-09-02T00:04:00Z","sessionId":"clean-session","isSidechain":false,"message":{"id":"synthetic-message","model":"<synthetic>","usage":{"input_tokens":999,"cache_creation_input_tokens":0,"cache_read_input_tokens":0,"output_tokens":99,"output_tokens_details":{"thinking_tokens":99},"cache_creation":{"ephemeral_1h_input_tokens":0,"ephemeral_5m_input_tokens":0}}}}' \
    '{"type":"assistant","requestId":"direct-sidechain","timestamp":"2026-09-02T02:30:00Z","sessionId":"clean-session","isSidechain":true,"message":{"id":"direct-sidechain-message","model":"beta","usage":{"input_tokens":20000,"cache_creation_input_tokens":21001,"cache_read_input_tokens":0,"output_tokens":5,"output_tokens_details":{"thinking_tokens":1},"cache_creation":{"ephemeral_1h_input_tokens":21001,"ephemeral_5m_input_tokens":0}}}}' \
    > "$audit_dir/clean-session.jsonl"
  printf '%s\n' \
    '{"type":"assistant","timestamp":"2026-09-02T00:30:00Z","sessionId":"clean-session","isSidechain":true,"message":{"id":"sidechain-message","model":"beta","usage":{"input_tokens":10000,"cache_creation_input_tokens":0,"cache_read_input_tokens":0,"output_tokens":5,"output_tokens_details":{"thinking_tokens":1},"cache_creation":{"ephemeral_1h_input_tokens":0,"ephemeral_5m_input_tokens":0}}}}' \
    > "$audit_dir/clean-session/subagents/agent-fixture.jsonl"
  printf '%s\n' \
    '{"type":"user","message":{"content":[{"type":"text","text":"second human prompt"}]}}' \
    "{\"type\":\"user\",\"message\":{\"content\":[{\"type\":\"tool_result\",\"content\":\"$large_tool_result\"}]}}" \
    "{\"type\":\"user\",\"message\":{\"content\":[{\"type\":\"tool_result\",\"content\":\"$unicode_tool_result\"}]}}" \
    '{"type":"user","message":{"content":[{"type":"text","text":"not a human turn"},{"type":"tool_result","content":"small"}]}}' \
    'not json' \
    '{"type":"assistant","requestId":"shared-request","timestamp":"2026-09-02T00:00:00Z","sessionId":"flagged-session","isSidechain":false,"message":{"id":"flagged-first","model":"alpha","usage":{"input_tokens":50,"cache_creation_input_tokens":0,"cache_read_input_tokens":0,"output_tokens":10,"output_tokens_details":{"thinking_tokens":2},"cache_creation":{"ephemeral_1h_input_tokens":0,"ephemeral_5m_input_tokens":0}}}}' \
    '{"type":"assistant","requestId":"flagged-second","timestamp":"2026-09-02T01:01:01Z","sessionId":"flagged-session","isSidechain":false,"message":{"id":"flagged-second-message","model":"alpha","usage":{"input_tokens":50,"cache_creation_input_tokens":21001,"cache_read_input_tokens":0,"output_tokens":10,"output_tokens_details":{"thinking_tokens":2},"cache_creation":{"ephemeral_1h_input_tokens":21001,"ephemeral_5m_input_tokens":0}}}}' \
    > "$audit_dir/flagged-session.jsonl"

  audit_out=$("$root/bin/plumb-session-audit" --transcripts "$audit_dir" --all \
    --ctx-threshold 100 --tool-threshold 100 --first-threshold 60)
  audit_json=$("$root/bin/plumb-session-audit" --transcripts "$audit_dir" --all \
    --ctx-threshold 100 --tool-threshold 100 --first-threshold 60 --json)
  audit_text_file="$sandbox_root/audit.txt"
  audit_json_file="$sandbox_root/audit.json"
  printf '%s\n' "$audit_out" > "$audit_text_file"
  printf '%s\n' "$audit_json" > "$audit_json_file"

  printf '%s\n' "$audit_out" | grep -q \
    'sessions=2  records=14  requests=8  synthetic=3  turns=2  skipped_lines=1' \
    && ok "session-audit distinguishes sessions, records, requests, synthetic records, and turns" \
    || ng "session-audit summary counts are wrong: [$audit_out]"

  dedup_check=$(python3 -c 'import json, sys
r = json.load(open(sys.argv[1], encoding="utf-8"))
sessions = {s["session_id"]: s for s in r["sessions"]}
ok = (r["request_count"] == 8 and r["output_tokens"]["total"] == 54
      and r["token_totals"] == {"input": 30240, "cache_read": 11,
                                 "cache_creation": 42002, "output": 54}
      and sessions["clean-session"]["record_count"] == 12
      and sessions["clean-session"]["request_count"] == 6
      and sessions["clean-session"]["synthetic_count"] == 3
      and sessions["clean-session"]["token_totals"]
          == {"input": 30140, "cache_read": 11, "cache_creation": 21001, "output": 34}
      and sessions["flagged-session"]["token_totals"]
          == {"input": 100, "cache_read": 0, "cache_creation": 21001, "output": 20})
print("ok" if ok else "wrong")' "$audit_json_file")
  eq "session-audit deduplicates usage and preserves both fallback levels" "$dedup_check" "ok"

  flag_check=$(python3 -c 'import json, sys
r = json.load(open(sys.argv[1], encoding="utf-8"))
sessions = {s["session_id"]: s for s in r["sessions"]}
counts = {name: next(iter(value.values())) for name, value in r["flags"].items()}
ok = (counts == {"CTX-P90-OVER": 1, "TOOL-RESULT-OVER": 1, "IDLE-REBUILD": 1, "FIRST-REQUEST-OVER": 1}
      and r["tool_results"] == {"over_percent": 33.3, "over_threshold": 1, "total": 3}
      and r["idle"] == {"cache_rebuilt_after": 1, "gaps": 1}
      and sessions["clean-session"]["context_p90"] == 41001
      and sessions["clean-session"]["main_context_p90"] == 61
      and sessions["clean-session"]["flags"] == ["FIRST-REQUEST-OVER"]
      and sessions["flagged-session"]["first_context"] == 50)
print("ok" if ok else "wrong")' "$audit_json_file")
  eq "session-audit isolates main-chain flags, flags the first request, and measures tool results as UTF-8 bytes" "$flag_check" "ok"

  if printf '%s\n' "$audit_out" | grep -q 'unsafe?model?name: 1' \
      && ! printf '%s\n' "$audit_out" | grep -q 'unsafe/model name' \
      && python3 -c 'import json, sys; r=json.load(open(sys.argv[1])); raise SystemExit(0 if r["models"]["main"].get("unsafe/model name") == 1 else 1)' "$audit_json_file"; then
    ok "session-audit sanitizes text model labels and preserves raw JSON labels"
  else
    ng "session-audit model sanitization or raw JSON label is wrong: [$audit_out]"
  fi

  "$root/bin/plumb-session-audit" --transcripts "$audit_dir" --all --ctx-threshold 100 \
    --tool-threshold 100 --strict >/dev/null 2>&1
  eq "session-audit strict mode fires" "$?" "1"

  json_check=$(python3 -c 'import json, re, sys
text = open(sys.argv[1], encoding="utf-8").read()
report = json.load(open(sys.argv[2], encoding="utf-8"))
def row(pattern):
    match = re.search(pattern, text, re.MULTILINE)
    if not match:
        raise SystemExit("missing text row: " + pattern)
    return tuple(float(value.replace(",", "")) for value in match.groups())
same = (
    row(r"sessions=([\d,]+)  records=([\d,]+)  requests=([\d,]+)  synthetic=([\d,]+)  turns=([\d,]+)  skipped_lines=([\d,]+)")
        == tuple(report[key] for key in ("session_count", "record_count", "request_count", "synthetic_count", "turn_count", "skipped_lines"))
    and row(r"work ratios\s+turns/session ([\d.]+)\s+requests/turn ([\d.]+)\s+requests/session ([\d.]+)")
        == tuple(report[key] for key in ("turns_per_session", "requests_per_turn", "requests_per_session"))
    and row(r"context/request\s+p50 ([\d,]+)\s+p90 ([\d,]+)\s+max ([\d,]+)")
        == tuple(report["context_per_request"][key] for key in ("p50", "p90", "max"))
    and row(r"context/request \(main\) p50 ([\d,]+)\s+p90 ([\d,]+)\s+max ([\d,]+)")
        == tuple(report["context_per_request_main"][key] for key in ("p50", "p90", "max"))
    and row(r"first request\s+p50 ([\d,]+)\s+max ([\d,]+)")
        == tuple(report["first_request"][key] for key in ("p50", "max"))
    and row(r"tool results\s+([\d,]+)\s+over \S+ ([\d,]+) \(([\d.]+)%\)")
        == (report["tool_results"]["total"], report["tool_results"]["over_threshold"], report["tool_results"]["over_percent"])
    and row(r"idle >\S+\s+([\d,]+)\s+cache rebuilt after ([\d,]+)")
        == (report["idle"]["gaps"], report["idle"]["cache_rebuilt_after"])
    and row(r"output tokens\s+([\d,]+)\s+thinking ([\d.]+)%")
        == (report["output_tokens"]["total"], round(report["output_tokens"]["thinking_percent"]))
)
print("same" if same else "different")' "$audit_text_file" "$audit_json_file")
  eq "session-audit JSON carries the text report numbers" "$json_check" "same"

  "$root/bin/plumb-session-audit" --project "$audit_dir" --all >/dev/null 2>&1
  implicit_code=$?
  eq "session-audit does not infer transcripts from a working directory" "$implicit_code" "2"

  format_dir="$sandbox_root/format-change"; mkdir -p "$format_dir"
  printf '%s\n' \
    '{"type":"assistant","requestId":"unknown-format","message":{"id":"unknown-message","usage_v2":{"input_tokens":1}}}' \
    > "$format_dir/unknown.jsonl"
  format_out=$("$root/bin/plumb-session-audit" --transcripts "$format_dir" --all 2>&1)
  format_code=$?
  if [ "$format_code" = 2 ] && printf '%s\n' "$format_out" | grep -q \
      'saw 1 assistant records and understood 0 - the transcript format may have changed'; then
    ok "session-audit fails closed when the transcript format changes"
  else
    ng "session-audit did not fail closed on an unknown format: code=$format_code output=[$format_out]"
  fi
else
  for audit_assertion in 1 2 3 4 5 6 7 8 9 10 11 12 13; do
    printf '  %-4s %s\n' "--" "python3 not on PATH, session-audit assertions skipped"
  done
fi

# bench-extract: pairing and diff parsing stay below the gh boundary, so these fixtures never
# touch the network. A separate fake-gh run proves that reviewed human work wins over a retry.
extract_fixture="$sandbox_root/extract-prs.json"
printf '%s\n' '[
  {"number":21,"title":"feature","body":"","mergedAt":"2026-01-01T00:00:00Z"},
  {"number":22,"title":"feature","body":"","mergedAt":"2026-01-02T00:00:00Z"},
  {"number":30,"title":"Fix: both regressions","body":"Repairs #21 and #22 (not issue #5).","mergedAt":"2026-01-03T00:00:00Z"}
]' > "$extract_fixture"
extract_unit=$(python3 -c 'import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("bench_extract", sys.argv[1])
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
with open(sys.argv[2], encoding="utf-8") as source: prs = json.load(source)
pairs = module.find_pairs(prs, 20)
fix = """diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n@@ -8 +10,2 @@\n-old\n+new\n+line\ndiff --git a/docs.md b/docs.md\n--- a/docs.md\n+++ b/docs.md\n@@ -1 +1 @@\n-old\n+new\n"""
buggy = """diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n@@ -1 +1 @@\n-old\n+new\ndiff --git a/other.py b/other.py\n--- a/other.py\n+++ b/other.py\n@@ -1 +1 @@\n-old\n+new\n"""
hunks = module.filter_fix_hunks(fix, buggy, 30)
insertion = module.parse_diff_hunks("""diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n@@ -20,0 +22,2 @@\n+one\n+two\n""")["app.py"][0]
print("{}|{}|{}|{}|{}|{}|{}|{}|{}".format(
    len(pairs), len(hunks), hunks[0]["file"], *hunks[0]["lines"], *hunks[0]["fix_lines"],
    *insertion["lines"]))' \
  "$root/scripts/bench-extract.py" "$extract_fixture")
eq "bench-extract uses old-side truth coordinates, including pure insertions" "$extract_unit" "2|1|app.py|8|8|10|11|20|20"

extract_keep="$sandbox_root/extract-keep"; mkdir -p "$extract_keep/00021-00030"
printf '%s\n' '[{"file":"kept.py","lines":[7,8],"fix_lines":[9,10],"source":"fix#30","reviewed":false,"note":"human draft"}]' \
  > "$extract_keep/00021-00030/truth.json"
printf '%s\n' '{"repo":"example/repo","number":21,"sha":"fix-base","buggy_sha":"head","base_sha":"base","title":"feature","fixed_by":30,"grade":null}' \
  > "$extract_keep/00021-00030/pr.json"
keep_before=$(cksum "$extract_keep/00021-00030/truth.json")
fake_bin="$sandbox_root/bench-bin"; mkdir -p "$fake_bin"
fake_list="$sandbox_root/fake-list.json"
printf '%s\n' '[
  {"number":21,"title":"feature","body":"","baseRefOid":"base","headRefOid":"head","mergedAt":"2026-01-01T00:00:00Z"},
  {"number":30,"title":"fix regression","body":"Fixes #21","baseRefOid":"base2","headRefOid":"head2","mergedAt":"2026-01-02T00:00:00Z"}
]' > "$fake_list"
fake_diff="$sandbox_root/fake.diff"
printf '%s\n' \
  'diff --git a/kept.py b/kept.py' \
  '--- a/kept.py' \
  '+++ b/kept.py' \
  '@@ -7,2 +9,2 @@' \
  '-old' \
  '+new' > "$fake_diff"
printf '%s\n' '#!/bin/sh' \
  'if [ "$1 $2" = "pr list" ]; then /bin/cat "$BENCH_FAKE_LIST"; exit 0; fi' \
  'if [ "$1" = "api" ]; then printf "%s\n" "fix-merge-base"; exit 0; fi' \
  'if [ "$1 $2" = "pr diff" ]; then /bin/cat "$BENCH_FAKE_DIFF"; exit 0; fi' \
  'echo "unexpected gh call: $*" >&2; exit 19' > "$fake_bin/gh"
chmod +x "$fake_bin/gh"
keep_out=$(BENCH_FAKE_LIST="$fake_list" BENCH_FAKE_DIFF="$fake_diff" PATH="$fake_bin:$PATH" \
  "$root/bin/plumb-bench-extract" --repo example/repo --out "$extract_keep")
keep_after=$(cksum "$extract_keep/00021-00030/truth.json")
printf '%s\n' "$keep_out" | grep -q 'kept 00021-00030 (existing truth)' \
  && printf '%s\n' "$keep_out" | grep -q 'wrote 0 item(s), kept 1' \
  && [ "$keep_before" = "$keep_after" ] \
  && ok "bench-extract keeps an existing unreviewed truth at its stable pair id" \
  || ng "bench-extract rewrote an existing draft or used a positional id: [$keep_out]"

refresh_out=$(BENCH_FAKE_LIST="$fake_list" BENCH_FAKE_DIFF="$fake_diff" PATH="$fake_bin:$PATH" \
  "$root/bin/plumb-bench-extract" --repo example/repo --out "$extract_keep" --refresh 00021-00030)
refresh_check=$(python3 -c 'import json, sys
pr=json.load(open(sys.argv[1], encoding="utf-8")); truth=json.load(open(sys.argv[2], encoding="utf-8"))
ok=(pr["sha"] == "fix-merge-base" and pr["buggy_sha"] == "head"
    and truth[0]["lines"] == [7, 8] and truth[0]["fix_lines"] == [9, 10]
    and truth[0]["note"] == "" and truth[0]["reviewed"] is False)
print("ok" if ok else "wrong")' \
  "$extract_keep/00021-00030/pr.json" "$extract_keep/00021-00030/truth.json")
eq "bench-extract refreshes one unreviewed item in the fix-base coordinate system" "$refresh_check" "ok"

printf '%s\n' '[{"file":"kept.py","lines":[7,8],"fix_lines":[9,10],"source":"fix#30","reviewed":true,"note":"human work"}]' \
  > "$extract_keep/00021-00030/truth.json"
reviewed_before=$(cksum "$extract_keep/00021-00030/truth.json")
reviewed_out=$(BENCH_FAKE_LIST="$fake_list" BENCH_FAKE_DIFF="$fake_diff" PATH="$fake_bin:$PATH" \
  "$root/bin/plumb-bench-extract" --repo example/repo --out "$extract_keep" --refresh 00021-00030 2>&1)
reviewed_code=$?
reviewed_after=$(cksum "$extract_keep/00021-00030/truth.json")
if [ "$reviewed_code" = 2 ] && [ "$reviewed_before" = "$reviewed_after" ] \
    && printf '%s\n' "$reviewed_out" | grep -q 'refusing --refresh.*reviewed truth'; then
  ok "bench-extract refuses to refresh reviewed truth"
else
  ng "bench-extract refreshed reviewed truth or returned the wrong error: code=$reviewed_code output=[$reviewed_out]"
fi

# bench-score: one reviewed item has one hit, one missed truth entry, one BLOCK false positive,
# and one NOTE false positive. A second item is deliberately unpruned and must stay out of every
# denominator. Keeping both locations in the same file separates hunk from file granularity.
score_corpus="$sandbox_root/score-corpus"; score_run="$sandbox_root/score-run"
score_item="00021-00030"; unpruned_item="00022-00031"
mkdir -p "$score_corpus/$score_item" "$score_corpus/$unpruned_item" "$score_run/$score_item"
printf '%s\n' '{"repo":"example/repo","number":21,"sha":"head","base_sha":"base","title":"feature","fixed_by":30,"grade":"easy"}' \
  > "$score_corpus/$score_item/pr.json"
printf '%s\n' '[
  {"file":"app.py","lines":[10,12],"source":"fix#30","reviewed":true,"note":"first"},
  {"file":"app.py","lines":[100,102],"source":"fix#30","reviewed":true,"note":"second"}
]' > "$score_corpus/$score_item/truth.json"
printf '%s\n' '{"repo":"example/repo","number":22,"sha":"head2","base_sha":"base","title":"feature 2","fixed_by":31,"grade":null}' \
  > "$score_corpus/$unpruned_item/pr.json"
printf '%s\n' '[{"file":"later.py","lines":[1,1],"source":"fix#31","reviewed":false,"note":""}]' \
  > "$score_corpus/$unpruned_item/truth.json"
printf '%s\n' \
  '## Review result' \
  '### Blockers (BLOCK)' \
  '| # | Confidence | Where | How it breaks |' \
  '|---|---|---|---|' \
  '| 1 | CONFIRMED | `app.py:11` | hit |' \
  '| 2 | PLAUSIBLE | `app.py:90` | hunk false positive |' \
  '### Fix before merge (FIX)' \
  '| # | Confidence | Where | How it breaks |' \
  '|---|---|---|---|' \
  '### Recorded only (NOTE)' \
  '- `note.py:5` is a note false positive' \
  > "$score_run/$score_item/verdict.md"
printf '%s\n' '{"token_usage":{"input":100,"cache_read":20,"cache_creation":30,"output":10}}' \
  > "$score_run/$score_item/session.json"

hunk_text=$("$root/bin/plumb-bench-score" --corpus "$score_corpus" --run "demo=$score_run")
hunk_json=$("$root/bin/plumb-bench-score" --corpus "$score_corpus" --run "demo=$score_run" --json)
hunk_text_numbers=$(printf '%s\n' "$hunk_text" | awk '$1 == "demo" && $2 == "overall" {print $4 "/" $5 "/" $6 "/" $7 "/" $8 "/" $9 "/" $10 "/" $11}')
hunk_json_numbers=$(printf '%s\n' "$hunk_json" | python3 -c 'import json, sys
r=json.load(sys.stdin)["runs"][0]["overall"]
print("{:.3f}/{:.3f}/{:.3f}/{}/{}/{}/{:.0f}/{:.0f}".format(
    r["precision"], r["recall"], r["f1"], r["findings"], r["truth_entries"],
    r["matched"], r["tokens_per_review"], r["tokens_per_review_median"]))')
eq "bench-score hunk precision/recall/F1 and JSON parity" "$hunk_json_numbers" "0.500/0.500/0.500/2/2/1/160/160"
eq "bench-score text carries the JSON numbers" "$hunk_text_numbers" "$hunk_json_numbers"
printf '%s\n' "$hunk_text" | grep -q '^not pruned yet: 00022-00031$' \
  && ok "bench-score lists the item that is not pruned yet" || ng "bench-score hid the unpruned item: [$hunk_text]"

file_numbers=$("$root/bin/plumb-bench-score" --corpus "$score_corpus" --run "demo=$score_run" \
  --granularity file --json | python3 -c 'import json, sys
r=json.load(sys.stdin)["runs"][0]["overall"]
print("{:.3f}/{:.3f}/{:.3f}/{}".format(r["precision"], r["recall"], r["f1"], r["matched"]))')
eq "bench-score file granularity matches separate hunks in one file" "$file_numbers" "1.000/1.000/1.000/2"

note_numbers=$("$root/bin/plumb-bench-score" --corpus "$score_corpus" --run "demo=$score_run" \
  --include-note --json | python3 -c 'import json, sys
r=json.load(sys.stdin)["runs"][0]["overall"]
print("{:.4f}/{:.4f}/{:.4f}/{}".format(r["precision"], r["recall"], r["f1"], r["findings"]))')
eq "bench-score include-note adds the located NOTE finding" "$note_numbers" "0.3333/0.5000/0.4000/3"

score_tolerant_corpus="$sandbox_root/score-tolerant-corpus"
score_tolerant_run="$sandbox_root/score-tolerant-run"
template_item="00041-00042"; free_form_item="00043-00044"
mkdir -p "$score_tolerant_corpus/$template_item" "$score_tolerant_run/$template_item" \
  "$score_tolerant_corpus/$free_form_item" "$score_tolerant_run/$free_form_item"
printf '%s\n' '{"repo":"example/repo","number":41,"sha":"head","base_sha":"base","title":"template","fixed_by":42,"grade":"easy"}' \
  > "$score_tolerant_corpus/$template_item/pr.json"
printf '%s\n' '[{"file":"scripts/e2e-lib.mjs","lines":[45,49],"source":"fix#42","reviewed":true,"note":"middle location"}]' \
  > "$score_tolerant_corpus/$template_item/truth.json"
printf '%s\n' \
  '## Fix before merge (FIX):' \
  '| # | Confidence | Where | How it breaks |' \
  '|---|---|---|---|' \
  '| 1 | CONFIRMED | `scripts/e2e-core.mjs:184`, `scripts/e2e-lib.mjs:47`, `terraform/staging/README.md:160` | three places |' \
  > "$score_tolerant_run/$template_item/verdict.md"
printf '%s\n' '{"repo":"example/repo","number":43,"sha":"head","base_sha":"base","title":"free form","fixed_by":44,"grade":"easy"}' \
  > "$score_tolerant_corpus/$free_form_item/pr.json"
printf '%s\n' '[{"file":".github/workflows/pr-gate.yml","lines":[72,78],"source":"fix#44","reviewed":true,"note":"free form"}]' \
  > "$score_tolerant_corpus/$free_form_item/truth.json"
printf '%s\n' \
  '### F-1 — [CONFIRMED / **BLOCK**] first finding' \
  '| | |' \
  '| --- | --- |' \
  '| Where | `.github/workflows/pr-gate.yml:75`（regex）／ `.github/pull_request_template.md:23` |' \
  '| 確度 | CONFIRMED |' \
  '### F-2 — [PLAUSIBLE / FIX] second finding' \
  'This finding deliberately has no Where line.' \
  > "$score_tolerant_run/$free_form_item/verdict.md"
tolerant_numbers=$("$root/bin/plumb-bench-score" --corpus "$score_tolerant_corpus" \
  --run "tolerant=$score_tolerant_run" --json | python3 -c 'import json, sys
rows={row["id"]: row for row in json.load(sys.stdin)["runs"][0]["items"]}
print("{}/{}|{}/{}".format(rows["00041-00042"]["findings"], rows["00041-00042"]["matched"],
                         rows["00043-00044"]["findings"], rows["00043-00044"]["matched"]))')
eq "bench-score accepts multi-location level-2 sections and free-form findings" \
  "$tolerant_numbers" "1/1|2/1"

translated_item="00321-00332"
mkdir -p "$score_tolerant_corpus/$translated_item" "$score_tolerant_run/$translated_item"
printf '%s\n' '{"repo":"example/repo","number":321,"sha":"head","base_sha":"base","title":"translated table","fixed_by":332,"grade":"easy"}' \
  > "$score_tolerant_corpus/$translated_item/pr.json"
printf '%s\n' '[
  {"file":".github/workflows/pr-gate.yml","lines":[64,70],"source":"fix#332","reviewed":true,"note":"first translated row"},
  {"file":".github/workflows/pr-gate.yml","lines":[72,78],"source":"fix#332","reviewed":true,"note":"second translated row"}
]' > "$score_tolerant_corpus/$translated_item/truth.json"
printf '%s\n' \
  '## ブロッカー（BLOCK）' \
  '| # | 確度 | 箇所 | 壊れ方 |' \
  '|---|---|---|---|' \
  '| 1 | CONFIRMED | `.github/workflows/pr-gate.yml:60` | first |' \
  '## マージ前に直す（FIX）' \
  '| # | 確度 | 箇所 | 壊れ方 |' \
  '|---|---|---|---|' \
  '| 1 | CONFIRMED | `.github/workflows/pr-gate.yml:53-67` | second |' \
  > "$score_tolerant_run/$translated_item/verdict.md"
translated_numbers=$("$root/bin/plumb-bench-score" --corpus "$score_tolerant_corpus" \
  --run "tolerant=$score_tolerant_run" --json | python3 -c 'import json, sys
rows={row["id"]: row for row in json.load(sys.stdin)["runs"][0]["items"]}
row=rows["00321-00332"]
print("{}/{}".format(row["findings"], row["matched"]))')
eq "bench-score reads locations from translated tables without a Where column" \
  "$translated_numbers" "2/2"

summary_item="00225-00234"
mkdir -p "$score_tolerant_corpus/$summary_item" "$score_tolerant_run/$summary_item"
printf '%s\n' '{"repo":"example/repo","number":225,"sha":"head","base_sha":"base","title":"summary and details","fixed_by":234,"grade":"medium"}' \
  > "$score_tolerant_corpus/$summary_item/pr.json"
printf '%s\n' '[{"file":"frontend/src/lib/db/auth-repo.ts","lines":[10,12],"source":"fix#234","reviewed":true,"note":"one overlap"}]' \
  > "$score_tolerant_corpus/$summary_item/truth.json"
printf '%s\n' \
  '## 2. Findings' \
  '| # | 確度 | ブロッキング | 件名 | Where |' \
  '|---|---|---|---|---|' \
  '| F1 | CONFIRMED | FIX | first | `frontend/src/lib/db/auth-repo.ts:11` |' \
  '| F2 | CONFIRMED | BLOCK | second | `frontend/src/lib/db/repo.ts:20` |' \
  '| F3 | CONFIRMED | FIX | third | `frontend/src/lib/db/repo.ts:30` |' \
  '| F4 | CONFIRMED | FIX | fourth | `frontend/src/db/migrations/0028.sql:40` / `terraform/production/cloudrun.tf:41` |' \
  '| F5 | CONFIRMED | FIX | fifth | `frontend/src/app/admin/tenant.tsx:50` |' \
  '### F1 — first' \
  '- **Where**: `frontend/src/lib/db/auth-repo.ts:11`' \
  '### F-2 — second' \
  '* Where - `frontend/src/lib/db/repo.ts:20`' \
  '### f 3 — third' \
  '| Where | `frontend/src/lib/db/repo.ts:30` |' \
  '### F4 — fourth' \
  'Where: `frontend/src/db/migrations/0028.sql:40` / `terraform/production/cloudrun.tf:41`' \
  '### f-5 — fifth' \
  '- __Where__: `frontend/src/app/admin/tenant.tsx:50`' \
  '## 3. NOTE（記録のみ・今回は直さない）' \
  '| # | 内容 | Where |' \
  '|---|---|---|' \
  '| N1 | first note | `notes/one.md:1` |' \
  '| N2 | says FIX but remains a note | `notes/two.md:2` |' \
  '| N3 | third note | `notes/three.md:3` |' \
  '### N1 — first note detail' \
  '- **Where**: `notes/one.md:1`' \
  > "$score_tolerant_run/$summary_item/verdict.md"
summary_numbers=$(
  "$root/bin/plumb-bench-score" --corpus "$score_tolerant_corpus" \
    --run "tolerant=$score_tolerant_run" --json | python3 -c 'import json, sys
rows={row["id"]: row for row in json.load(sys.stdin)["runs"][0]["items"]}
row=rows["00225-00234"]
print("{}/{}".format(row["findings"], row["matched"]), end="")'
  "$root/bin/plumb-bench-score" --corpus "$score_tolerant_corpus" \
    --run "tolerant=$score_tolerant_run" --include-note --json | python3 -c 'import json, sys
rows={row["id"]: row for row in json.load(sys.stdin)["runs"][0]["items"]}
row=rows["00225-00234"]
print("|{}/{}".format(row["findings"], row["matched"]))'
)
eq "bench-score deduplicates 00225-shaped tables and headings while gating NOTE rows" \
  "$summary_numbers" "5/1|8/1"

table_rules_item="00045-00046"
mkdir -p "$score_tolerant_corpus/$table_rules_item" "$score_tolerant_run/$table_rules_item"
printf '%s\n' '{"repo":"example/repo","number":45,"sha":"head","base_sha":"base","title":"table rules","fixed_by":46,"grade":"easy"}' \
  > "$score_tolerant_corpus/$table_rules_item/pr.json"
printf '%s\n' '[{"file":"target.py","lines":[4,6],"source":"fix#46","reviewed":true,"note":"severity row"}]' \
  > "$score_tolerant_corpus/$table_rules_item/truth.json"
printf '%s\n' \
  '## Context' \
  '| Status | wHeRe |' \
  '|---|---|' \
  '| BLOCK | `target.py:5` |' \
  '| informational | `context.md:2` |' \
  '## Findings from scan' \
  '| Detail | Where |' \
  '|---|---|' \
  '| no severity word | `finding.py:3` |' \
  '## Appendix NOTE' \
  '| Status | Where |' \
  '|---|---|' \
  '| FIX | `note-table.md:4` |' \
  '### N-1 — numbered note' \
  'Where: `note-heading.md:5`' \
  > "$score_tolerant_run/$table_rules_item/verdict.md"
table_rule_numbers=$(
  "$root/bin/plumb-bench-score" --corpus "$score_tolerant_corpus" \
    --run "tolerant=$score_tolerant_run" --json | python3 -c 'import json, sys
rows={row["id"]: row for row in json.load(sys.stdin)["runs"][0]["items"]}
row=rows["00045-00046"]
print("{}/{}".format(row["findings"], row["matched"]), end="")'
  "$root/bin/plumb-bench-score" --corpus "$score_tolerant_corpus" \
    --run "tolerant=$score_tolerant_run" --include-note --json | python3 -c 'import json, sys
rows={row["id"]: row for row in json.load(sys.stdin)["runs"][0]["items"]}
row=rows["00045-00046"]
print("|{}/{}".format(row["findings"], row["matched"]))'
)
eq "bench-score applies generic table headings, row severity, and numbered NOTE rules" \
  "$table_rule_numbers" "2/1|5/1"

pareto_noisy="$sandbox_root/pareto-noisy"; pareto_tie="$sandbox_root/pareto-tie"
pareto_outlier="$sandbox_root/pareto-outlier"
pareto_uncosted="$sandbox_root/pareto-uncosted"; missing_run="$sandbox_root/missing-run"
mkdir -p "$pareto_noisy/$score_item" "$pareto_tie/$score_item" \
  "$pareto_outlier/$score_item" "$pareto_uncosted/$score_item" "$missing_run/$score_item"
printf '%s\n' \
  '### Blockers (BLOCK)' \
  '| # | Confidence | Where | How it breaks |' \
  '|---|---|---|---|' \
  '| 1 | CONFIRMED | `app.py:11` | hit |' \
  '| 2 | PLAUSIBLE | `app.py:70` | false positive |' \
  '| 3 | PLAUSIBLE | `other.py:1` | false positive |' \
  '### Fix before merge (FIX)' \
  '| # | Confidence | Where | How it breaks |' \
  '|---|---|---|---|' \
  > "$pareto_noisy/$score_item/verdict.md"
cp "$score_run/$score_item/session.json" "$pareto_noisy/$score_item/session.json"
cp "$score_run/$score_item/verdict.md" "$pareto_tie/$score_item/verdict.md"
cp "$score_run/$score_item/session.json" "$pareto_tie/$score_item/session.json"
printf '%s\n' \
  '### Blockers (BLOCK)' \
  '| # | Confidence | Where | How it breaks |' \
  '|---|---|---|---|' \
  '| 1 | CONFIRMED | `app.py:11` | first hit |' \
  '| 2 | CONFIRMED | `app.py:101` | second hit |' \
  '### Fix before merge (FIX)' \
  '| # | Confidence | Where | How it breaks |' \
  '|---|---|---|---|' \
  > "$pareto_uncosted/$score_item/verdict.md"
printf '%s\n' '{"token_totals":{"input":100,"cache_creation":30,"output":10}}' \
  > "$pareto_uncosted/$score_item/session.json"

# Give the Pareto comparison three reviews per run. The outlier run has a higher mean than demo
# but a lower median, so it belongs on the frontier only when median tokens/review drives cost.
pareto_item_two="00031-00032"; pareto_item_three="00033-00034"
for item in "$pareto_item_two" "$pareto_item_three"; do
  mkdir -p "$score_corpus/$item" "$score_run/$item" "$pareto_noisy/$item" \
    "$pareto_tie/$item" "$pareto_outlier/$item" "$pareto_uncosted/$item"
  cp "$score_corpus/$score_item/pr.json" "$score_corpus/$item/pr.json"
  cp "$score_corpus/$score_item/truth.json" "$score_corpus/$item/truth.json"
  cp "$score_run/$score_item/verdict.md" "$score_run/$item/verdict.md"
  cp "$score_run/$score_item/session.json" "$score_run/$item/session.json"
  cp "$pareto_noisy/$score_item/verdict.md" "$pareto_noisy/$item/verdict.md"
  cp "$pareto_noisy/$score_item/session.json" "$pareto_noisy/$item/session.json"
  cp "$pareto_tie/$score_item/verdict.md" "$pareto_tie/$item/verdict.md"
  cp "$pareto_tie/$score_item/session.json" "$pareto_tie/$item/session.json"
  cp "$pareto_uncosted/$score_item/verdict.md" "$pareto_uncosted/$item/verdict.md"
  cp "$pareto_uncosted/$score_item/session.json" "$pareto_uncosted/$item/session.json"
done
for item in "$score_item" "$pareto_item_two" "$pareto_item_three"; do
  cp "$score_run/$score_item/verdict.md" "$pareto_outlier/$item/verdict.md"
done
printf '%s\n' '{"token_usage":{"input":1000,"cache_read":0,"cache_creation":0,"output":0}}' \
  > "$pareto_outlier/$score_item/session.json"
for item in "$pareto_item_two" "$pareto_item_three"; do
  printf '%s\n' '{"token_usage":{"input":10,"cache_read":0,"cache_creation":0,"output":0}}' \
    > "$pareto_outlier/$item/session.json"
done

pareto_out=$("$root/bin/plumb-bench-score" --corpus "$score_corpus" \
  --run "demo=$score_run" --run "noisy=$pareto_noisy" --run "tie=$pareto_tie" \
  --run "outlier=$pareto_outlier" --run "uncosted=$pareto_uncosted")
pareto_json=$("$root/bin/plumb-bench-score" --corpus "$score_corpus" \
  --run "demo=$score_run" --run "noisy=$pareto_noisy" --run "tie=$pareto_tie" \
  --run "outlier=$pareto_outlier" --run "uncosted=$pareto_uncosted" --json)
pareto_median_check=$(printf '%s\n' "$pareto_json" | python3 -c 'import json, sys
r=json.load(sys.stdin)
runs={run["name"]: run["overall"] for run in r["runs"]}
outlier=runs["outlier"]
ok=(outlier["tokens_per_review"] > runs["demo"]["tokens_per_review"]
    and outlier["tokens_per_review_median"] < runs["demo"]["tokens_per_review_median"]
    and r["pareto"] == ["outlier"])
print("ok" if ok else "wrong")')
if printf '%s\n' "$pareto_out" | grep -q '^pareto: outlier (by median tokens/review)$' \
    && printf '%s\n' "$pareto_out" | grep -q \
      '^not compared: uncosted (tokens/review unavailable; token_totals missing cache_read)$' \
    && [ "$pareto_median_check" = "ok" ]; then
  ok "bench-score uses median cost for Pareto despite an inflated mean"
else
  ng "bench-score Pareto disclosure is wrong: [$pareto_out]"
fi

rm -rf "$score_corpus/$pareto_item_two" "$score_corpus/$pareto_item_three"

missing_out=$("$root/bin/plumb-bench-score" --corpus "$score_corpus" --run "missing=$missing_run" 2>&1)
missing_code=$?
if [ "$missing_code" = 0 ] && printf '%s\n' "$missing_out" | grep -q \
    '^no verdict: missing/00021-00030$' && printf '%s\n' "$missing_out" | grep -Eq \
    '^missing[[:space:]]+overall[[:space:]]+all[[:space:]]+0\.000[[:space:]]+0\.000[[:space:]]+0\.000[[:space:]]+0[[:space:]]+2[[:space:]]+0'; then
  ok "bench-score lists a missing verdict and scores it as zero findings"
else
  ng "bench-score mishandled a missing verdict: code=$missing_code output=[$missing_out]"
fi

unpruned="$sandbox_root/unpruned-corpus"; mkdir -p "$unpruned/$unpruned_item"
cp "$score_corpus/$unpruned_item/pr.json" "$score_corpus/$unpruned_item/truth.json" "$unpruned/$unpruned_item/"
"$root/bin/plumb-bench-score" --corpus "$unpruned" --run "demo=$score_run" >/dev/null 2>&1
eq "bench-score refuses a fully unpruned corpus with exit 2" "$?" "2"

# A key that is configured returns its value
eq "a configured key" "$(PLUMB_CONFIG="$cfg" bash "$root/scripts/plumb-config.sh" role.judge)" "codex"
# Whitespace around the value is stripped
eq "whitespace is stripped" "$(PLUMB_CONFIG="$cfg" bash "$root/scripts/plumb-config.sh" role.bulk)" "cursor-agent"
# An unset key returns the default
eq "unset returns the default" "$(PLUMB_CONFIG="$cfg" bash "$root/scripts/plumb-config.sh" pane.driver none)" "none"
# With no config file it still returns the default and does not exit abnormally
eq "the default even with no file" "$(PLUMB_CONFIG=/nonexistent bash "$root/scripts/plumb-config.sh" role.judge none)" "none"
PLUMB_CONFIG=/nonexistent bash "$root/scripts/plumb-config.sh" role.judge >/dev/null 2>&1 \
  && ok "exit 0 even with no file" || ng "exited abnormally with no file"
# A key holding regex metacharacters does not mismatch onto another line
eq "a key with metacharacters does not mismatch" "$(PLUMB_CONFIG="$cfg" bash "$root/scripts/plumb-config.sh" 'role.[judge' DEFAULT)" "DEFAULT"

# Codex installation is additive and idempotent. Exercise it only against the temporary home.
codex_home="$sandbox_root/codex-home"
CODEX_HOME="$codex_home" "$root/bin/plumb-codex-install" --user >/dev/null 2>&1
eq "Codex user profile is installed" "$?" "0"
cmp -s "$root/.codex/config.toml" "$codex_home/plumb.config.toml" \
  && ok "Codex profile matches the project source" \
  || ng "Codex profile differs from the project source"
installed_agents=$(find "$codex_home/agents" -name '*.toml' -type f | wc -l | tr -d ' ')
shipped_codex_agents=$(find "$root/.codex/agents" -name '*.toml' -type f | wc -l | tr -d ' ')
eq "Codex custom agents are installed" "$installed_agents" "$shipped_codex_agents"
CODEX_HOME="$codex_home" "$root/bin/plumb-codex-install" --user --check >/dev/null 2>&1
eq "Codex install check accepts an exact installation" "$?" "0"
CODEX_HOME="$codex_home" "$root/bin/plumb-codex-install" --user >/dev/null 2>&1
eq "Codex installer is idempotent" "$?" "0"
printf '# local change\n' >> "$codex_home/agents/plumb-explorer.toml"
CODEX_HOME="$codex_home" "$root/bin/plumb-codex-install" --user >/dev/null 2>&1
eq "Codex installer refuses a differing destination" "$?" "1"
CODEX_HOME="$codex_home" "$root/bin/plumb-codex-install" --user --force >/dev/null 2>&1
eq "Codex installer force restores plumb-owned files" "$?" "0"
cmp -s "$root/.codex/agents/plumb-explorer.toml" "$codex_home/agents/plumb-explorer.toml" \
  && ok "Codex force install restored the agent" \
  || ng "Codex force install did not restore the agent"

# The optional setup entrypoint is loaded from an installed plugin, not from the source checkout a
# person happened to clone. Recreate that package shape and execute the setup skill's own adapter
# against a clean Codex home. If the skill moves without its adapter or installer, or packaging omits
# any part of that path, this test goes red.
plugin_copy="$sandbox_root/plugin-cache/plumb/plumb/0.7.0"
setup_home="$sandbox_root/setup-home"
if [ -f "$root/skills/setup/SKILL.md" ]; then
  mkdir -p "$plugin_copy/skills" "$plugin_copy/bin"
  cp -R "$root/skills/setup" "$plugin_copy/skills/setup"
  cp -R "$root/.codex" "$plugin_copy/.codex"
  cp "$root/bin/plumb-codex-install" "$plugin_copy/bin/plumb-codex-install"
  setup_adapter="$plugin_copy/skills/setup/scripts/install.sh"
  CODEX_HOME="$setup_home" "$setup_adapter" --user >/dev/null 2>&1
  setup_code=$?
  if [ -x "$setup_adapter" ] \
      && [ "$setup_code" = 0 ] \
      && cmp -s "$plugin_copy/.codex/config.toml" "$setup_home/plumb.config.toml" \
      && [ "$(find "$setup_home/agents" -name '*.toml' -type f | wc -l | tr -d ' ')" = "$shipped_codex_agents" ]; then
    ok "installed-plugin setup resolves and installs the optional Codex sidecar"
  else
    ng "installed-plugin setup failed: code=$setup_code"
  fi
else
  ng "installed-plugin setup skill is missing"
fi

# Preflight must make a conflicting install all-or-nothing, and --force must not follow a target link.
conflict_home="$sandbox_root/codex-conflict-home"
mkdir -p "$conflict_home"
printf '# owner configuration\n' > "$conflict_home/plumb.config.toml"
CODEX_HOME="$conflict_home" "$root/bin/plumb-codex-install" --user >/dev/null 2>&1
eq "Codex conflict fails before installation" "$?" "1"
[ ! -e "$conflict_home/agents/plumb-worker.toml" ] \
  && ok "Codex conflict leaves no mixed agent state" \
  || ng "Codex conflict installed agents before failing"

link_home="$sandbox_root/codex-link-home"
mkdir -p "$link_home"
external_config="$sandbox_root/external-codex-config"
printf '# external data\n' > "$external_config"
ln -s "$external_config" "$link_home/plumb.config.toml"
CODEX_HOME="$link_home" "$root/bin/plumb-codex-install" --user --force >/dev/null 2>&1
eq "Codex force install rejects a symbolic-link destination" "$?" "1"
eq "Codex force install leaves the link target untouched" "$(cat "$external_config")" "# external data"

directory_home="$sandbox_root/codex-directory-home"
mkdir -p "$directory_home/plumb.config.toml"
CODEX_HOME="$directory_home" "$root/bin/plumb-codex-install" --user --force >/dev/null 2>&1
eq "Codex force install rejects a directory destination" "$?" "1"
[ ! -e "$directory_home/plumb.config.toml/config.toml" ] \
  && ok "Codex directory destination receives no nested config" \
  || ng "Codex installer copied into a destination directory"

# Atomic per-file replacement means an interrupted run cannot leave a truncated target. Exact installed
# files plus a missing destination are the recoverable state; a normal rerun must converge from it.
rm "$codex_home/agents/plumb-worker.toml"
CODEX_HOME="$codex_home" "$root/bin/plumb-codex-install" --user >/dev/null 2>&1
eq "Codex install converges when one destination is missing" "$?" "0"
cmp -s "$root/.codex/agents/plumb-worker.toml" "$codex_home/agents/plumb-worker.toml" \
  && ok "Codex rerun restored the missing agent" \
  || ng "Codex rerun did not restore the missing agent"

project_install="$sandbox_root/codex-project"
mkdir -p "$project_install"
"$root/bin/plumb-codex-install" --project "$project_install" >/dev/null 2>&1
eq "Codex project configuration is installed" "$?" "0"
cmp -s "$root/.codex/config.toml" "$project_install/.codex/config.toml" \
  && ok "Codex project profile matches the source" \
  || ng "Codex project profile differs from the source"

# isolate-pollution: separating out "it passes alone but fails as a set".
# What matters is not **finding** the culprit but never silently returning 0 when it was not
# found and when the premise is broken (**principle-gate-claims-on-evidence**).
ipd="$sandbox_root/ip"; mkdir -p "$ipd"
mark="$ipd/MARK"
printf '#!/bin/sh\nexit 0\n' > "$ipd/clean.sh"
printf '#!/bin/sh\ntouch "%s"\n' "$mark" > "$ipd/dirty.sh"
printf '#!/bin/sh\ntouch "%s"\n' "$mark" > "$ipd/di rty.sh"   # a name with a space in it
ip() { ( cd "$ipd" && bash "$root/scripts/isolate-pollution.sh" "$@" ); }

rm -f "$mark"
out=$(ip "test -e $mark" sh clean.sh dirty.sh clean.sh); code=$?
eq "it identifies the polluter" "$code" "1"
printf '%s' "$out" | grep -q 'polluter: dirty.sh' \
  && ok "it prints the polluter's name" || ng "the polluter's name is not printed: [$out]"

rm -f "$mark"
ip "test -e $mark" sh clean.sh clean.sh >/dev/null 2>&1
eq "0 when there is no culprit" "$?" "0"

# Residue left over before the run makes the first case look guilty. Return 1 here and
# **an innocent case gets reported as the culprit.** A broken premise fails with a different code.
touch "$mark"
ip "test -e $mark" sh clean.sh >/dev/null 2>&1
eq "pre-existing pollution fails with 2" "$?" "2"
rm -f "$mark"

ip foo >/dev/null 2>&1
eq "too few arguments fails with 2" "$?" "2"

# Split a target name on its space and it runs an unrelated name and names the wrong culprit
rm -f "$mark"
out=$(ip "test -e $mark" sh clean.sh 'di rty.sh')
printf '%s' "$out" | grep -q 'polluter: di rty.sh' \
  && ok "it does not split a name with a space" || ng "it breaks on a name with a space: [$out]"

# Run doctor while imitating "the machine of someone who has none of this".
# Let only git and gh through; take the optional tools (codex / cursor-agent / herdr) off PATH.
# Do this on the bare PATH and, in an environment where those exist, it is vacuously true and the
# branch goes unverified.
sandbox="$sandbox_root/bin"; mkdir -p "$sandbox"
for c in git gh; do
  # `command -v` also picks up shell functions and aliases. `type -P` returns only the real file
  # on PATH. Fail to get the real file here and doctor runs with $c missing from the sandbox, and
  # **a broken premise in the test gets reported as a defect in doctor.** Fail in different words.
  p=$(type -P "$c" 2>/dev/null)
  if [ -n "$p" ] && [ -x "$p" ]; then
    ln -s "$p" "$sandbox/$c"
  elif [ "$c" = gh ]; then
    # A machine without gh gets told so once, by doctor's own gh line. Stub it here so selftest
    # does not repeat that as "selftest is failing". The sandbox never calls gh for real.
    printf '#!/bin/sh\nexit 0\n' > "$sandbox/gh"; chmod +x "$sandbox/gh"
  else
    ng "cannot stage $c in the sandbox (not a defect in doctor: the premise of this test is broken)"
  fi
done

# Strip PATH but leave HOME alone and the owner's own ~/.claude (private agents and all) is always
# true, so the "someone who has none of this" branch goes unverified. Build a fake HOME and imitate
# **someone who installed plumb and nothing optional at all.**
# Until 2026-08-30 a superpowers directory was created here, because plumb checked for it as a
# dependency. **The dependencies are gone, so it comes out of what we imitate too.**
fake_home="$sandbox_root/home"
mkdir -p "$fake_home/.claude/projects" \
         "$fake_home/.claude/agents"

out=$(HOME="$fake_home" PATH="$sandbox:/usr/bin:/bin:/usr/sbin:/sbin" PLUMB_RUNTIME=claude PLUMB_IN_SELFTEST=1 PLUMB_CONFIG=/nonexistent \
      bash "$root/scripts/doctor.sh" "$root" 2>&1)
ng_count=$(printf '%s\n' "$out" | grep -c '^  NG ' || true)
eq "NG count from doctor in a bare environment" "$ng_count" "0"

# Codex-only users must not need a Claude installation. Test the CLI's structured installed list,
# including a disabled plugin and a similarly named plugin (neither is an enabled plumb install).
codex_only_home="$sandbox_root/codex-only-home"
mkdir -p "$codex_only_home"
printf '#!/bin/sh\nprintf '\''%%s\\n'\'' "$PLUMB_TEST_PLUGINS"\n' > "$sandbox/codex"
chmod +x "$sandbox/codex"
python_bin=$(type -P python3 2>/dev/null || true)
if [ -n "$python_bin" ]; then
  ln -s "$python_bin" "$sandbox/python3"
  codex_doctor() {
    HOME="$codex_only_home" PATH="$sandbox:/usr/bin:/bin:/usr/sbin:/sbin" \
      PLUMB_RUNTIME=codex PLUMB_IN_SELFTEST=1 PLUMB_CONFIG=/nonexistent \
      PLUMB_TEST_PLUGINS="$1" bash "$root/scripts/doctor.sh" "$root" 2>&1
  }
  out=$(codex_doctor '{"installed":[{"name":"plumb","installed":true,"enabled":true}]}'); code=$?
  eq "doctor accepts Codex-only installation without Claude directories" "$code" "0"
  printf '%s\n' "$out" | grep -q 'enabled Codex plugin: plumb' \
    && ok "doctor verifies Codex plugin enablement" || ng "doctor did not verify Codex loading"
  codex_doctor '{"installed":[{"name":"plumb","installed":true,"enabled":false}]}' >/dev/null
  eq "doctor rejects disabled Codex plugin" "$?" "1"
  codex_doctor '{"installed":[{"name":"plumb-extra","installed":true,"enabled":true}]}' >/dev/null
  eq "doctor rejects a similarly named Codex plugin" "$?" "1"
  codex_doctor '{broken' >/dev/null
  eq "doctor rejects malformed Codex plugin output" "$?" "1"
else
  printf '  %-4s %s\n' "--" "Codex loading fixtures skipped: python3 unavailable"
fi

# Config format: a trailing ` # comment` is not part of the value, quotes are dropped, and a # with
# no whitespace before it, or inside quotes, stays. README's example carries inline comments, so a
# config copied from it must resolve to the bare command.
fmt_cfg="$sandbox_root/format-config"
printf '%s\n' \
  '# a whole-line comment' \
  'role.judge = codex exec   # another model family' \
  'role.bulk = "cursor agent # kept"   # dropped' \
  "pane.driver = 'herdr'" \
  'stack.tool = # nothing but a comment' \
  'bench.corpus = a#b' \
  'cost.session_budget_usd = 2 # two dollars' > "$fmt_cfg"
fmt() { PLUMB_CONFIG="$fmt_cfg" bash "$root/scripts/plumb-config.sh" "$@"; }
eq "plumb-config drops a trailing comment" "$(fmt role.judge)" "codex exec"
eq "plumb-config keeps a # inside quotes and drops the quotes" "$(fmt role.bulk)" "cursor agent # kept"
eq "plumb-config drops single quotes" "$(fmt pane.driver)" "herdr"
eq "plumb-config treats a comment-only value as unset" "$(fmt stack.tool DEF)" "DEF"
eq "plumb-config keeps a # with no whitespace before it" "$(fmt bench.corpus)" "a#b"
for h in plumb-config plumb-path plumb-doctor plumb-selftest; do
  h_out=$("$root/bin/$h" --help 2>/dev/null); h_code=$?
  case "$h_code|$h_out" in "0|usage: $h"*) ok "$h --help prints usage and exits 0" ;;
    *) ng "$h --help: code=$h_code output=[$h_out]" ;; esac
done
if command -v python3 >/dev/null 2>&1; then
  sl_fmt=$(printf '{"cost":{"total_cost_usd":1.5}}' | PLUMB_CONFIG=$fmt_cfg "$root/bin/plumb-statusline-cost")
  case "$sl_fmt" in *'75%'*) ok "statusline-cost reads a budget that carries a trailing comment" ;;
    *) ng "statusline-cost lost the commented budget: [$sl_fmt]" ;; esac
fi

# plumb-path: root = reads like plumb-config, and run/ outlives a linked worktree.
pp_repo="$sandbox_root/pp-repo"; mkdir -p "$pp_repo/.plumb"
git -C "$pp_repo" init -q
git -C "$pp_repo" -c user.name=selftest -c user.email=selftest@users.noreply.github.com \
  commit -q --allow-empty -m init
pp_repo=$(cd -P "$pp_repo" && pwd)
printf 'root = "x y"   # spaced\n' > "$pp_repo/.plumb/config"
eq "plumb-path strips quotes and a trailing comment from root" \
  "$(PLUMB_ROOT= bash "$root/scripts/plumb-path.sh" root "$pp_repo")" "$pp_repo/x y"
printf "root = 'art'\n" > "$pp_repo/.plumb/config"
eq "plumb-path strips single quotes from root" \
  "$(PLUMB_ROOT= bash "$root/scripts/plumb-path.sh" spec "$pp_repo")" "$pp_repo/art/specs"
rm -f "$pp_repo/.plumb/config"
pp_wt="$sandbox_root/pp-wt"
git -C "$pp_repo" worktree add -q --detach "$pp_wt" >/dev/null 2>&1
pp_wt=$(cd -P "$pp_wt" && pwd)
eq "plumb-path run from a linked worktree resolves through the main worktree" \
  "$(cd "$pp_wt" && PLUMB_ROOT= bash "$root/scripts/plumb-path.sh" run)" "$pp_repo/.plumb/run"
eq "plumb-path spec from a linked worktree stays in that checkout" \
  "$(cd "$pp_wt" && PLUMB_ROOT= bash "$root/scripts/plumb-path.sh" spec)" "$pp_wt/.plumb/specs"
pp_out="$sandbox_root/pp-outside"; mkdir -p "$pp_out"
pp_msg=$(cd "$pp_out" && GIT_CEILING_DIRECTORIES="$sandbox_root" PLUMB_ROOT= \
  bash "$root/scripts/plumb-path.sh" run --mkdir 2>&1); pp_code=$?
case "$pp_code|$pp_msg" in 1*PLUMB_ROOT*) ok "plumb-path outside a repository fails and names PLUMB_ROOT" ;;
  *) ng "plumb-path outside a repository: code=$pp_code output=[$pp_msg]" ;; esac
eq "plumb-path outside a repository works with an absolute PLUMB_ROOT" \
  "$(cd "$pp_out" && GIT_CEILING_DIRECTORIES="$sandbox_root" PLUMB_ROOT="$pp_out/art" \
     bash "$root/scripts/plumb-path.sh" run --mkdir && [ -d "$pp_out/art/run" ] && echo made)" \
  "$pp_out/art/run
made"

# plumb-path project: the contract file belongs to the checkout, never moved by PLUMB_ROOT or
# `root =` in .plumb/config, and it is written by people (no --mkdir).
mkdir -p "$pp_repo/sub/dir"
eq "plumb-path project prints the contract path (file need not exist)" \
  "$(cd "$pp_repo" && PLUMB_ROOT= bash "$root/scripts/plumb-path.sh" project)" "$pp_repo/.plumb/project.toml"
eq "plumb-path project works from a subdirectory" \
  "$(cd "$pp_repo/sub/dir" && PLUMB_ROOT= bash "$root/scripts/plumb-path.sh" project)" "$pp_repo/.plumb/project.toml"
eq "plumb-path project from a linked worktree is that worktree's own file" \
  "$(cd "$pp_wt" && PLUMB_ROOT= bash "$root/scripts/plumb-path.sh" project)" "$pp_wt/.plumb/project.toml"
eq "plumb-path project ignores PLUMB_ROOT" \
  "$(cd "$pp_repo" && PLUMB_ROOT=/tmp/x bash "$root/scripts/plumb-path.sh" project)" "$pp_repo/.plumb/project.toml"
printf "root = 'art'\n" > "$pp_repo/.plumb/config"
eq "plumb-path project ignores root = in .plumb/config" \
  "$(cd "$pp_repo" && PLUMB_ROOT= bash "$root/scripts/plumb-path.sh" project)" "$pp_repo/.plumb/project.toml"
rm -f "$pp_repo/.plumb/config"
eq "plumb-path project takes a repo argument" \
  "$(PLUMB_ROOT= bash "$root/scripts/plumb-path.sh" project "$pp_repo")" "$pp_repo/.plumb/project.toml"
(cd "$pp_repo" && bash "$root/scripts/plumb-path.sh" project --mkdir >/dev/null 2>&1)
eq "plumb-path project --mkdir exits 2" "$?" "2"
[ -e "$pp_repo/.plumb/project.toml" ] && ng "plumb-path project --mkdir created the contract" \
  || ok "plumb-path project --mkdir creates nothing"
pp_msg=$(cd "$pp_out" && GIT_CEILING_DIRECTORIES="$sandbox_root" PLUMB_ROOT= \
  bash "$root/scripts/plumb-path.sh" project 2>&1); pp_code=$?
case "$pp_code|$pp_msg" in 1*"git repository"*) ok "plumb-path project outside a repository exits 1 with the existing message" ;;
  *) ng "plumb-path project outside a repository: code=$pp_code output=[$pp_msg]" ;; esac

# plumb-project: the contract reader. Each case runs in a temp repository; the file is parsed as a
# whole, so a break anywhere makes every key invalid.
if command -v python3 >/dev/null 2>&1; then
  pj_repo="$sandbox_root/pj-repo"; mkdir -p "$pj_repo/.plumb"
  git -C "$pj_repo" init -q
  pj_repo=$(cd -P "$pj_repo" && pwd)
  pj_file="$pj_repo/.plumb/project.toml"
  pj_has_toml=0; python3 -c 'import tomllib' >/dev/null 2>&1 && pj_has_toml=1
  # pjr <args>: sets pj_out (stdout), pj_err (stderr), pj_code (exit status).
  pjr() {
    pj_out=$(cd "$pj_repo" && "$root/bin/plumb-project" "$@" 2>"$sandbox_root/pj-err"); pj_code=$?
    pj_err=$(cat "$sandbox_root/pj-err")
  }
  # pjj <json>: outcome|key|value|message from one JSON answer.
  pjj() { python3 -c 'import json, sys
d = json.loads(sys.argv[1])
assert sorted(d) == ["key", "message", "outcome", "value"], sorted(d)
print("|".join([d["outcome"], str(d["key"]), json.dumps(d["value"], sort_keys=True), d["message"]]))' "$1"; }
  pjw() { printf '%s\n' "$@" > "$pj_file"; }

  rm -f "$pj_file"
  pjr rework.required_authors
  eq "plumb-project with no contract prints nothing and exits 0" "$pj_code|$pj_out|$pj_err" "0||"
  pjr --json rework.required_authors
  eq "plumb-project --json with no contract is absent" "$(pjj "$pj_out")|$pj_code" 'absent|rework.required_authors|null|no contract file|0'
  pjr --enforce rework.required_authors
  eq "plumb-project --enforce with no contract is empty and exits 0" "$pj_code|$pj_out" "0|"
  pjr --json
  eq "plumb-project --json without a key and without a file is absent" "$(pjj "$pj_out")" 'absent|None|null|no contract file'

  if [ "$pj_has_toml" = 1 ]; then
    pjw 'schema = 1'
    pjr rework.required_authors
    eq "plumb-project with the key unset prints nothing and exits 0" "$pj_code|$pj_out|$pj_err" "0||"
    pjr --json rework.required_authors
    eq "plumb-project --json with the key unset is absent" "$(pjj "$pj_out")" 'absent|rework.required_authors|null|key not set'
    pjr --json
    eq "plumb-project --json without a key returns the whole contract" "$(pjj "$pj_out")" 'set|None|{"schema": 1}|'
    pjr nonsense.key
    eq "plumb-project treats a key outside the schema as unset" "$pj_code|$pj_out|$pj_err" "0||"

    pjw 'schema = 1' '[repo]' 'base_branch = "develop"' \
        '[rework]' 'required_authors = ["Alice", "bot-1"]' 'lookahead_days = 7' \
        '[ledger]' 'classify = [ { glob = "frontend/**", class = "frontend" } ]' 'timezone = "Asia/Tokyo"' \
        '[verify]' 'lookup = "node a.mjs"' 'up = "node b.mjs"' 'down = "node c.mjs"' 'scenarios = "docs/x"' \
        '[failure]' 'extra_codes = [ { code = "P01", mechanism = "m" } ]'
    pjr repo.base_branch;                eq "plumb-project prints a string as-is" "$pj_code|$pj_out" "0|develop"
    pjr rework.required_authors;         eq "plumb-project prints an array of strings one per line" "$pj_code|$pj_out" $'0|Alice\nbot-1'
    pjr rework.lookahead_days;           eq "plumb-project prints an integer" "$pj_code|$pj_out" "0|7"
    pjr ledger.timezone;                 eq "plumb-project prints the time zone" "$pj_code|$pj_out" "0|Asia/Tokyo"
    pjr ledger.classify;                 eq "plumb-project prints an array of tables as JSON" "$pj_code|$pj_out" '0|[{"glob": "frontend/**", "class": "frontend"}]'
    pjr verify.lookup;                   eq "plumb-project prints verify.lookup" "$pj_code|$pj_out" "0|node a.mjs"
    pjr failure.extra_codes;             eq "plumb-project prints failure.extra_codes as JSON" "$pj_code|$pj_out" '0|[{"code": "P01", "mechanism": "m"}]'
    pjr --enforce rework.required_authors; eq "plumb-project --enforce returns the value of a set key" "$pj_code|$pj_out" $'0|Alice\nbot-1'
    pjr --json rework.lookahead_days
    eq "plumb-project --json for a set key" "$(pjj "$pj_out")" 'set|rework.lookahead_days|7|'

    # Every type error is invalid, names the key, prints nothing on stdout, and exits 2.
    while IFS='|' read -r pj_body pj_key; do
      [ -n "$pj_key" ] || continue
      printf 'schema = 1\n%b\n' "$pj_body" > "$pj_file"
      pjr repo.base_branch
      case "$pj_code|$pj_out|$pj_err" in "2||plumb-project: invalid: $pj_key: "*) ok "plumb-project rejects $pj_key" ;;
        *) ng "plumb-project did not reject $pj_key: [$pj_code|$pj_out|$pj_err]" ;; esac
    done <<'TYPES'
repo = 3|repo
[repo]\nbase_branch = 3|repo.base_branch
[rework]\nrequired_authors = "alice"|rework.required_authors
[rework]\nrequired_authors = ["a", 1]|rework.required_authors[1]
[rework]\nlookahead_days = 0|rework.lookahead_days
[rework]\nlookahead_days = "7"|rework.lookahead_days
[rework]\nlookahead_days = true|rework.lookahead_days
[rework]\nlookahead_days = 1.5|rework.lookahead_days
[ledger]\nclassify = "x"|ledger.classify
[ledger]\nclassify = ["x"]|ledger.classify[0]
[ledger]\nclassify = [ { glob = "a" } ]|ledger.classify[0].class
[ledger]\nclassify = [ { glob = 1, class = "a" } ]|ledger.classify[0].glob
[ledger]\ntimezone = 5|ledger.timezone
[ledger]\ntimezone = "Not/AZone"|ledger.timezone
[verify]\nup = 1|verify.up
[verify]\nscenarios = ["a"]|verify.scenarios
[failure]\nextra_codes = [ { code = "P01" } ]|failure.extra_codes[0].mechanism
[failure]\nextra_codes = "P01"|failure.extra_codes
TYPES

    pjw 'schema = 1' '[rework]' 'required_authors = ["alice"]' '[verify]' 'up = 1'
    pjr rework.required_authors
    case "$pj_code|$pj_out|$pj_err" in "2||plumb-project: invalid: verify.up: "*) ok "plumb-project: one bad value makes every key invalid" ;;
      *) ng "plumb-project trusted part of a broken file: [$pj_code|$pj_out|$pj_err]" ;; esac
    pjr --json rework.required_authors
    eq "plumb-project --json for an invalid file" "$(pjj "$pj_out" | cut -d'|' -f1,2,3)|$pj_code" 'invalid|rework.required_authors|null|2'
    pjr --enforce rework.required_authors
    eq "plumb-project --enforce exits 2 for an invalid file" "$pj_code|$pj_out" "2|"

    pjw 'schema = 2'
    pjr repo.base_branch
    case "$pj_code|$pj_err" in "2|plumb-project: invalid: schema: "*) ok "plumb-project rejects schema = 2" ;; *) ng "schema = 2: [$pj_code|$pj_err]" ;; esac
    pjw 'schema = "1"'
    pjr repo.base_branch; eq "plumb-project rejects schema = \"1\" (a string)" "$pj_code" "2"
    pjw '[repo]' 'base_branch = "develop"'
    pjr repo.base_branch
    case "$pj_code|$pj_err" in "2|plumb-project: invalid: schema: missing"*) ok "plumb-project rejects a missing schema" ;; *) ng "missing schema: [$pj_code|$pj_err]" ;; esac

    # A syntax error names the line and never echoes the file's contents.
    pjw 'schema = 1' 'secret_token_zzz = "unterminated'
    pjr repo.base_branch
    case "$pj_code|$pj_out|$pj_err" in "2||plumb-project: invalid: .plumb/project.toml: TOML syntax error at line 2")
        ok "plumb-project names the line of a TOML syntax error" ;;
      *) ng "bad TOML message: [$pj_code|$pj_out|$pj_err]" ;; esac
    case "$pj_err" in *zzz*) ng "plumb-project echoed the contract's contents" ;; *) ok "plumb-project does not echo the contract's contents" ;; esac
    printf 'schema = 1\n\377\376\n' > "$pj_file"
    pjr repo.base_branch; eq "plumb-project rejects a file that is not UTF-8" "$pj_code" "2"
    rm -f "$pj_file"; mkdir "$pj_file"
    pjr repo.base_branch; eq "plumb-project rejects a directory where the file should be" "$pj_code" "2"
    rmdir "$pj_file"

    pjw 'schema = 1' 'future = 1' '[extra]' 'x = 1' '[repo]' 'base_branch = "d"' 'weird = 1'
    pjr repo.base_branch
    eq "plumb-project succeeds with unknown keys" "$pj_code|$pj_out" "0|d"
    for pj_unknown in future extra repo.weird; do
      case "$pj_err" in *"warning: unknown key $pj_unknown"*) ok "plumb-project warns about unknown key $pj_unknown" ;;
        *) ng "plumb-project did not warn about $pj_unknown: [$pj_err]" ;; esac
    done
  else
    printf '  %-4s %s\n' "--" "plumb-project parsing cases skipped: this python3 has no tomllib"
  fi

  # No tomllib, simulated without a product flag: the module is blocked, then the script runs as __main__.
  pj_nolib() {
    pj_out=$(cd "$pj_repo" && python3 -c 'import os, runpy, sys
sys.modules["tomllib"] = None
sys.argv = ["plumb-project"] + sys.argv[1:]
runpy.run_path(os.environ["PJ_SCRIPT"], run_name="__main__")' "$@" 2>"$sandbox_root/pj-err"); pj_code=$?
    pj_err=$(cat "$sandbox_root/pj-err")
  }
  export PJ_SCRIPT="$root/scripts/plumb-project.py"
  pjw 'schema = 1' '[rework]' 'required_authors = ["alice"]'
  pj_nolib rework.required_authors
  eq "plumb-project without tomllib is unavailable (exit 3)" "$pj_code|$pj_out|$pj_err" \
    "3||plumb-project: unavailable: Python 3.11+ (tomllib) is required"
  pj_nolib --enforce rework.required_authors
  eq "plumb-project --enforce without tomllib exits 3" "$pj_code|$pj_out" "3|"
  pj_nolib --json rework.required_authors
  eq "plumb-project --json without tomllib is unavailable" "$(pjj "$pj_out")|$pj_code" \
    'unavailable|rework.required_authors|null|Python 3.11+ (tomllib) is required|3'
  rm -f "$pj_file"
  pj_nolib --enforce rework.required_authors
  eq "plumb-project without tomllib and without a file is still absent (no policy to read)" "$pj_code|$pj_out" "0|"
  unset PJ_SCRIPT

  pjr; eq "plumb-project with no arguments is a usage error" "$pj_code" "2"
  pjr --enforce; eq "plumb-project --enforce without a key is a usage error" "$pj_code" "2"
  pjr --bogus x; eq "plumb-project rejects an unknown option" "$pj_code" "2"
  pjr 'a..b'; eq "plumb-project rejects a malformed key" "$pj_code" "2"
  pj_out=$("$root/bin/plumb-project" --help 2>/dev/null); pj_code=$?
  case "$pj_code|$pj_out" in "0|usage: plumb-project"*) ok "plumb-project --help prints usage and exits 0" ;;
    *) ng "plumb-project --help: [$pj_code|$pj_out]" ;; esac
  # Outside a git repository there is nowhere the contract could be: fail closed, not "no policy".
  pj_outside="$sandbox_root/pj-outside"; mkdir -p "$pj_outside"
  pj_out=$(cd "$pj_outside" && GIT_CEILING_DIRECTORIES="$sandbox_root" "$root/bin/plumb-project" --enforce rework.required_authors 2>/dev/null); pj_code=$?
  eq "plumb-project outside a git repository fails closed" "$pj_code|$pj_out" "2|"
else
  printf '  %-4s %s\n' "--" "python3 not on PATH, plumb-project assertions skipped"
fi

# plumb-check-fixes: the Fixes-PR line. The checker never reads policy itself; the caller passes
# the author, the required-authors list and the pull request number from a trusted source.
if command -v python3 >/dev/null 2>&1; then
  cf_dir="$sandbox_root/cf"; mkdir -p "$cf_dir"
  # cfr <args>: sets cf_code (exit status) and cf_err (stderr); stdout is not used.
  cfr() { cf_out=$("$root/bin/plumb-check-fixes" "$@" 2>"$sandbox_root/cf-err"); cf_code=$?; cf_err=$(cat "$sandbox_root/cf-err"); }
  # cfb <body> <pr>: check a body (printf %b escapes) as the required author alice.
  cfb() { printf '%b' "$1" > "$cf_dir/body"; cfr --author alice --required-authors alice --pr "${2:-9}" --body-file "$cf_dir/body"; }

  cfr --author bob --required-authors alice --pr 5 --body-file "$cf_dir/does-not-exist"
  eq "plumb-check-fixes: a non-required author passes without opening the body file" "$cf_code|$cf_err" "0|"
  cfr --author bob --required-authors "" --pr 5 --body-file "$cf_dir/does-not-exist"
  eq "plumb-check-fixes: an empty required list requires nobody" "$cf_code" "0"
  cfr --author "" --required-authors "" --body-file "$cf_dir/does-not-exist"
  eq "plumb-check-fixes: no author and nobody required passes" "$cf_code" "0"
  printf 'Fixes-PR: none\n' > "$cf_dir/body"
  cfr --author ALICE --required-authors " bob , ,Alice" --pr 9 --body-file "$cf_dir/body"
  eq "plumb-check-fixes: the author match is case-insensitive and trims the list" "$cf_code" "0"
  # A CI variable may end in a newline or span lines: the trimmed name must still be required.
  printf 'no fixes line\n' > "$cf_dir/nofixes"
  cfr --author alice --required-authors $'alice\n' --pr 9 --body-file "$cf_dir/nofixes"
  eq "plumb-check-fixes: a trailing newline on the list does not exempt the author" "$cf_code" "1"
  cfr --author alice --required-authors $'bob,\r\n alice\r\n' --pr 9 --body-file "$cf_dir/nofixes"
  eq "plumb-check-fixes: CR/LF around a required name still requires that author" "$cf_code" "1"
  cfr --author $'alice\n' --required-authors alice --pr 9 --body-file "$cf_dir/nofixes"
  eq "plumb-check-fixes: a trailing newline on --author does not exempt the author" "$cf_code" "1"
  cfr --author alice --required-authors alice --pr 9 --body-file "$cf_dir/does-not-exist"
  eq "plumb-check-fixes: a required author with an unreadable body file fails" "$cf_code" "1"
  cfr --author "" --required-authors alice --pr 9 --body-file "$cf_dir/body"
  eq "plumb-check-fixes: an empty author with a non-empty required list fails closed" "$cf_code" "1"
  cfr --author alice --required-authors alice --body-file "$cf_dir/body"
  eq "plumb-check-fixes: a required author without --pr fails" "$cf_code" "1"
  for cf_pr in abc 0 -3 1x "" 1234567890; do
    cfr --author alice --required-authors alice --pr "$cf_pr" --body-file "$cf_dir/body"
    eq "plumb-check-fixes: a required author with --pr [$cf_pr] fails" "$cf_code" "1"
  done

  cfb 'Fixes-PR: none\n';                       eq "plumb-check-fixes: none is ok" "$cf_code" "0"
  cfb 'Fixes-PR:none\n';                        eq "plumb-check-fixes: no space after the colon is ok" "$cf_code" "0"
  cfb 'Fixes-PR: #12\n';                        eq "plumb-check-fixes: one number is ok" "$cf_code" "0"
  cfb 'Fixes-PR: #12, #34\n';                   eq "plumb-check-fixes: a list with spaces is ok" "$cf_code" "0"
  cfb 'Fixes-PR: #12,#34\n';                    eq "plumb-check-fixes: a list without spaces is ok" "$cf_code" "0"
  cfb '## Why\r\ntext\r\nFixes-PR: #12\r\n\r\nmore\r\n'; eq "plumb-check-fixes: CRLF line endings are ok" "$cf_code" "0"
  cfb 'intro\nFixes-PR: none'; eq "plumb-check-fixes: a last line with no newline is ok" "$cf_code" "0"
  cfb '<!-- Fixes-PR: #1 -->\nFixes-PR: none\n'; eq "plumb-check-fixes: a Fixes-PR line inside a comment is not counted" "$cf_code" "0"
  cfb 'a\n<!-- open\nFixes-PR: none\n';         eq "plumb-check-fixes: an unclosed comment is kept as text" "$cf_code" "0"
  cfb 'Fixes-PR: none<!-- note -->\n';          eq "plumb-check-fixes: a trailing comment is removed" "$cf_code" "0"

  # Each failure names its rule and exits 1.
  while IFS='|' read -r cf_body cf_rule; do
    [ -n "$cf_rule" ] || continue
    cfb "$cf_body" 5
    case "$cf_code|$cf_out|$cf_err" in "1||plumb-check-fixes: "*"$cf_rule"*) ok "plumb-check-fixes rejects: $cf_rule" ;;
      *) ng "plumb-check-fixes did not reject [$cf_rule] for [$cf_body]: [$cf_code|$cf_out|$cf_err]" ;; esac
  done <<'FIXES'
no line here\n|no Fixes-PR line
<!-- Fixes-PR: none -->\n|no Fixes-PR line
  Fixes-PR: none\n|no Fixes-PR line
fixes-pr: none\n|no Fixes-PR line
Fixes-PR: none\nFixes-PR: none\n|more than one Fixes-PR line
Fixes-PR: #1\nx\nFixes-PR: #2\n|more than one Fixes-PR line
Fixes-PR:\n|malformed item
Fixes-PR: None\n|malformed item
Fixes-PR: #\n|malformed item
Fixes-PR: #abc\n|malformed item
Fixes-PR: 12\n|malformed item
Fixes-PR: #1234567890\n|malformed item
Fixes-PR: #12,\n|malformed item
Fixes-PR: #12,,#13\n|malformed item
Fixes-PR: none, #3\n|malformed item
Fixes-PR: #1 #2\n|malformed item
Fixes-PR: #12, #12\n|duplicate number
Fixes-PR: #12, #034, #0012\n|duplicate number
Fixes-PR: #5\n|lists this pull request
Fixes-PR: #3, #5\n|lists this pull request
FIXES
  cfb 'Fixes-PR: #secretzzz\n'
  case "$cf_err" in *zzz*) ng "plumb-check-fixes echoed the body" ;; *) ok "plumb-check-fixes never echoes the body in a message" ;; esac

  cfr; eq "plumb-check-fixes with no arguments is a usage error" "$cf_code" "2"
  cfr --author alice --required-authors alice --pr 5 --bogus; eq "plumb-check-fixes rejects an unknown option" "$cf_code" "2"
  cfr --author --required-authors alice; eq "plumb-check-fixes treats a flag as a missing value" "$cf_code" "2"
  cfr --author alice --required-authors alice --pr 5; eq "plumb-check-fixes: a required author without --body-file is a usage error" "$cf_code" "2"
  cf_out=$("$root/bin/plumb-check-fixes" --help 2>/dev/null); cf_code=$?
  case "$cf_code|$cf_out" in "0|usage: plumb-check-fixes"*) ok "plumb-check-fixes --help prints usage and exits 0" ;;
    *) ng "plumb-check-fixes --help: [$cf_code|$cf_out]" ;; esac

  # Stress: a 5 MB body must be answered in under 2 seconds whatever its shape (linear time, no
  # backtracking). Measured in milliseconds around the call.
  cf_stress() { # <label> <expected exit> <python expression building the body>
    python3 -c "import sys; sys.stdout.write($3)" > "$cf_dir/stress"
    # Time the call inside one Python process: BSD date (stock macOS) has no %N, and monotonic readings
    # from two processes are not comparable on every platform (macOS before Python 3.10).
    read -r cf_code cf_ms < <(python3 -c 'import subprocess, sys, time
t = time.monotonic()
r = subprocess.run(sys.argv[1:], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(r.returncode, int((time.monotonic() - t) * 1000))' \
      "$root/bin/plumb-check-fixes" --author alice --required-authors alice --pr 5 --body-file "$cf_dir/stress")
    eq "plumb-check-fixes 5 MB $1: exit status" "$cf_code" "$2"
    [ "$cf_ms" -lt 2000 ] && ok "plumb-check-fixes 5 MB $1 took ${cf_ms} ms (< 2000)" || ng "plumb-check-fixes 5 MB $1 took ${cf_ms} ms (limit 2000)"
  }
  # PLUMB_SELFTEST_QUICK (set by plumb-doctor) skips the slow suites, visibly; the full selftest
  # (release gate, contributors) always runs them.
  if [ -n "${PLUMB_SELFTEST_QUICK:-}" ]; then
    printf '  %-4s %s\n' "--" "plumb-check-fixes 5 MB stress cases skipped: quick mode (run scripts/selftest.sh for them)"
  else
    cf_stress "Fixes-PR line of repeated numbers" 1 '"Fixes-PR: " + "#1, " * (5 * 1024 * 1024 // 4)'
    cf_stress "line without a newline" 1 '"x" * (5 * 1024 * 1024)'
    cf_stress "Fixes-PR line of distinct numbers" 0 '"Fixes-PR: " + ", ".join("#%d" % i for i in range(10, 700000))[:5 * 1024 * 1024].rsplit(",", 1)[0] + "\n"'
    cf_stress "unclosed comments" 1 '"<!-- " * (5 * 1024 * 1024 // 5)'
    cf_stress "closed comments" 1 '"<!-- x -->" * (5 * 1024 * 1024 // 10)'
    cf_stress "many Fixes-PR lines" 1 '"Fixes-PR: none\n" * (5 * 1024 * 1024 // 15)'
    cf_stress "carriage returns" 1 '"\r" * (5 * 1024 * 1024)'
  fi
else
  printf '  %-4s %s\n' "--" "python3 not on PATH, plumb-check-fixes assertions skipped"
fi

# Integration: the base-commit wiring of docs/project-contract.md, run as a small shell function in a
# scratch repository. The base commit carries the policy; the head commit (the proposed branch) may
# carry anything, and is never read. The job must fail when the base contract is invalid or the
# parser is unavailable, require the author the base lists even when the head drops them, and
# opt out when the base has no contract.
if command -v python3 >/dev/null 2>&1 && command -v git >/dev/null 2>&1; then
  wr_repo="$sandbox_root/wr-repo"; mkdir -p "$wr_repo/.plumb"; git -C "$wr_repo" init -q
  wr_git() { git -C "$wr_repo" -c user.name=selftest -c user.email=selftest@users.noreply.github.com -c commit.gpgsign=false "$@"; }
  wr_commit() { # <message> <contract lines...>; no lines removes the contract. Prints the new commit's SHA.
    local msg=$1; shift
    if [ "$#" -gt 0 ]; then printf '%s\n' "$@" > "$wr_repo/.plumb/project.toml"; else rm -f "$wr_repo/.plumb/project.toml"; fi
    printf '%s\n' "$msg" > "$wr_repo/change.txt"
    wr_git add -A && wr_git commit -q --allow-empty -m "$msg" && wr_git rev-parse HEAD
  }
  # wiring <base sha> <author> <body file> [env...]: the documented steps. The policy step runs with
  # `set -euo pipefail` inside a checkout of the base SHA, like the workflow's run script.
  wr_n=0
  wiring() {
    local base=$1 author=$2 body=$3; shift 3
    wr_n=$((wr_n + 1)); local dir="$sandbox_root/wr-base-$wr_n"
    wr_git worktree add -q --detach "$dir" "$base" >/dev/null 2>&1 || return 99
    (
      set -euo pipefail
      cd "$dir"
      authors=$(env "$@" "$root/bin/plumb-project" --enforce rework.required_authors)
      authors=$(printf '%s' "$authors" | paste -sd, -)
      env "$@" "$root/bin/plumb-check-fixes" --author "$author" --required-authors "$authors" --pr 9 --body-file "$body"
    ) 2>"$sandbox_root/wr-err"
  }
  grep -qF '"$GITHUB_WORKSPACE/plumb/bin/plumb-project" --enforce rework.required_authors' "$root/docs/project-contract.md" \
    && ok "the docs show the policy step this fixture runs" || ng "docs/project-contract.md no longer shows the policy step the integration fixture runs"

  wr_block="$sandbox_root/wr-block"; mkdir -p "$wr_block"
  printf 'raise ImportError("blocked for the selftest")\n' > "$wr_block/tomllib.py"
  wr_good_body="$sandbox_root/wr-good"; printf 'Why\nFixes-PR: none\n' > "$wr_good_body"
  wr_bad_body="$sandbox_root/wr-bad"; printf 'Why\nno line here\n' > "$wr_bad_body"

  if python3 -c 'import tomllib' >/dev/null 2>&1; then
    wr_bad_base=$(wr_commit "base: invalid contract" 'schema = 2' '[rework]' 'required_authors = ["alice"]')
    wr_head=$(wr_commit "head: valid contract without the author" 'schema = 1' '[rework]' 'required_authors = []')
    eq "fixture: the proposed head really drops the author" \
      "$(git -C "$wr_repo" show "$wr_head:.plumb/project.toml" | grep -c 'required_authors = \[\]')" "1"
    wiring "$wr_bad_base" alice "$wr_good_body"; wr_code=$?
    eq "base-commit wiring: an invalid base contract fails the job (head ignored)" "$wr_code" "2"
    wiring "$wr_bad_base" bob "$wr_good_body"; wr_code=$?
    eq "base-commit wiring: an invalid base contract fails the job for any author" "$wr_code" "2"

    wr_ok_base=$(wr_commit "base: valid contract listing alice" 'schema = 1' '[rework]' 'required_authors = ["Alice"]')
    wr_head=$(wr_commit "head: the branch removes alice from the policy" 'schema = 1' '[rework]' 'required_authors = []')
    wiring "$wr_ok_base" alice "$wr_bad_body"; wr_code=$?
    eq "base-commit wiring: the base's author is required, so a missing line fails (the head's weakened contract is not read)" "$wr_code" "1"
    wiring "$wr_ok_base" alice "$wr_good_body"; wr_code=$?
    eq "base-commit wiring: the base's author with a Fixes-PR line passes" "$wr_code" "0"
    wiring "$wr_ok_base" bob "$wr_bad_body"; wr_code=$?
    eq "base-commit wiring: an author the base does not list passes without the line" "$wr_code" "0"
    wr_head_policy=$(cd "$wr_repo" && wr_git checkout -q "$wr_head" && "$root/bin/plumb-project" rework.required_authors)
    eq "fixture: reading the policy from the head would have required nobody" "$wr_head_policy" ""
    wiring "$wr_ok_base" alice "$wr_good_body" PYTHONPATH="$wr_block"; wr_code=$?
    eq "base-commit wiring: an unavailable parser fails the job" "$wr_code" "3"
  else
    printf '  %-4s %s\n' "--" "base-commit wiring cases that parse are skipped: this python3 has no tomllib"
  fi
  wr_none_base=$(wr_commit "base: no contract")
  wiring "$wr_none_base" alice "$wr_bad_body"; wr_code=$?
  eq "base-commit wiring: a base without a contract opts out" "$wr_code" "0"
else
  printf '  %-4s %s\n' "--" "python3 or git not on PATH, base-commit wiring fixture skipped"
fi

# doctor: a role holding a command line needs only its first word on PATH, and a fresh HOME that
# has never run a Claude session (no ~/.claude/projects/) is "not yet", not NG.
fresh_home="$sandbox_root/fresh-home"; mkdir -p "$fresh_home"
role_cfg="$sandbox_root/role-config"
printf 'role.judge = git status   # a command line\n' > "$role_cfg"
out=$(HOME="$fresh_home" PATH="$sandbox:/usr/bin:/bin:/usr/sbin:/sbin" PLUMB_RUNTIME=claude \
      PLUMB_IN_SELFTEST=1 PLUMB_CONFIG="$role_cfg" bash "$root/scripts/doctor.sh" "$root" 2>&1)
eq "NG count from doctor on a fresh HOME with a multi-word role" \
  "$(printf '%s\n' "$out" | grep -c '^  NG ' || true)" "0"
printf '%s\n' "$out" | grep -q '^  ok   role.judge = git status$' \
  && ok "doctor checks only the first word of a role command" || ng "doctor role line: [$out]"
printf '%s\n' "$out" | grep -q '^  --   ~/.claude/projects/ not created yet' \
  && ok "doctor reports a missing projects dir as not yet" || ng "doctor projects line: [$out]"
printf 'role.judge = plumb-no-such-command exec\n' > "$role_cfg"
out=$(HOME="$fresh_home" PATH="$sandbox:/usr/bin:/bin:/usr/sbin:/sbin" PLUMB_RUNTIME=claude \
      PLUMB_IN_SELFTEST=1 PLUMB_CONFIG="$role_cfg" bash "$root/scripts/doctor.sh" "$root" 2>&1)
printf '%s\n' "$out" | grep -q '^  NG   role.judge = plumb-no-such-command exec is configured but plumb-no-such-command is not on PATH$' \
  && ok "doctor names the missing first word of a role command" || ng "doctor missing role line: [$out]"
# doctor: a codex role also has to be logged in; only the exit status of `codex login status` counts.
for login in in out; do
  mkdir -p "$sandbox_root/codex-$login"
  { printf '#!/bin/sh\n'
    printf '[ "$1 $2" = "login status" ] || exit 2\n'
    printf 'echo "Logged in as someone@example.com"\n'
    [ "$login" = in ] && printf 'exit 0\n' || printf 'exit 1\n'; } > "$sandbox_root/codex-$login/codex"
  chmod +x "$sandbox_root/codex-$login/codex"
done
printf 'role.judge = codex exec --sandbox read-only\n' > "$role_cfg"
out=$(HOME="$fresh_home" PATH="$sandbox_root/codex-in:$sandbox:/usr/bin:/bin:/usr/sbin:/sbin" PLUMB_RUNTIME=claude \
      PLUMB_IN_SELFTEST=1 PLUMB_CONFIG="$role_cfg" bash "$root/scripts/doctor.sh" "$root" 2>&1)
printf '%s\n' "$out" | grep -q '^  ok   role.judge = codex exec --sandbox read-only (logged in)$' \
  && ok "doctor marks a logged-in codex judge ok" || ng "doctor codex logged-in line: [$out]"
printf '%s\n' "$out" | grep -q 'someone@example.com' \
  && ng "doctor printed what codex login status says" || ok "doctor keeps codex login status output out"
out=$(HOME="$fresh_home" PATH="$sandbox_root/codex-out:$sandbox:/usr/bin:/bin:/usr/sbin:/sbin" PLUMB_RUNTIME=claude \
      PLUMB_IN_SELFTEST=1 PLUMB_CONFIG="$role_cfg" bash "$root/scripts/doctor.sh" "$root" 2>&1); code=$?
printf '%s\n' "$out" | grep -q '^  NG   role.judge = codex exec --sandbox read-only: codex is not logged in (run: codex login --device-auth)$' \
  && ok "doctor marks a logged-out codex judge NG" || ng "doctor codex logged-out line: [$out]"
eq "doctor exits 1 for a logged-out codex judge" "$code" "1"

# doctor: rex as the pane driver also has to have an answering server; only the exit status of
# `rex whoami --json` counts. A fake rex stands in, and the real one is never called.
for server in up down; do
  mkdir -p "$sandbox_root/rex-$server"
  { printf '#!/bin/sh\n'
    printf 'echo "$*" >> "%s"\n' "$sandbox_root/rex-$server/calls"
    printf '[ "$1 $2" = "whoami --json" ] || exit 2\n'
    printf 'echo "rex-whoami-stdout"\n'
    printf 'echo "rex-whoami-stderr" >&2\n'
    [ "$server" = up ] && printf 'exit 0\n' || printf 'exit 1\n'; } > "$sandbox_root/rex-$server/rex"
  chmod +x "$sandbox_root/rex-$server/rex"
done
# rexdr <up|down> <env arguments...>: doctor with that fake rex first on PATH; sets rx_out and rx_code.
rexdr() {
  local server=$1; shift
  : > "$sandbox_root/rex-$server/calls"
  rx_out=$(env "$@" HOME="$fresh_home" PATH="$sandbox_root/rex-$server:$sandbox:/usr/bin:/bin:/usr/sbin:/sbin" PLUMB_RUNTIME=claude \
    PLUMB_IN_SELFTEST=1 PLUMB_CONFIG="$role_cfg" bash "$root/scripts/doctor.sh" "$root" 2>&1); rx_code=$?
}
rx_has() { printf '%s\n' "$rx_out" | grep -qxF -- "$1"; }
printf 'pane.driver = rex\n' > "$role_cfg"
rexdr up X=1
rx_has '  ok   pane.driver = rex (server answers)' \
  && ok "doctor marks an answering rex pane driver ok" || ng "doctor rex up line: [$rx_out]"
eq "doctor asks the rex pane driver whoami --json once" "$(cat "$sandbox_root/rex-up/calls")" "whoami --json"
printf '%s\n' "$rx_out" | grep -q 'rex-whoami-' \
  && ng "doctor printed what rex whoami says: [$rx_out]" || ok "doctor keeps rex whoami output out"
rexdr down X=1
rx_has '  NG   pane.driver = rex: the rex server does not answer (rex whoami failed)' \
  && ok "doctor marks a silent rex server NG" || ng "doctor rex down line: [$rx_out]"
eq "doctor exits 1 when the rex server does not answer" "$rx_code" "1"
printf '%s\n' "$rx_out" | grep -q 'rex-whoami-' \
  && ng "doctor printed what a failing rex whoami says: [$rx_out]" || ok "doctor keeps a failing rex whoami output out"
printf 'role.bulk = rex run\n' > "$role_cfg"
rexdr down X=1
rx_has '  ok   role.bulk = rex run' \
  && ok "doctor asks no rex server for a role command" || ng "doctor rex role line: [$rx_out]"
eq "doctor runs no rex for a role command" "$(cat "$sandbox_root/rex-down/calls")" ""

# doctor: the pane route line says whether the managed-session variable is set where doctor runs.
rx_route='  ok   pane.route.types = implementer (Agent calls to these types are refused while $PLUMB_TEST_PANE_SESSION is set, given pane.driver and role.implementer)'
printf '%s\n' 'pane.driver = rex' 'role.implementer = claude' 'pane.route.types = implementer' \
  'pane.session.env = PLUMB_TEST_PANE_SESSION' > "$role_cfg"
rexdr up -u PLUMB_LANE PLUMB_TEST_PANE_SESSION=block-1
rx_has "$rx_route — set in this shell, so Agent calls here start as lanes" \
  && ok "doctor says the pane session variable is set here" || ng "doctor pane route set line: [$rx_out]"
rexdr up -u PLUMB_LANE -u PLUMB_TEST_PANE_SESSION
rx_has "$rx_route — not set in this shell, so Agent calls here run as subagents" \
  && ok "doctor says the pane session variable is not set here" || ng "doctor pane route unset line: [$rx_out]"
rexdr up PLUMB_LANE=1 PLUMB_TEST_PANE_SESSION=block-1
rx_has "$rx_route — this shell is a lane (\$PLUMB_LANE is set), so its Agent calls run as subagents" \
  && ok "doctor says a lane's Agent calls stay subagents" || ng "doctor pane route lane line: [$rx_out]"
printf '%s\n' 'pane.driver = rex' 'pane.route.types = implementer' 'pane.session.env = PLUMB_TEST_PANE_SESSION' > "$role_cfg"
rexdr up -u PLUMB_LANE PLUMB_TEST_PANE_SESSION=block-1
rx_has "$rx_route — set in this shell, but pane.driver or role.implementer is unset, so Agent calls here run as subagents" \
  && ok "doctor says the route needs role.implementer too" || ng "doctor pane route no implementer line: [$rx_out]"
printf '%s\n' 'pane.route.types = implementer' 'pane.session.env = 1-not-a-name' > "$role_cfg"
rexdr up X=1
rx_has '  NG   pane.session.env = 1-not-a-name is not an environment variable name (letters, digits and _, not starting with a digit)' \
  && ok "doctor marks an invalid pane session variable name NG" || ng "doctor pane route bad name line: [$rx_out]"
eq "doctor exits 1 for an invalid pane session variable name" "$rx_code" "1"

# doctor: the contract block. Absent, partial, full, invalid, a command that does not resolve, and a
# Python without tomllib (blocked with a shadowing tomllib.py on PYTHONPATH, no product flag).
if command -v python3 >/dev/null 2>&1; then
  dr_repo="$sandbox_root/dr-repo"; mkdir -p "$dr_repo/.plumb" "$dr_repo/tools"
  git -C "$dr_repo" init -q
  printf '#!/bin/sh\nexit 0\n' > "$dr_repo/tools/ver.sh"; chmod +x "$dr_repo/tools/ver.sh"
  printf '#!/bin/sh\nexit 0\n' > "$dr_repo/tools/not-exec.sh"
  dr_block="$sandbox_root/dr-block"; mkdir -p "$dr_block"
  printf 'raise ImportError("blocked for the selftest")\n' > "$dr_block/tomllib.py"
  # dr <extra env assignments...>: doctor inside dr_repo; sets dr_out and dr_code.
  dr() {
    dr_out=$(cd "$dr_repo" && env "$@" HOME="$fresh_home" PATH="$sandbox:/usr/bin:/bin:/usr/sbin:/sbin" PLUMB_RUNTIME=claude \
      PLUMB_IN_SELFTEST=1 PLUMB_CONFIG=/nonexistent bash "$root/scripts/doctor.sh" "$root" 2>&1); dr_code=$?
  }
  drw() { printf '%s\n' "$@" > "$dr_repo/.plumb/project.toml"; }
  dr_ng() { printf '%s\n' "$dr_out" | grep -c '^  NG ' || true; }
  dr_has() { printf '%s\n' "$dr_out" | grep -qxF -- "$1"; }

  rm -f "$dr_repo/.plumb/project.toml"
  dr X=1
  dr_has '  --   contract: none' && ok "doctor says contract: none when there is no file" || ng "doctor contract none line: [$dr_out]"
  eq "doctor with no contract has no NG" "$(dr_ng)" "0"

  if python3 -c 'import tomllib' >/dev/null 2>&1; then
    drw 'schema = 1' '[rework]' 'required_authors = ["alice"]' '[verify]' 'lookup = "git status"'
    dr X=1
    dr_has '  ok   rework.required_authors' && ok "doctor marks a set contract key ok" || ng "doctor set key line: [$dr_out]"
    dr_has '  --   rework.lookahead_days' && ok "doctor marks an unset contract key --" || ng "doctor unset key line: [$dr_out]"
    dr_has '  ok   verify.lookup' && ok "doctor marks a resolving verify command ok" || ng "doctor verify.lookup line: [$dr_out]"
    dr_has '  --   verify.up' && ok "doctor marks an unset verify command --" || ng "doctor verify.up line: [$dr_out]"
    eq "doctor with a partial contract has no NG" "$(dr_ng)|$dr_code" "0|0"

    drw 'schema = 1' '[repo]' 'base_branch = "develop"' \
        '[rework]' 'required_authors = ["alice"]' 'lookahead_days = 7' \
        '[ledger]' 'classify = [ { glob = "a/**", class = "a" } ]' 'timezone = "Asia/Tokyo"' \
        '[verify]' 'lookup = "git status"' 'up = "tools/ver.sh --up"' 'down = "git"' 'scenarios = "docs/x"' \
        '[failure]' 'extra_codes = [ { code = "P01", mechanism = "m" } ]'
    dr X=1
    dr_full=0
    for dr_key in repo.base_branch rework.required_authors rework.lookahead_days ledger.classify ledger.timezone \
                  verify.lookup verify.up verify.down verify.scenarios failure.extra_codes; do
      dr_has "  ok   $dr_key" || { dr_full=1; ng "doctor full contract: no ok line for $dr_key"; }
    done
    [ "$dr_full" = 0 ] && ok "doctor lists every schema key as ok for a full contract"
    eq "doctor with a full contract has no NG" "$(dr_ng)|$dr_code" "0|0"

    drw 'schema = 1' '[rework]' 'required_authors = ["alice"]' 'lookahead_days = 0'
    dr X=1
    printf '%s\n' "$dr_out" | grep -q '^  NG   rework.lookahead_days: expected an integer >= 1$' \
      && ok "doctor names the invalid key and reason" || ng "doctor invalid line: [$dr_out]"
    eq "doctor with an invalid contract reports one NG and exits 1" "$(dr_ng)|$dr_code" "1|1"
    printf '%s\n' "$dr_out" | grep -q '^  ok   rework.required_authors' \
      && ng "doctor kept listing keys of an invalid contract" || ok "doctor stops listing keys once the contract is invalid"
    drw 'schema = 1' 'oops = "unterminated'
    dr X=1
    printf '%s\n' "$dr_out" | grep -q '^  NG   .plumb/project.toml: TOML syntax error at line 2$' \
      && ok "doctor reports a TOML syntax error with its line" || ng "doctor syntax error line: [$dr_out]"

    drw 'schema = 1' '[verify]' 'lookup = "plumb-no-such-command run"' 'up = "tools/not-exec.sh"' 'down = "tools/missing.sh"' 'scenarios = "docs/x"'
    dr X=1
    for dr_key in lookup up down; do
      printf '%s\n' "$dr_out" | grep -q "^  NG   verify.$dr_key: .* does not resolve" \
        && ok "doctor flags verify.$dr_key whose command does not resolve" || ng "doctor verify.$dr_key line: [$dr_out]"
    done
    dr_has '  ok   verify.scenarios' && ok "doctor does not command-check verify.scenarios" || ng "doctor verify.scenarios line: [$dr_out]"
    eq "doctor counts each unresolved verify command" "$(dr_ng)|$dr_code" "3|1"

    drw 'schema = 1' '[rework]' 'required_authors = ["alice"]'
    dr PYTHONPATH="$dr_block"
    dr_has '  --   contract: skipped, Python 3.11+ (tomllib) is unavailable' \
      && ok "doctor skips the contract block without tomllib" || ng "doctor unavailable line: [$dr_out]"
    eq "doctor without tomllib has no NG" "$(dr_ng)|$dr_code" "0|0"
  else
    printf '  %-4s %s\n' "--" "doctor contract cases that parse are skipped: this python3 has no tomllib"
  fi

  dr_outside="$sandbox_root/dr-outside"; mkdir -p "$dr_outside"
  dr_out=$(cd "$dr_outside" && GIT_CEILING_DIRECTORIES="$sandbox_root" HOME="$fresh_home" PATH="$sandbox:/usr/bin:/bin:/usr/sbin:/sbin" \
    PLUMB_RUNTIME=claude PLUMB_IN_SELFTEST=1 PLUMB_CONFIG=/nonexistent bash "$root/scripts/doctor.sh" "$root" 2>&1)
  printf '%s\n' "$dr_out" | grep -q '^  --   contract: cannot check' \
    && ok "doctor outside a git repository cannot check the contract (not NG)" || ng "doctor outside a repository: contract line missing"
fi

# prompt-weight: a synthetic home with one enabled and one disabled plugin. Never the real one.
if command -v python3 >/dev/null 2>&1; then
  pw_home="$sandbox_root/pw-home"
  pw_plugin="$pw_home/.claude/plugins/cache/mk/on/1.0.0"
  mkdir -p "$pw_home/.claude/plugins" "$pw_plugin/skills/one" "$pw_plugin/hooks" "$pw_home/.claude/skills/mine" "$sandbox_root/pw-project"
  printf '# rules\nkeep it short\n' > "$pw_home/.claude/CLAUDE.md"
  printf -- '---\nname: one\ndescription: the one skill\n---\nbody that must not count\n' > "$pw_plugin/skills/one/SKILL.md"
  printf '{"hooks":{"SessionStart":[{"hooks":[{"type":"command","command":"echo must-not-run > %s/hook-ran"}]}]}}\n' "$sandbox_root" > "$pw_plugin/hooks/hooks.json"
  printf -- '---\nname: mine\ndescription: a user skill\n---\n' > "$pw_home/.claude/skills/mine/SKILL.md"
  printf '{"enabledPlugins":{"on@mk":true,"off@mk":false},"hooks":{"SessionStart":[{"hooks":[{"type":"command","command":"echo must-not-run-either"}]}]}}\n' > "$pw_home/.claude/settings.json"
  printf '{"version":1,"plugins":{"on@mk":[{"installPath":"%s"}],"off@mk":[{"installPath":"%s"}]}}\n' "$pw_plugin" "$pw_plugin" > "$pw_home/.claude/plugins/installed_plugins.json"
  mkdir -p "$sandbox_root/pw-project/.claude/skills/local-one"
  printf -- '---\nname: local-one\ndescription: a project skill\n---\nproject body must not count\n' > "$sandbox_root/pw-project/.claude/skills/local-one/SKILL.md"
  printf '{"hooks":{"SessionStart":[{"hooks":[{"type":"command","command":"echo project-hook-must-not-run"}]}]}}\n' > "$sandbox_root/pw-project/.claude/settings.json"
  pw_text=$("$root/bin/plumb-prompt-weight" --home "$pw_home" --project "$sandbox_root/pw-project")
  pw_code=$?
  pw_json=$("$root/bin/plumb-prompt-weight" --home "$pw_home" --project "$sandbox_root/pw-project" --json)
  pw_check=$(python3 -c 'import json, sys
r = json.loads(sys.argv[1]); text = sys.argv[2]
names = [row["component"] for row in r["rows"]]
on = next(row for row in r["rows"] if row["component"] == "plugin on@mk")
ok = ("plugin off@mk" not in names
      and on["bytes"] == len("the one skill\n") and "1 session-start hook(s); not executed" in on["note"]
      and "must not count" not in text and "the one skill" not in text
      and next(row for row in r["rows"] if row["component"] == "project skills (listing)")["bytes"] == len("a project skill\n")
      and any(row["component"] == "session-start hooks (project settings)" for row in r["rows"])
      and "must not count" not in text
      and r["total"]["bytes"] == sum(row["bytes"] for row in r["rows"])
      and "not executed" in text and text.rstrip().endswith("not visible here"))
print("ok" if ok else "wrong")' "$pw_json" "$pw_text")
  eq "prompt-weight exits 0 on a synthetic home" "$pw_code" "0"
  eq "prompt-weight lists enabled plugins and project skills, counts descriptions not bodies, and never prints contents" "$pw_check" "ok"
  [ -e "$sandbox_root/hook-ran" ] && ng "prompt-weight executed a session-start hook" || ok "prompt-weight never executes a hook"
  # The session card row: computed by importing the plugin's builder, never by running its hook command.
  pw_card_home="$sandbox_root/pw-card-home"
  pw_card_plugin="$pw_card_home/.claude/plugins/cache/mk/plumb/1.0.0"
  mkdir -p "$pw_card_home/.claude/plugins" "$pw_card_plugin/scripts" "$pw_card_plugin/hooks" "$pw_card_plugin/.claude-plugin" "$pw_card_plugin/docs"
  cp "$root/scripts/session-card.py" "$root/scripts/agent-route.py" "$root/scripts/plumb-config.sh" "$pw_card_plugin/scripts/"
  cp "$root/.claude-plugin/plugin.json" "$pw_card_plugin/.claude-plugin/"
  printf '{"hooks":{"SessionStart":[{"hooks":[{"type":"command","command":"python3 ${CLAUDE_PLUGIN_ROOT}/scripts/session-card.py > %s/card-hook-ran"}]}]}}\n' "$sandbox_root" > "$pw_card_plugin/hooks/hooks.json"
  pw_other_plugin="$pw_card_home/.claude/plugins/cache/mk/other/1.0.0"
  printf '{"enabledPlugins":{"plumb@mk":true,"other@mk":true}}\n' > "$pw_card_home/.claude/settings.json"
  printf '{"version":1,"plugins":{"plumb@mk":[{"installPath":"%s"}],"other@mk":[{"installPath":"%s"}]}}\n' "$pw_card_plugin" "$pw_other_plugin" > "$pw_card_home/.claude/plugins/installed_plugins.json"
  # A plugin that is not plumb and ships its own session-card.py: never imported.
  mkdir -p "$pw_other_plugin/scripts" "$pw_other_plugin/hooks"
  printf 'open("%s/other-card-imported", "w").close()\n' "$sandbox_root" > "$pw_other_plugin/scripts/session-card.py"
  cp "$pw_card_plugin/hooks/hooks.json" "$pw_other_plugin/hooks/hooks.json"
  mkdir -p "$pw_card_home/.claude/plumb"
  printf 'role.judge = judge-cli\n' > "$pw_card_home/.claude/plumb/config"
  pw_card_want=$(env -u PLUMB_SESSION_CARD PLUMB_CONFIG="$pw_card_home/.claude/plumb/config" python3 "$pw_card_plugin/scripts/session-card.py" --text | wc -c | tr -d ' ')
  pw_card_got=$(env -u PLUMB_CONFIG -u PLUMB_SESSION_CARD "$root/bin/plumb-prompt-weight" --home "$pw_card_home" --project "$sandbox_root/pw-project" --json \
    | python3 -c 'import json, sys
rows = {r["component"]: r for r in json.load(sys.stdin)["rows"]}
r = rows.get("session card (plumb)")
print(r["bytes"] if r and "computed" in r["note"] else "missing")')
  eq "prompt-weight counts the session card's bytes, computed from the plugin's builder" "$pw_card_got" "$pw_card_want"
  [ -e "$sandbox_root/other-card-imported" ] && ng "prompt-weight imported another plugin's session-card.py" || ok "prompt-weight computes the card for the plumb plugin only"
  [ -e "$sandbox_root/card-hook-ran" ] && ng "prompt-weight ran the session card hook command" || ok "prompt-weight computes the session card without running its hook"
  empty_home="$sandbox_root/pw-empty"; mkdir -p "$empty_home"
  "$root/bin/plumb-prompt-weight" --home "$empty_home" --project "$empty_home" >/dev/null 2>&1
  eq "prompt-weight exits 0 on an empty home" "$?" "0"
else
  printf '  %-4s %s\n' "--" "python3 not on PATH, prompt-weight assertions skipped"
fi

# statusline-cost: stdin JSON in, one segment out. Config through PLUMB_CONFIG only.
if command -v python3 >/dev/null 2>&1; then
  sl_cfg="$sandbox_root/sl-config"; : > "$sl_cfg"
  eq "statusline-cost prints the dollar figure" "$(printf '{"cost":{"total_cost_usd":1.5}}' | PLUMB_CONFIG=$sl_cfg "$root/bin/plumb-statusline-cost")" $'\033[1;37m$1.50\033[0m'
  printf 'cost.jpy_per_usd = 150\n' > "$sl_cfg"
  eq "statusline-cost adds yen when the rate is configured" "$(printf '{"cost":{"total_cost_usd":1.5}}' | PLUMB_CONFIG=$sl_cfg "$root/bin/plumb-statusline-cost")" $'\033[1;37m$1.50\033[0m \033[1;37m¥225\033[0m'
  printf 'cost.session_budget_usd = 30\n' > "$sl_cfg"
  sl_under=$(printf '{"cost":{"total_cost_usd":1.5}}' | PLUMB_CONFIG=$sl_cfg "$root/bin/plumb-statusline-cost")
  case "$sl_under" in *$'\033[1;37m'*'5%'*) ok "statusline-cost paints the under-50 band white";; *) ng "statusline-cost under-band colour wrong: [$sl_under]";; esac
  printf 'cost.session_budget_usd = 2\n' > "$sl_cfg"
  sl_out=$(printf '{"cost":{"total_cost_usd":1.5}}' | PLUMB_CONFIG=$sl_cfg "$root/bin/plumb-statusline-cost")
  case "$sl_out" in *'75%'*) ok "statusline-cost shows the budget percentage";; *) ng "statusline-cost budget percentage missing: [$sl_out]";; esac
  case "$sl_out" in *$'\033[33m'*) ok "statusline-cost colours the 50-79 band yellow";; *) ng "statusline-cost band colour missing: [$sl_out]";; esac
  sl_over=$(printf '{"cost":{"total_cost_usd":2.5}}' | PLUMB_CONFIG=$sl_cfg "$root/bin/plumb-statusline-cost")
  case "$sl_over" in *$'\033[1;31m'*'125%'*) ok "statusline-cost turns bold red at 100 percent";; *) ng "statusline-cost over-budget colour wrong: [$sl_over]";; esac
  sl_none=$(printf '{}' | PLUMB_CONFIG=$sl_cfg "$root/bin/plumb-statusline-cost"); sl_none_code=$?
  eq "statusline-cost prints nothing without a cost field" "$sl_none|$sl_none_code" "|0"
else
  printf '  %-4s %s\n' "--" "python3 not on PATH, statusline-cost assertions skipped"
fi

python3 -B "$root/scripts/test-cockpit.py" \
  && ok "cockpit routing, briefs, guards and event replay" \
  || ng "cockpit routing, briefs, guards and event replay"

if command -v python3 >/dev/null 2>&1; then
  python3 -B "$root/scripts/test-efficiency.py" \
    && ok "runtime usage and quality/cost gate regression suite" \
    || ng "runtime usage and quality/cost gate regression suite"
else
  printf '  %-4s %s\n' "--" "efficiency regression suite skipped: python3 unavailable"
fi

if [ -n "${PLUMB_SELFTEST_QUICK:-}" ]; then
  printf '  %-4s %s\n' "--" "work ledger, cost-per-task, ledger-views, failure-record and bootstrap suites skipped: quick mode (run scripts/selftest.sh for them)"
elif command -v python3 >/dev/null 2>&1; then
  suite "work ledger: landed changes (merge, squash, rebase, pagination, shallow clone) and the rework rate" "work ledger: landed changes and the rework rate (run scripts/test-ledger-changes.py)" python3 -B "$root/scripts/test-ledger-changes.py"
  suite "cost per task: capture, identity, price, export, task assignment, report, hook latency, sweep (Codex rollouts, OpenCode)" "cost per task (run scripts/test-ledger-cost.py)" python3 -B "$root/scripts/test-ledger-cost.py"
  suite "ledger views: remote_session, session attribution, active time, tables (escaping, determinism, writes only under --out)" "ledger views (run scripts/test-ledger-views.py)" python3 -B "$root/scripts/test-ledger-views.py"
  suite "run view: link rules (no number read from prose), checks, done by fact, since, late, events order, unknown headers, no-remote, unreachable forge, determinism" "run view (run scripts/test-run-view.py)" python3 -B "$root/scripts/test-run-view.py"
  suite "stalled: last real commit (a base merge is not work), verified head (stale SHA, HTML comment), idle threshold, ready_at, unpromoted (ancestor, unknown), unreachable forge" "stalled (run scripts/test-stalled.py)" python3 -B "$root/scripts/test-stalled.py"
  suite "pane: agent state of a Rex block (background records, kind), wait (settle, precedence, --fresh, --for, rex failures, rex missing), status" "pane (run scripts/test-pane.py)" python3 -B "$root/scripts/test-pane.py"
  suite "project contract: repo.production_branches (valid, absent, wrong type, empty element, empty list)" "project contract production branches (run scripts/test-project-contract.py)" python3 -B "$root/scripts/test-project-contract.py"
  suite "enforcement table: columns, mechanisms, paths and headings, harness rules, hooks, prose rows, duplicates, counts" "enforcement table (run scripts/test-enforcement.py)" python3 -B "$root/scripts/test-enforcement.py"
  suite "Codex agent files: source line, stale, unmapped, missing source, --update" "Codex agent staleness check (run scripts/test-codex-agents-check.py)" python3 -B "$root/scripts/test-codex-agents-check.py"
  suite "decision log: run boundary row, audit of commits, pull requests and files (resolved, missing, unchecked), scope after the last start" "decision log audit (run scripts/test-decision-log.py)" python3 -B "$root/scripts/test-decision-log.py"
  suite "upstream diff: recorded commit in NOTICE, grouped changes, unrecorded names, unreachable forge" "upstream diff (run scripts/test-upstream-diff.py)" python3 -B "$root/scripts/test-upstream-diff.py"
  suite "pull request tools: body checks (length, headings, long blocks, empty sections), state as one word and exit code, unknown is pending" "pull request tools (run scripts/test-pr-tools.py)" python3 -B "$root/scripts/test-pr-tools.py"
  suite "failure records: created in the period, blocks in bodies and comments, problems kept, findings" "failure records (run scripts/test-ledger-failures.py)" python3 -B "$root/scripts/test-ledger-failures.py"
  suite "cloud bootstrap: managed config block (create, replace, idempotent, block wins), install/judge/store checks, exit codes" "cloud bootstrap (run scripts/test-bootstrap.py)" python3 -B "$root/scripts/test-bootstrap.py"
  suite "agent routing hook: Explore without a model gets role.explorer.model, a listed worker type gets the rules line; only the pane route refuses a call, for a listed type" "agent routing hook (run scripts/test-agent-route.py)" python3 -B "$root/scripts/test-agent-route.py"
  suite "session card: empty and full config, both off switches, marker equal to the hook's, missing config file, hook JSON" "session card (run scripts/test-session-card.py)" python3 -B "$root/scripts/test-session-card.py"
  suite "config parser: an unquoted value comes out byte for byte as the two-substitution program printed it (C and a UTF-8 locale)" "config parser (run scripts/test-plumb-config.py)" python3 -B "$root/scripts/test-plumb-config.py"
  if [ -f "$root/scripts/test-verify.py" ]; then
    suite "verification: comparator outcomes and incomplete causes, every rule, legacy rows, malformed input, plan outcomes" "verification comparator and plan (run scripts/test-verify.py)" python3 -B "$root/scripts/test-verify.py"
  else
    printf '  %-4s %s\n' "--" "verification comparator suite skipped: scripts/test-verify.py does not exist yet"
  fi
fi

if command -v python3 >/dev/null 2>&1; then
  suite "skill evals: trigger observation, scoring, and lead-grade checks on synthetic transcripts" "skill evals: trigger observation, scoring, and lead-grade checks on synthetic transcripts" python3 -B "$root/scripts/test-skill-evals.py"
  suite "visual brief: build, prose and figure limits, both scripts, bad markers, kit syntax" "visual brief (run scripts/test-visual-brief.py)" python3 -B "$root/scripts/test-visual-brief.py"
  suite "process eval: opened, entry, delegation and the judge and playbook lines on recorded streams, rescoring, dry run, stub runs" "process eval (run scripts/test-process-eval.py)" python3 -B "$root/scripts/test-process-eval.py"
  suite "same-version distribution comparison" "distribution drift (run scripts/test-distribution.py)" python3 -B "$root/scripts/test-distribution.py"
  suite "role audit" "role audit (run scripts/test-route-audit.py)" python3 -B "$root/scripts/test-route-audit.py"
  suite "native token totals" "native token totals (run scripts/test-codex-totals.py)" python3 -B "$root/scripts/test-codex-totals.py"
  suite "entry audit: every table row, version detection, eval and sidechain skips, --json, and no prompt text or foreign path on stdout" "entry audit (run scripts/test-entry-audit.py)" python3 -B "$root/scripts/test-entry-audit.py"
fi

if command -v python3 >/dev/null 2>&1 && command -v git >/dev/null 2>&1; then
  suite "code policy: introduced findings only (the moved block counted, strings and URLs not), enforce mode, exceptions, contract validation" "code policy (run scripts/test-code-policy.py)" python3 -B "$root/scripts/test-code-policy.py"
  suite "deterministic gates: list, run, all ordering, fail-fast, missing gate and invalid contract" "deterministic gates (run scripts/test-gates.py)" python3 -B "$root/scripts/test-gates.py"
  suite "boundaries: import and leak rules, report/enforce/off modes, invalid contract" "boundaries (run scripts/test-boundaries.py)" python3 -B "$root/scripts/test-boundaries.py"
  suite "patch-id: clean rebase keeps patch-id, edited patch changes, invalid ref fails closed" "patch-id (run scripts/test-patch-id.py)" python3 -B "$root/scripts/test-patch-id.py"
  suite "contract-init: repo detection, write/merge, exceptions/gitignore creation, invalid refusal" "contract-init (run scripts/test-contract-init.py)" python3 -B "$root/scripts/test-contract-init.py"
  suite "contract-guard: SessionStart and PreToolUse advise/strict/off modes and .plumb/ allowlist" "contract-guard (run scripts/test-contract-guard.py)" python3 -B "$root/scripts/test-contract-guard.py"
else
  printf '  %-4s %s\n' "--" "python3 or git not on PATH, code policy / gates / boundaries suites skipped"
fi

# The suite helper keeps a failing suite's own NG lines. Run in a subshell so its ng does not set the outer fail.
sh_out=$( ( suite "okt" "ngt" bash -c 'printf "  NG   x: boom\n"; exit 1' ) 2>&1 )
case "$sh_out" in
  *"       |   NG   x: boom"*) ok "suite helper: a failing suite's NG line is shown under the NG line" ;;
  *) ng "suite helper: a failing suite's NG line is shown under the NG line (measured [$sh_out])" ;;
esac
eq "suite helper: the failure is reported as an NG line with the given text" "$(printf '%s\n' "$sh_out" | grep -c '^  NG   ngt$')" "1"
sh_out=$( ( suite "okt" "ngt" bash -c 'i=1; while [ $i -le 30 ]; do echo "line $i"; i=$((i+1)); done; exit 1' ) 2>&1 )
eq "suite helper: a failure with no NG line shows its last 15 lines" "$(printf '%s\n' "$sh_out" | grep -c '^       | line ')/$(printf '%s\n' "$sh_out" | grep -c '| line 16$')/$(printf '%s\n' "$sh_out" | grep -c '| line 15$')" "15/1/0"
sh_out=$( ( suite "okt" "ngt" bash -c 'echo hidden; exit 0' ) 2>&1 )
eq "suite helper: a passing suite shows only the ok line" "$sh_out" "$(printf '  %-4s %s' ok okt)"

# ---- safety regressions: worktree-audit buckets and paths, project config ownership ----
# worktree-audit runs against a throwaway repository, a fake HOME (no chat history is read) and a gh
# stub that reports no default branch and one CLOSED, never-merged PR. Without jq the PR column is
# unknown, so the PR assertion needs jq.
if command -v jq >/dev/null 2>&1; then
  wa="$sandbox_root/wt-audit"
  mkdir -p "$wa/bin" "$wa/home"; wa=$(cd -P "$wa" && pwd)
  cat > "$wa/bin/gh" <<'STUB'
#!/bin/sh
case "$1 $2" in
  "pr list") printf '[{"number":7,"state":"CLOSED","headRefName":"closed-branch"}]\n' ;;
  *) exit 1 ;;
esac
STUB
  chmod +x "$wa/bin/gh"
  wag() { git -C "$1" -c user.name=t -c user.email=selftest -c commit.gpgsign=false "${@:2}"; }
  git init -q "$wa/repo" && wag "$wa/repo" commit -q --allow-empty -m init
  git -C "$wa/repo" worktree add -q -b closed-branch "$wa/closed" 2>/dev/null
  wag "$wa/closed" commit -q --allow-empty -m "unpushed work"
  printf 'tracked\n' > "$wa/repo/f.txt"; wag "$wa/repo" add f.txt; wag "$wa/repo" commit -q -m f
  git -C "$wa/repo" worktree add -q -b spaced "$wa/wt with space" 2>/dev/null
  printf 'edited\n' > "$wa/wt with space/f.txt"
  wa_out=$(HOME="$wa/home" PATH="$wa/bin:$PATH" bash "$root/scripts/worktree-audit.sh" "$wa/repo" 2>/dev/null)
  wa_closed=$(printf '%s\n' "$wa_out" | awk -F'\t' -v p="$wa/closed" '$10==p{print $7" "$9}')
  eq "worktree-audit never calls a CLOSED unmerged PR safe" "$wa_closed" "#7/CLOSED review"
  wa_space=$(printf '%s\n' "$wa_out" | awk -F'\t' -v p="$wa/wt with space" '$10==p{print $4" "$9}')
  eq "worktree-audit keeps a path with spaces whole and sees its edits" "$wa_space" "wip:1 hold-wip"
  bash "$root/scripts/worktree-audit.sh" --help 2>/dev/null | grep -q '^usage:' \
    && ok "worktree-audit --help prints usage" || ng "worktree-audit --help does not print usage"
else
  printf '  %-4s %s\n' "--" "jq not on PATH, worktree-audit bucket assertions skipped"
fi

# A project .codex/config.toml the owner wrote is never replaced, not even with --force; the
# agents still install and the owner gets the settings to merge by hand.
foreign_project="$sandbox_root/codex-foreign-project"
mkdir -p "$foreign_project/.codex"
printf '[mcp_servers.owner]\ncommand = "owner-server"\n' > "$foreign_project/.codex/config.toml"
foreign_msg=$("$root/bin/plumb-codex-install" --project "$foreign_project" --force 2>&1)
eq "Codex project install with --force succeeds beside a foreign config" "$?" "0"
eq "Codex --force leaves a foreign project config untouched" \
  "$(cat "$foreign_project/.codex/config.toml")" $'[mcp_servers.owner]\ncommand = "owner-server"'
case "$foreign_msg" in *"merge these settings"*default_subagent_model*) ok "Codex installer lists the settings to merge";;
  *) ng "Codex installer gave no merge guidance for a foreign project config";; esac
eq "Codex agents still install beside a foreign project config" \
  "$(find "$foreign_project/.codex/agents" -name '*.toml' -type f | wc -l | tr -d ' ')" "$shipped_codex_agents"
printf '# local edit\n' >> "$project_install/.codex/config.toml"
"$root/bin/plumb-codex-install" --project "$project_install" --force >/dev/null 2>&1
cmp -s "$root/.codex/config.toml" "$project_install/.codex/config.toml" \
  && ok "Codex --force still restores a plumb-written project config" \
  || ng "Codex --force did not restore a plumb-written project config"
# ---- end safety regressions ----


# ---- polish: script usage and input validation (host-shots, session-audit, --help) ----
polish_dir="$sandbox_root/polish"
mkdir -p "$polish_dir/shots/a" "$polish_dir/shots/b"
git init -q "$polish_dir/repo" && git -C "$polish_dir/repo" remote add origin git@github.com:o/r.git
printf x > "$polish_dir/shots/a/my shot.png"; printf y > "$polish_dir/shots/a/s.png"; printf z > "$polish_dir/shots/b/s.png"
polish_md=$(cd "$polish_dir" && bash "$root/scripts/host-shots.sh" --repo repo --branch assets/x \
  --file "shots/a/my shot.png" --dry-run 2>/dev/null)
eq "host-shots percent-encodes a space in the image URL" "$polish_md" \
  "![my shot](https://github.com/o/r/raw/assets/x/my%20shot.png)"
polish_err=$(cd "$polish_dir" && bash "$root/scripts/host-shots.sh" --repo repo --branch assets/x \
  --file shots/a/s.png --file shots/b/s.png --dry-run 2>&1 >/dev/null); polish_rc=$?
case "$polish_rc|$polish_err" in 1*'two images would both be named s.png'*) ok "host-shots refuses two images with the same name";;
  *) ng "host-shots duplicate name not refused: [$polish_rc|$polish_err]";; esac
for polish_flag in --branch --repo --message; do
  polish_err=$(bash "$root/scripts/host-shots.sh" "$polish_flag" 2>&1); polish_rc=$?
  eq "host-shots names $polish_flag when its value is missing" "$polish_rc|$polish_err" \
    "1|host-shots: $polish_flag needs a value (see --help)"
done
polish_err=$(bash "$root/scripts/host-shots.sh" --branch --dry-run 2>&1); polish_rc=$?
eq "host-shots does not take the next flag as --branch's value" "$polish_rc|$polish_err" \
  "1|host-shots: --branch needs a value (see --help)"

for polish_cmd in "bin/plumb-check" "bin/plumb-pr-drift" "bin/plumb-statusline-cost" \
                  "bin/plumb-decision-log" "bin/plumb-isolate-pollution"; do
  [ -e "$root/$polish_cmd" ] || continue
  polish_out=$("$root/$polish_cmd" --help </dev/null 2>/dev/null); polish_rc=$?
  case "$polish_rc|$polish_out" in 0*[Uu]sage*|0*"Append one row"*|0*"Isolate the polluter"*) ok "$polish_cmd --help prints usage and exits 0";;
    *) ng "$polish_cmd --help: [$polish_rc|$polish_out]";; esac
done
polish_err=$("$root/bin/plumb-pr-drift" o/r 2>&1); polish_rc=$?
case "$polish_rc|$polish_err" in 2*'expected 2 arguments'*) ok "plumb-pr-drift explains a missing PR number";;
  *) ng "plumb-pr-drift usage error unreadable: [$polish_rc|$polish_err]";; esac

if command -v python3 >/dev/null 2>&1; then
  mkdir -p "$polish_dir/repo/sub/deeper" "$polish_dir/home"
  polish_audit=$(cd "$polish_dir/repo/sub/deeper" && HOME="$polish_dir/home" python3 -B -c 'import os, runpy, sys
m = runpy.run_path(sys.argv[1])
top = os.path.realpath(sys.argv[2])
want = os.path.join(os.environ["HOME"], ".claude", "projects", m["slug_for"](top))
os.makedirs(want)
label, found = m["resolve_input"](None, None)
assert str(found) == want, (found, want)
print("ok")' "$root/scripts/session-audit.py" "$polish_dir/repo" 2>&1)
  eq "session-audit from a subdirectory falls back to the git toplevel's transcripts" "$polish_audit" "ok"
fi

# CLAUDE_CONFIG_DIR: Claude Code's own directory (transcripts, agents, skills, settings) moves with it; plumb's own
# files under ~/.claude/plumb do not. Each command below sets the variable itself and uses a fake HOME.
cc_home="$sandbox_root/cc-home"; cc_dir="$sandbox_root/cc-config"
mkdir -p "$cc_home" "$cc_dir/projects" "$cc_dir/agents"
printf '# user rules\n' > "$cc_dir/CLAUDE.md"
if command -v python3 >/dev/null 2>&1; then
  cc_audit=$(HOME="$cc_home" CLAUDE_CONFIG_DIR="$cc_dir" python3 -B -c 'import os, runpy, sys
m = runpy.run_path(sys.argv[1])
want = os.path.join(sys.argv[2], "projects", "-cc-proj")
os.makedirs(want)
label, found = m["resolve_input"]("-cc-proj", None)
assert str(found) == want, (found, want)
print("ok")' "$root/scripts/session-audit.py" "$cc_dir" 2>&1)
  eq "session-audit reads transcripts under CLAUDE_CONFIG_DIR" "$cc_audit" "ok"
  cc_audit=$(HOME="$cc_home" CLAUDE_CONFIG_DIR="" python3 -B -c 'import os, runpy, sys
m = runpy.run_path(sys.argv[1])
want = os.path.join(os.environ["HOME"], ".claude", "projects", "-cc-home-proj")
os.makedirs(want)
label, found = m["resolve_input"]("-cc-home-proj", None)
assert str(found) == want, (found, want)
print("ok")' "$root/scripts/session-audit.py" 2>&1)
  eq "session-audit falls back to ~/.claude when CLAUDE_CONFIG_DIR is empty" "$cc_audit" "ok"
  # HOME has the transcript directory, CLAUDE_CONFIG_DIR's projects/ does not: resolving must fail, naming only
  # the config dir. A regression that falls back to HOME would return the HOME path instead.
  cc_audit=$(HOME="$cc_home" CLAUDE_CONFIG_DIR="$cc_dir" python3 -B -c 'import os, runpy, sys
m = runpy.run_path(sys.argv[1])
home_dir = os.path.join(os.environ["HOME"], ".claude", "projects", "-cc-home-proj")
os.makedirs(home_dir, exist_ok=True)
assert not os.path.exists(os.path.join(sys.argv[2], "projects", "-cc-home-proj"))
try:
    label, found = m["resolve_input"]("-cc-home-proj", None)
except m["AuditInputError"] as error:
    assert os.path.join(sys.argv[2], "projects") in str(error) and os.path.join(os.environ["HOME"], ".claude") not in str(error), str(error)
    print("ok")
else:
    print("fell back to " + str(found))' "$root/scripts/session-audit.py" "$cc_dir" 2>&1)
  eq "session-audit does not look in ~/.claude when CLAUDE_CONFIG_DIR is set" "$cc_audit" "ok"
  cc_pw=$(HOME="$cc_home" CLAUDE_CONFIG_DIR="$cc_dir" "$root/bin/plumb-prompt-weight" --project "$cc_home" --json \
    | python3 -c 'import json, sys
print("ok" if any(r["component"] == "instructions (global)" for r in json.load(sys.stdin)["rows"]) else "missing")')
  eq "prompt-weight reads the user CLAUDE.md under CLAUDE_CONFIG_DIR" "$cc_pw" "ok"
  cc_pw=$(HOME="$cc_home" CLAUDE_CONFIG_DIR="$cc_dir" "$root/bin/plumb-prompt-weight" --home "$cc_home" --project "$cc_home" --json \
    | python3 -c 'import json, sys
print("ok" if not any(r["component"] == "instructions (global)" for r in json.load(sys.stdin)["rows"]) else "leaked")')
  eq "prompt-weight with an explicit --home ignores CLAUDE_CONFIG_DIR" "$cc_pw" "ok"
  printf '{"mcpServers": {"from-config-dir": {}}}\n' > "$cc_dir/.claude.json"
  printf '{"mcpServers": {"from-home": {}}}\n' > "$cc_home/.claude.json"
  cc_pw=$(HOME="$cc_home" CLAUDE_CONFIG_DIR="$cc_dir" "$root/bin/plumb-prompt-weight" --project "$cc_home" --json \
    | python3 -c 'import json, sys
rows = [r for r in json.load(sys.stdin)["rows"] if r["component"] == "MCP servers (declared)"]
print("ok" if len(rows) == 1 and rows[0]["path"] == sys.argv[1] else rows)' "$cc_dir/.claude.json")
  eq "prompt-weight reads .claude.json under CLAUDE_CONFIG_DIR, not in HOME" "$cc_pw" "ok"
  # CLAUDE_CONFIG_DIR set to exactly $HOME/.claude: Claude Code then keeps .claude.json inside it, not in $HOME.
  mkdir -p "$cc_home/.claude"
  printf '{"mcpServers": {"from-config-dir": {}}}\n' > "$cc_home/.claude/.claude.json"
  cc_pw=$(HOME="$cc_home" CLAUDE_CONFIG_DIR="$cc_home/.claude" "$root/bin/plumb-prompt-weight" --project "$cc_home" --json \
    | python3 -c 'import json, sys
rows = [r for r in json.load(sys.stdin)["rows"] if r["component"] == "MCP servers (declared)"]
print("ok" if len(rows) == 1 and rows[0]["path"] == sys.argv[1] else rows)' "$cc_home/.claude/.claude.json")
  eq "prompt-weight reads .claude.json inside CLAUDE_CONFIG_DIR even when it is HOME/.claude" "$cc_pw" "ok"
  rm -f "$cc_dir/.claude.json" "$cc_home/.claude.json" "$cc_home/.claude/.claude.json"
fi
cc_out=$(HOME="$cc_home" CLAUDE_CONFIG_DIR="$cc_dir" PATH="$sandbox:/usr/bin:/bin:/usr/sbin:/sbin" PLUMB_RUNTIME=claude \
         PLUMB_IN_SELFTEST=1 PLUMB_CONFIG=/nonexistent bash "$root/scripts/doctor.sh" "$root" 2>&1)
printf '%s\n' "$cc_out" | grep -q "^  ok   $cc_dir/projects/\$" \
  && ok "doctor checks projects/ under CLAUDE_CONFIG_DIR and names the real path" || ng "doctor CLAUDE_CONFIG_DIR projects line: [$cc_out]"
mkdir -p "$cc_home/.claude-alt/projects"
cc_out=$(HOME="$cc_home" CLAUDE_CONFIG_DIR="$cc_home/.claude-alt" PATH="$sandbox:/usr/bin:/bin:/usr/sbin:/sbin" PLUMB_RUNTIME=claude \
         PLUMB_IN_SELFTEST=1 PLUMB_CONFIG=/nonexistent bash "$root/scripts/doctor.sh" "$root" 2>&1)
printf '%s\n' "$cc_out" | grep -q '^  ok   ~/.claude-alt/projects/$' \
  && ok "doctor shortens HOME to ~ in the CLAUDE_CONFIG_DIR label" || ng "doctor CLAUDE_CONFIG_DIR label: [$cc_out]"

# check-harness rule 9: reserved notation (RFC 2606/6761 domains, the credential slot of a URL, public bot
# co-author identities) is not a person's identifier, a real address still is. The token file is made here.
if command -v git >/dev/null 2>&1; then
  r9="$sandbox_root/rule9"; mkdir -p "$r9/repo"
  printf '%s\n' '[A-Za-z0-9._-]*@[A-Za-z0-9.-]+' > "$r9/tokens"
  printf '%s\n' 'a@example.com b@x.example.org c@mail.example.net d@host.invalid e@h.test f@h.example' \
    'git@github.com n@users.noreply.github.com https://x-access-token@github.com/o/r' \
    'Co-Authored-By: noreply@anthropic.com codex@openai.com cursoragent@cursor.com' > "$r9/repo/clean.txt"
  # Built from pieces: a literal address here would trip rule 9 on the repository's own copy of this file.
  r9_at='@'
  printf '%s\n' "contact jane${r9_at}realcorp.io or jane${r9_at}example.com.realcorp.io" > "$r9/repo/dirty.txt"
  git -C "$r9/repo" init -q && git -C "$r9/repo" add clean.txt dirty.txt
  r9_out=$(PLUMB_PRIVATE_TOKENS="$r9/tokens" bash "$root/scripts/check-harness.sh" "$r9/repo" 2>&1)
  printf '%s\n' "$r9_out" | grep -q 'unpublishable proper noun .*: clean.txt' \
    && ng "check-harness rule 9 flags reserved-domain and infrastructure addresses: [$r9_out]" \
    || ok "check-harness rule 9 ignores reserved-domain, token-slot and bot addresses"
  printf '%s\n' "$r9_out" | grep -q 'unpublishable proper noun \[jane.example.com.realcorp.io jane.realcorp.io\]: dirty.txt' \
    && ok "check-harness rule 9 still reports a real address from the token list" \
    || ng "check-harness rule 9 lost a real address: [$r9_out]"
  # A token pattern that stops at a TLD extracts only the reserved-looking head of a private address
  # (name@<reserved>.<private domain> gives name@<reserved>): that must still be reported. A reserved address
  # that ends a sentence must not be.
  r9_tld='[A-Za-z0-9._-]*@[A-Za-z0-9.-]+\.(com|org|net)'
  printf '%s\n' "$r9_tld" > "$r9/tokens-tld"
  printf '%s\n' "jane${r9_at}example.com.realcorp.io" > "$r9/repo/tld-private.txt"
  printf '%s\n' "Write to someone${r9_at}example.com." "Or mail:someone${r9_at}Example.ORG, thanks." > "$r9/repo/tld-reserved.txt"
  git -C "$r9/repo" add tld-private.txt tld-reserved.txt
  r9_out=$(PLUMB_PRIVATE_TOKENS="$r9/tokens-tld" bash "$root/scripts/check-harness.sh" "$r9/repo" 2>&1)
  printf '%s\n' "$r9_out" | grep -q 'unpublishable proper noun .*: tld-private.txt' \
    && ok "check-harness rule 9 reports name@<reserved domain>.<private domain> even when the pattern stops at the TLD" \
    || ng "check-harness rule 9 hid a private address that starts with a reserved one: [$r9_out]"
  printf '%s\n' "$r9_out" | grep -q 'unpublishable proper noun .*: tld-reserved.txt' \
    && ng "check-harness rule 9 flags a reserved address at a sentence end: [$r9_out]" \
    || ok "check-harness rule 9 ignores a reserved address followed by a sentence-final period or comma"
  r9_out=$(PLUMB_PRIVATE_TOKENS="$r9/absent" bash "$root/scripts/check-harness.sh" "$r9/repo" 2>&1)
  printf '%s\n' "$r9_out" | grep -q '^  --   proper-noun check: skipped' \
    && ok "check-harness rule 9 reports a visible skip when there is no token list" || ng "check-harness rule 9 skip line: [$r9_out]"
fi
# ---- end polish ----

if [ $fail -eq 0 ]; then echo "  → passed"; else echo "  → failed"; fi
exit $fail
