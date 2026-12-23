#!/usr/bin/env python3
"""Regression suite for skills/visual-brief: the page builder, its prose check and the kit's syntax."""
import re, shutil, subprocess, sys, tempfile
from pathlib import Path

skill = Path(__file__).resolve().parent.parent / "skills" / "visual-brief"
brief = skill / "scripts" / "brief.py"


def run(*args):
    r = subprocess.run([sys.executable, "-B", str(brief), *map(str, args)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


with tempfile.TemporaryDirectory() as d:
    d = Path(d)

    def check(body, script=""):
        page = d / "page.html"
        page.write_text(f"<html><head><title>t</title><style>p{{}}</style></head><body>{body}<script>{script}</script></body></html>", encoding="utf-8")
        return run("check", page)

    out = d / "out.html"
    code, text = run("build", skill / "assets" / "example.html", out)
    assert code == 0, text
    built = out.read_text(encoding="utf-8")
    assert "const VB" in built and "--ink:" in built and "<!-- kit" not in built
    code, text = run("check", out)
    assert code == 0 and "9 figures (3 interactive)" in text, text

    bare = d / "bare.html"
    bare.write_text("<html></html>", encoding="utf-8")
    code, text = run("build", bare, d / "never.html")
    assert code == 2 and "exactly once" in text and not (d / "never.html").exists(), text

    bare.write_text("<html><head><!-- kit.css --><!-- kit.js --></head><body></body></html>", encoding="utf-8")
    code, text = run("build", bare, d / "never.html")
    assert code == 2 and "after <body>" in text and not (d / "never.html").exists(), text

    drawn = "<section><h2>One</h2><svg><text>" + "x" * 900 + "</text></svg><p>Short.</p></section>"
    assert check(drawn)[0] == 0, check(drawn)
    code, text = check(drawn + "<section><h2>Words only</h2><p>No figure here.</p></section>")
    assert code == 1 and "no figure in section: Words only" in text, text
    code, text = check("<section><h2>Long</h2><svg></svg><p>" + "word " * 200 + "</p></section>")
    assert code == 1 and "prose in section: Long" in text, text
    cjk = "\u8aac\u660e" * 50
    code, text = check(f"<section><h2>CJK</h2><svg></svg><p>{cjk}</p></section>")
    assert code == 1 and "100 chars per figure (limit 90)" in text, text
    code, text = check("<p>Nothing drawn.</p>")
    assert code == 1 and "the page has no figure" in text, text

    host = '<section><h2>S</h2><div id="a"></div></section>'
    assert check(host, 'VB.put("#a", "")')[0] == 0
    assert check(host.replace('"a"', "'a'"), 'VB.flow(\'#a\', {})')[0] == 0
    assert check(host, 'document.querySelector("#a")')[0] == 1
    assert check(host, 'VB.put("#missing", "")')[0] == 1
    four = "".join(f'<section><h2>S{i}</h2><div id="f{i}"></div></section>' for i in range(4))
    code, text = check(four, "".join(f'VB.flow("#f{i}", {{}});' for i in range(4)))
    assert code == 1 and "4 interactive figures (limit 3)" in text, text

    assert run()[0] == 2 and run("--help")[0] == 0

kit = (skill / "assets" / "kit.js").read_text(encoding="utf-8")
exported = set(re.findall(r"\w+", re.search(r"return \{ (words, put.*?) \};", kit).group(1)))
documented = set(re.findall(r"VB\.(\w+)", (skill / "references" / "figures.md").read_text(encoding="utf-8") + (skill / "SKILL.md").read_text(encoding="utf-8")))
assert documented == exported, documented ^ exported
if shutil.which("node"):
    subprocess.run(["node", "--check", str(skill / "assets" / "kit.js")], check=True)
print("visual brief: ok")
