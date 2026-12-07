#!/usr/bin/env python3
"""Diff the local tree against what is on GitHub and print what to push (stateless; no manifest file).

  python3 tools/deploy_manifest.py --target source   # repo files -> branch main
  python3 tools/deploy_manifest.py --target site     # docs/ contents -> branch gh-pages (docs/ is the root there)

Remote state is read from GitHub's public API (no token needed). Local files are compared by git blob SHA-1.
Output (stdout, JSON): {"branch": ..., "chunks": [[{"path","content":"$file:/abs"} x<=4], ...], "deleted": [paths]}
  - push each chunk with one push_files call (the tool layer allows at most 4 "$file:" args per call), SEQUENTIALLY.
  - remove each path in "deleted" with delete_file, SEQUENTIALLY (one file per call).
  - an empty chunks + deleted list means that branch is already up to date.
"""
import argparse, fnmatch, hashlib, json, sys, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "spoobjw/mattress-drop"
ap = argparse.ArgumentParser()
ap.add_argument("--target", choices=["source", "site"], required=True)
args = ap.parse_args()

ign = [l.strip() for l in (ROOT / ".gitignore").read_text().splitlines() if l.strip() and not l.startswith("#")]


def ignored(rel):
    for p in ign:
        if p.endswith("/") and (rel.startswith(p) or ("/" + p) in ("/" + rel)):
            return True
        if fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(Path(rel).name, p):
            return True
    return rel.startswith(".git/")


def blob_sha(b):
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


if args.target == "source":
    base, branch = ROOT, "main"
    accept = lambda rel: not ignored(rel)
else:
    base, branch = ROOT / "docs", "gh-pages"
    accept = lambda rel: True

local = {}
for f in sorted(base.rglob("*")):
    if f.is_file():
        rel = f.relative_to(base).as_posix()
        if accept(rel):
            local[rel] = blob_sha(f.read_bytes())

try:
    with urllib.request.urlopen(f"https://api.github.com/repos/{REPO}/git/trees/{branch}?recursive=1") as r:
        data = json.load(r)
except urllib.error.HTTPError as e:  # branch missing (first deploy): treat remote as empty
    if e.code not in (404, 409):
        raise
    data = {"tree": []}
assert not data.get("truncated"), "remote tree truncated"
remote = {t["path"]: t["sha"] for t in data["tree"] if t["type"] == "blob"}

changed = [p for p in local if remote.get(p) != local[p]]
deleted = [p for p in remote if p not in local]
files = [{"path": p, "content": f"$file:{base / p}"} for p in changed]
chunks = [files[i:i + 4] for i in range(0, len(files), 4)]
print(json.dumps({"branch": branch, "chunks": chunks, "deleted": deleted}))
print(f"# {args.target} -> {branch}: {len(changed)} to push in {len(chunks)} chunk(s), {len(deleted)} to delete", file=sys.stderr)
