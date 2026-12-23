#!/usr/bin/env python3
"""Build and check a visual brief.

  brief.py build <page.html> <out.html>   inline assets/kit.css and assets/kit.js into one file
  brief.py check <out.html>               fail when prose outweighs the figures

The page marks the two places with <!-- kit.css --> and <!-- kit.js -->.
A figure is an <svg>, or an element that a VB.put("#id", ...) or VB.<figure>("#id", ...) call fills.
Text inside an SVG, a button or a script is not prose.
"""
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


def check(target: Path) -> int:
    page = target.read_text(encoding="utf-8")
    ids = set(re.findall(r"""\bid\s*=\s*["']?([\w-]+)""", page))
    calls = [c for c in FIGURE_CALL.findall(page) if c[1] in ids]
    interactive = sum(kind != "put" for kind, _ in calls)
    reader = Sections({name for _, name in calls})
    reader.feed(page)
    sections = [s for s in reader.sections if s["text"].strip() or s["figures"]]
    whole = "".join(s["text"] for s in sections)
    script = "cjk" if len(re.findall(r"[\u3040-\u30ff\u4e00-\u9fff]", whole)) * 5 > len(whole) else "latin"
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
    print(f"{figures} figures ({interactive} interactive), {chars} chars of prose, {script}")
    for p in problems:
        print(f"NG  {p}")
    return 1 if problems else 0


def main(argv):
    if len(argv) == 3 and argv[0] == "build":
        return build(Path(argv[1]), Path(argv[2]))
    if len(argv) == 2 and argv[0] == "check":
        return check(Path(argv[1]))
    print(__doc__, file=sys.stderr)
    return 0 if argv[:1] in (["-h"], ["--help"]) else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
