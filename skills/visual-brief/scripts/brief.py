#!/usr/bin/env python3
"""Build and check a visual brief.

  brief.py build <page.html> <out.html>   inline assets/kit.css and assets/kit.js into one file
  brief.py check <out.html> [--source FILE ...] [--known TERM,TERM]
                                          fail when prose outweighs the figures or the wording is off
  brief.py text <out.html>                print every sentence and label the reader sees

The page marks the two places with <!-- kit.css --> and <!-- kit.js -->.
A figure is an <svg>, or an element that a VB.put("#id", ...) or VB.<figure>("#id", ...) call fills.
Text inside an SVG, a button or a script is not prose, but its wording is checked.

A Japanese page is also checked against assets/words-ja.tsv, for long sentences, and for terms that
appear in none of the --source files (the task, the pull request, the screens' own labels). Such a term
is probably invented. A kanji word joined to a katakana word passes when both are known. --known accepts an
everyday word, or a listed phrase the page has to quote.
"""
import argparse
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
CHARS_PER_FIGURE = {"cjk": 90, "latin": 220}
SECTION_LIMIT = {"cjk": 260, "latin": 620}
MAX_INTERACTIVE = 3
FIGURE_CALL = re.compile(
    r"""VB\.(put|sequence|flow|wipe|whatif|timeline|states|screens|layers3d)\(\s*["'`]#([\w-]+)["'`]"""
)
KANJI, KATAKANA = r"\u3005\u4e00-\u9fff", r"\u30a1-\u30fa\u30fc"
# Four or more joined characters with a kanji among them. Plain katakana words are ordinary loanwords.
TERM = re.compile(rf"(?<![0-9{KANJI}{KATAKANA}])(?=[{KATAKANA}]*[{KANJI}])[{KANJI}{KATAKANA}]{{4,}}")
SENTENCE_LIMIT = 80
INLINE = {"a", "b", "br", "code", "em", "i", "small", "span", "strong", "sub", "sup", "tspan", "u"}
LABEL_KEY = re.compile(r"\b(?:name|text|note|say|label|event|unit)\s*:\s*$")
CODE = re.compile(r"[a-z][\w-]*|[#.]\w[\w-]*|var\(.*\)|M[\d ].*|[^\w<]*|https?:.*", re.S)
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
SKIP = {"script", "style", "svg", "button", "head", "template", "nav"}


def build(source: Path, target: Path) -> int:
    page = source.read_text(encoding="utf-8")
    for marker, name, tag in (("<!-- kit.css -->", "kit.css", "style"), ("<!-- kit.js -->", "kit.js", "script")):
        if page.count(marker) != 1:
            print(f"brief: {source} must contain {marker} exactly once", file=sys.stderr)
            return 2
        if name == "kit.js" and not 0 <= page.find("<body") < page.find(marker):
            print(f"brief: {marker} must come after <body> in {source}", file=sys.stderr)
            return 2
        page = page.replace(marker, f"<{tag}>\n{(ASSETS / name).read_text(encoding='utf-8')}</{tag}>")
    target.write_text(page, encoding="utf-8")
    print(f"built {target} ({len(page.encode('utf-8'))} bytes)")
    return 0


class Sections(HTMLParser):
    def __init__(self, filled):
        super().__init__(convert_charrefs=True)
        self.filled = filled
        self.stack = []
        self.sections = [{"title": "(opening)", "text": "", "figures": 0}]
        self.heading = None

    def handle_starttag(self, tag, attrs):
        if tag == "section":
            self.sections.append({"title": "", "text": "", "figures": 0})
        if (tag == "svg" and "svg" not in self.stack) or dict(attrs).get("id") in self.filled:
            self.sections[-1]["figures"] += 1
        if tag in ("h1", "h2"):
            self.heading = ""
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in ("h1", "h2") and self.heading is not None:
            self.sections[-1]["title"] = self.heading.strip() or self.sections[-1]["title"]
            self.heading = None
        if tag in self.stack:
            while self.stack.pop() != tag:
                pass

    def handle_data(self, data):
        if SKIP.intersection(self.stack):
            return
        if self.heading is not None:
            self.heading += data
        else:
            self.sections[-1]["text"] += data


def is_cjk(text):
    return len(re.findall(rf"[\u3041-\u3096{KATAKANA}{KANJI}]", text)) * 5 > len(text)


def is_japanese(page, text):
    """Declared as Japanese, or holding kana, so a page copied from the English example is still checked."""
    declared = re.search(r"""<html\b[^>]*\blang\s*=\s*["']?ja\b""", page, re.I)
    return bool(declared) or len(re.findall(rf"[\u3041-\u3096{KATAKANA}]", text)) * 20 > len(text)


def strings(script):
    """(string, is a label) for each string in JavaScript, skipping comments and regular expressions."""
    found = []

    def walk(i, closing):
        start = i
        while i < len(script):
            c = script[i]
            if c == closing:
                return i + 1
            if script.startswith(("//", "/*"), i):
                end = script.find("\n" if script[i + 1] == "/" else "*/", i + 2)
                i = len(script) if end < 0 else end + (1 if script[i + 1] == "/" else 2)
            elif c == "/" and re.search(r"(?:^|[=(,:;!&|?{}\[>]|\breturn)\s*$", script[start:i]):
                rest = re.compile(r"/(?:[^/\\\[\n]|\\.|\[(?:[^\]\\\n]|\\.)*\])+/").match(script, i)
                i = rest.end() if rest else i + 1
            elif c == "{":
                i = walk(i + 1, "}")
            elif c in "\"'`":
                label, piece, i = bool(LABEL_KEY.search(script[max(0, i - 40):i])), "", i + 1
                while i < len(script) and script[i] != c:
                    if script[i] == "\\":
                        piece += " " if script[i + 1:i + 2] in ("n", "t") else script[i + 1:i + 2]
                        i += 2
                    elif c == "`" and script.startswith("${", i):
                        found.append((piece, label))
                        piece, i = "", walk(i + 2, "}")
                    else:
                        piece += script[i]
                        i += 1
                found.append((piece, label))
                i += 1
            else:
                i += 1
        return i

    walk(0, None)
    return found


class Lines(HTMLParser):
    """The text of a page, one line per block, so a line break in the source does not split a sentence."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines, self.scripts, self.inside = [""], [], None

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.inside = tag
        if tag not in INLINE:
            self.lines.append("")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.inside = None
        if tag not in INLINE:
            self.lines.append("")

    def handle_data(self, data):
        if self.inside == "script":
            self.scripts.append(data)
        elif not self.inside:
            self.lines[-1] += data


def visible(page):
    """Every sentence and label on the page: its markup, then the strings its own scripts draw."""
    reader = Lines()
    reader.feed(page)
    reader.close()
    lines = reader.lines
    for script in reader.scripts:
        if "const VB = (" in script:
            continue
        for value, label in strings(script):
            if label or not CODE.fullmatch(value.strip()):
                inner = Lines()
                inner.feed(value if "<" not in value or ">" in value else value[:value.index("<")])
                inner.close()
                lines = lines + inner.lines
    return list(dict.fromkeys(s for s in (re.sub(r"\s+", " ", x).strip() for x in lines) if re.search(r"\w", s)))


def wording(lines, sources, known):
    problems = []
    for row in (ASSETS / "words-ja.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        pattern, instead, rule = row.split("\t")
        for line in lines:
            for hit in re.finditer(pattern, line):
                if hit.group() in known:
                    continue
                problems.append(f"wording ({rule}): {hit.group()} -> {instead} | {line}")
    for line in lines:
        for sentence in re.split(r"(?<=\u3002)", line):
            if len(sentence) > SENTENCE_LIMIT:
                problems.append(f"{len(sentence)} chars in one sentence (limit {SENTENCE_LIMIT}): {sentence}")
    if not sources:
        return problems + ["a Japanese page needs --source: the files its words come from"]
    seen = re.sub(r"\s+", "", "".join(s.read_text(encoding="utf-8") for s in sources))
    for term in dict.fromkeys(t for line in lines for t in TERM.findall(line)):
        parts = re.findall(rf"[{KANJI}]+|[{KATAKANA}]+", term)
        joined = len(parts) > 1 and all(len(p) > 1 and (p in seen or p in known) for p in parts)
        if term not in seen and term not in known and not joined:
            problems.append(f"term in no source: {term}")
    return problems


def check(target: Path, sources=(), known=()) -> int:
    page = target.read_text(encoding="utf-8")
    ids = set(re.findall(r"""\bid\s*=\s*["']?([\w-]+)""", page))
    calls = [c for c in FIGURE_CALL.findall(page) if c[1] in ids]
    interactive = sum(kind != "put" for kind, _ in calls)
    reader = Sections({name for _, name in calls})
    reader.feed(page)
    sections = [s for s in reader.sections if s["text"].strip() or s["figures"]]
    whole = "".join(s["text"] for s in sections)
    script = "cjk" if is_cjk(whole) else "latin"
    problems = []
    figures = chars = 0
    for s in sections:
        size = len(re.sub(r"\s+", "" if script == "cjk" else " ", s["text"]).strip())
        figures, chars = figures + s["figures"], chars + size
        print(f"{s['figures']:>3} figures {size:>5} chars  {s['title']}")
        if not s["figures"]:
            problems.append(f"no figure in section: {s['title']}")
        if size > SECTION_LIMIT[script] * max(1, s["figures"]):
            problems.append(f"{size} chars of prose in section: {s['title']}")
    if not figures:
        problems.append("the page has no figure")
    elif chars / figures > CHARS_PER_FIGURE[script]:
        problems.append(f"{chars / figures:.0f} chars per figure (limit {CHARS_PER_FIGURE[script]})")
    if interactive > MAX_INTERACTIVE:
        problems.append(f"{interactive} interactive figures (limit {MAX_INTERACTIVE})")
    lines = visible(page)
    if is_japanese(page, "".join(lines)):
        problems += wording(lines, sources, known)
        if known:
            print(f"accepted by the author: {', '.join(known)}")
    print(f"{figures} figures ({interactive} interactive), {chars} chars of prose, {script}")
    for p in problems:
        print(f"NG  {p}")
    return 1 if problems else 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("build")
    make.add_argument("page", type=Path)
    make.add_argument("out", type=Path)
    look = commands.add_parser("check")
    look.add_argument("out", type=Path)
    look.add_argument("--source", type=Path, nargs="+", default=[])
    look.add_argument("--known", type=lambda s: [t for t in s.split(",") if t], default=[])
    commands.add_parser("text").add_argument("out", type=Path)
    args = parser.parse_args(argv)
    if args.command == "build":
        return build(args.page, args.out)
    if args.command == "text":
        print("\n".join(visible(args.out.read_text(encoding="utf-8"))))
        return 0
    return check(args.out, args.source, args.known)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
