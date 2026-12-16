"""Compare two fake runtime caches with equal version metadata."""
import subprocess
import sys
import tempfile
from pathlib import Path


with tempfile.TemporaryDirectory() as directory:
    root = Path(directory) / "source"
    cache = Path(directory) / "cache"
    peer = cache / "0.41.0"

    def check(expected):
        result = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("check-distribution.py")),
                                 str(root), str(cache)], capture_output=True, text=True)
        assert result.returncode == expected, result

    for tree in (root, peer):
        if tree == peer:
            check(2)
        for path in (".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "skills/demo/SKILL.md"):
            target = tree / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text('{"version":"0.41.0"}')
    check(0)
    (peer / "skills/demo/SKILL.md").write_text("drift")
    check(1)
    (peer / "skills/demo/SKILL.md").unlink()
    check(1)
