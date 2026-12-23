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

    source = d / "task.md"
    source.write_text("写真の変換を定期処理で行う。", encoding="utf-8")
    plain = d / "ja.html"

    def ja(text, script="", *args):
        plain.write_text(f"<body><section><h2>図</h2><svg><text>{text}</text></svg></section><script>{script}</script></body>", encoding="utf-8")
        return run("check", plain, *args)

    assert ja("写真を変換します。", "", "--source", source)[0] == 0, ja("写真を変換します。", "", "--source", source)
    code, text = ja("写真を変換します。")
    assert code == 1 and "needs --source" in text, text
    for bad, why in (("写真を配備します。", "J6"), ("直した版を出します。", "バージョン"), ("この決まりを守ります。", "ルール"), ("この決まりに従います。", "ルール"), ("写真を" + "変えて、" * 10 + "\n" + "変えて、" * 10 + "送ります。", "in one sentence"), ("変換を行います。", "J11"), ("画面の写真の変換の時間を測ります。", "\u306e"), ("写真を" + "変えて、" * 20 + "送ります。", "in one sentence")):
        code, text = ja(bad, "", "--source", source)
        assert code == 1 and why in text, (bad, text)
    for good in ("定期処理で変換します。", "最新版を送ります。", "日程が決まり次第、送ります。", "季節の写真です。", "機器を接続します。", "Web版の写真です。", "日程が決まり、送ります。"):
        code, text = ja(good, "", "--source", source)
        assert code == 0, (good, text)
    code, text = ja("写真を送ります。", 'VB.put("#x", text(0, 0, "即時受付化"))', "--source", source)
    assert code == 1 and "term in no source: 即時受付化" in text, text
    code, text = ja("有効期限があります。", "", "--source", source, "--known", "有効期限")
    assert code == 0 and "accepted by the author: 有効期限" in text, text
    assert "即時" not in run("text", plain)[1] and "有効期限があります。" in run("text", plain)[1]
    source.write_text("毎日、バックアップします。写真を送る。", encoding="utf-8")
    assert ja("毎日バックアップします。", "", "--source", source)[0] == 0
    assert ja("写真を配備します。", "", "--source", source, "--known", "配備")[0] == 0
    plain.write_text('<html lang="zh-CN"><body><svg><text>\u7528\u6237\u53ef\u4ee5\u4e0a\u4f20\u7167\u7247\u3002</text></svg></body></html>', encoding="utf-8")
    assert run("check", plain)[0] == 0, run("check", plain)
    plain.write_text('<html lang="ja"><body><svg><text>AWS Lambda / Amazon CloudFront に配備。</text></svg></body></html>', encoding="utf-8")
    assert "J6" in run("check", plain)[1]
    code, text = ja("写真", 'const a = /["\']/; // "配備"\n/* "版" */ VB.text(0, 25, `${ok ? "変換" : "待機"}中`, { at: "middle" })', "--source", source)
    assert code == 0, text
    text = run("text", plain)[1].split("\n")
    assert {"変換", "待機", "中"} <= set(text) and "middle" not in text and "配備" not in text, text
    text = run("text", out)[1].split("\n")
    assert {"Send photo", "Waits 8 s", "API", "Before", "Worker"} <= set(text), text
    assert not {"middle", "server", "#flow", "var(--red)", "M190 78H284"} & set(text), text
    for row in (skill / "assets" / "words-ja.tsv").read_text(encoding="utf-8").splitlines():
        assert len(row.split("\t")) == 3 and re.compile(row.split("\t")[0]), row

    assert run()[0] == 2 and run("--help")[0] == 0

kit = (skill / "assets" / "kit.js").read_text(encoding="utf-8")
exported = set(re.findall(r"\w+", re.search(r"return \{ (words, put.*?) \};", kit).group(1)))
documented = set(re.findall(r"VB\.(\w+)", (skill / "references" / "figures.md").read_text(encoding="utf-8") + (skill / "SKILL.md").read_text(encoding="utf-8")))
assert documented == exported, documented ^ exported
if shutil.which("node"):
    subprocess.run(["node", "--check", str(skill / "assets" / "kit.js")], check=True)
print("visual brief: ok")
