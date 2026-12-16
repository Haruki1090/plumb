"""Compare same-version runtime files without trusting cache metadata or executing either copy."""
import argparse
import hashlib
import json
from pathlib import Path


def inventory(root):
    files = {}
    for name in ("SKILL.md", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json",
                 "agents", ".codex/config.toml", ".codex/agents", "bin", "docs", "hooks", "playbooks", "principles",
                 "scripts", "skills"):
        source = root / name
        for path in source.rglob("*") if source.is_dir() else [source]:
            if "__pycache__" in path.parts or path.name in (".DS_Store", ".in_use") or path.suffix == ".pyc":
                continue
            if path.is_file():
                files[path.relative_to(root)] = hashlib.sha256(path.read_bytes()).digest()
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("peer_cache", type=Path, help="other runtime's plumb/plumb cache directory")
    args = parser.parse_args()
    version = json.loads((args.root / ".claude-plugin/plugin.json").read_text())["version"]
    if not version or Path(version).name != version or version in (".", ".."):
        parser.error("invalid version")
    peer = args.peer_cache / version
    if not peer.is_dir():
        print(f"no peer cache for {version}")
        return 2
    a, b = inventory(args.root), inventory(peer)
    changes = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
    if changes:
        print(f"{version} differs in {len(changes)} files, first: {changes[0]}")
        return 1
    print(f"{version} matches across {len(a)} runtime files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
