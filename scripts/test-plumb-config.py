#!/usr/bin/env python3
"""Differential suite for the value parser in scripts/plumb-config.sh.

    python3 -B scripts/test-plumb-config.py

REFERENCE is the awk program as it was while it cut an unquoted value with two unanchored
substitutions, copied verbatim. The script must print, byte for byte, what that program printed.
One `ok` / `NG` line per case and locale; exit 1 when any case is NG. The long values at the end
are compared with what their construction says, not with REFERENCE, which is slow on them. Their
times are printed numbers: no case asserts one.
"""
from __future__ import annotations

import os
import random
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "plumb-config.sh"
ROOT = Path(tempfile.mkdtemp(prefix="plumb-config-test-"))
DEFAULT = b"DEF"
SEED = 20261202

REFERENCE = r"""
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
          if (substr(rest, 1, 1) == "#") rest = ""
          sub(/[[:space:]]+#.*$/, "", rest)   # trailing comment
          sub(/[[:space:]]+$/, "", rest)
        }
        print rest
        exit
      }
    }"""

NAMED = [
    ("a plain value", b"k = value\n"),
    ("spaces inside a value stay", b"k = codex exec -m  model\n"),
    ("leading and trailing spaces", b"   k   =    value    \n"),
    ("leading and trailing tabs", b"\tk\t=\t\tvalue\t\t\n"),
    ("no space around =", b"k=value\n"),
    ("vertical tab and form feed around a value", b"k = \x0b\x0cvalue\x0b\x0c\n"),
    ("a comment after one space", b"k = value # comment\n"),
    ("a comment after several spaces", b"k = value     # comment\n"),
    ("a comment after a tab", b"k = value\t# comment\n"),
    ("a comment after mixed white space", b"k = value \t \t# comment  \n"),
    ("a # with no white space before it stays", b"k = a#b\n"),
    ("a # at the end of a word stays", b"k = a# \n"),
    ("several #, the first after white space cuts", b"k = a## b#c #d # e\n"),
    ("a value that is only a comment", b"k = # comment\n"),
    ("a value that is only ##", b"k = ##\n"),
    ("a # right after =", b"k =# comment\n"),
    ("an empty value", b"k =\n"),
    ("a value of white space only", b"k = \t   \n"),
    ("a second =", b"k = = a = b # c\n"),
    ("a carriage return at the end", b"k = value\r\n"),
    ("a carriage return after trailing spaces", b"k = value   \r\n"),
    ("a carriage return after a comment", b"k = value # c\r\n"),
    ("two carriage returns at the end", b"k = value\r\r\n"),
    ("a carriage return inside a value", b"k = a\rb\r# c\n"),
    ("no newline at the end of the file", b"k = value  # c"),
    ("double quotes keep # and spaces", b'k = " a # b "  # c\n'),
    ("single quotes keep # and spaces", b"k = ' a # b '\n"),
    ("an unmatched quote is an unquoted value", b'k = "a # b\n'),
    ("a quote inside an unquoted value", b'k = a "b # c" d\n'),
    ("empty quotes", b'k = ""\n'),
    ("a key that is a prefix of an earlier key", b"k.model = long\nk = short\n"),
    ("a key that is a prefix of the only key", b"kk = long\n"),
    ("a line with no =", b"k value\nk = second # c\n"),
    ("a commented-out line", b"# k = no\nk = yes\n"),
    ("the first of two lines wins", b"k = first\nk = second\n"),
    ("non-ASCII letters", "k = 日本語 と à  # コメント\n".encode()),
    ("a no-break space before #", "k = a # c\n".encode()),
    ("a no-break space at the end", "k = a   \n".encode()),
    ("a no-break space between words", "k = a b  # c\n".encode()),
    ("an ideographic space", "k = a　# c　\n".encode()),
    ("a next-line character", "k = a\u0085# c\u0085\n".encode()),
    ("a byte that is not UTF-8", b"k = a\xff b # c\n"),
    ("a lone no-break space byte", b"k = a\xa0# c\xa0\n"),
]

ASCII_PIECES = [b" ", b" ", b" ", b"\t", b"#", b"#", b"=", b'"', b"'", b"a", b"b", b"Z"]
OTHER_PIECES = ASCII_PIECES + [p.encode() for p in (" ", " ", "　", "à", "あ", "é")] + [
    b"\r", b"\x0b", b"\xa0", b"\xc2", b"\xff"]
# Bytes that are not UTF-8 stop the awk of macOS, so most generated non-ASCII lines leave them out.
UTF8_PIECES = OTHER_PIECES[:-3]


def generated() -> list[tuple[str, bytes]]:
    rng = random.Random(SEED)
    lines = []
    for group, count, pieces in (("ascii", 300, ASCII_PIECES), ("utf-8", 200, UTF8_PIECES),
                                 ("any byte", 60, OTHER_PIECES)):
        for number in range(count):
            head = rng.choice([b"k = ", b"k = ", b"k=", b"k =", b"k ", b"  k\t=\t"])
            body = b"".join(rng.choice(pieces) for _ in range(rng.randint(0, 24)))
            lines.append((f"{group} {number}", head + body + b"\n"))
    return lines


def locales() -> list[str]:
    have = subprocess.run(["locale", "-a"], capture_output=True, text=True).stdout.split()
    utf8 = next((n for n in ("en_US.UTF-8", "en_US.utf8", "C.UTF-8", "C.utf8") if n in have), None)
    return ["C"] + ([utf8] if utf8 else [])


def compare(job: tuple[int, bytes, str]) -> str:
    """"" when the script and the reference agree on this file under this locale."""
    number, text, locale = job
    path = ROOT / f"config-{locale}-{number}"
    path.write_bytes(text)
    env = {**os.environ, "LC_ALL": locale, "PLUMB_CONFIG": str(path)}
    old = subprocess.run(["awk", "-v", "k=k", REFERENCE, str(path)], capture_output=True, env=env, timeout=60)
    new = subprocess.run(["bash", str(SCRIPT), "k", DEFAULT.decode()], capture_output=True, env=env, timeout=60)
    # What the script around the program does with its output: $(...) drops the final newlines.
    expected = (old.stdout.rstrip(b"\n") or DEFAULT) + b"\n"
    got = (new.returncode, new.stdout, bool(new.stderr))
    want = (0, expected, bool(old.stderr))
    if got == want:
        return ""
    return f"input {text!r}: expected (exit, stdout, complained) {want!r}, got {got!r}"


def main() -> int:
    failed = 0
    seeded = generated()
    with ThreadPoolExecutor(max_workers=8) as pool:
        for locale in locales():
            cases = NAMED + seeded
            jobs = [(number, text, locale) for number, (_, text) in enumerate(cases)]
            results = list(pool.map(compare, jobs))
            for (name, _), problem in zip(NAMED, results):
                failed += bool(problem)
                print(f"  {'NG' if problem else 'ok':4} [{locale}] {name}" + (f": {problem}" if problem else ""))
            problems = [f"{name}: {p}" for (name, _), p in zip(seeded, results[len(NAMED):]) if p]
            failed += bool(problems)
            print(f"  {'NG' if problems else 'ok':4} [{locale}] {len(seeded)} generated lines, seed {SEED}"
                  f" ({len(problems)} differ)")
            for problem in problems[:5]:
                print(f"  NG   [{locale}] generated {problem}")

    print("long values: the output is asserted, the time in seconds is only printed:")
    for size in (10_000, 20_000):
        # (name, value in the file, what the way it was built says the script prints)
        for name, value, kept in (
                ("a word, spaces, a word", "a" + " " * size + "b", "a" + " " * size + "b"),
                ("a word, trailing spaces", "a" + " " * size, "a"),
                ("spaces before #", "a" + " " * size + "# c", "a"),
                ("a word with no white space", "a" * size + "b", "a" * size + "b")):
            path = ROOT / "long"
            path.write_text(f"k = {value}\n")
            start = time.perf_counter()
            run = subprocess.run(["bash", str(SCRIPT), "k"], capture_output=True, timeout=120,
                                 env={**os.environ, "PLUMB_CONFIG": str(path)})
            seconds = time.perf_counter() - start
            expected = f"{kept}\n".encode()
            wrong = (run.returncode, run.stdout) != (0, expected)
            failed += wrong
            detail = (f": expected exit 0 and {len(expected)} bytes, got exit {run.returncode} and"
                      f" {len(run.stdout)} bytes ending {run.stdout[-12:]!r}") if wrong else ""
            print(f"  {'NG' if wrong else 'ok':4} {size:>6} {name} ({seconds:.3f} s){detail}")

    if failed:
        print(f"{failed} case(s) failed")
        return 1
    print("all cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
