"""Commit-pinned, zero-.git repository snapshot fetcher (inspired by SWE-Explore).

Downloads repository source code at an exact commit SHA via GitHub Archive Tarball API
so that:
  1. Disk footprint is ~10x smaller than full `git clone`;
  2. Zero `.git` history is shipped — eliminating future-commit/solution leakage.
"""
from __future__ import annotations

import argparse
import io
import os
import tarfile
import urllib.request
from pathlib import Path


def fetch_snapshot(repo_full_name: str, commit_sha: str, out_root: Path, token: str | None = None) -> Path:
    owner, repo = repo_full_name.strip().split("/", 1)
    short_sha = commit_sha.strip()[:12]
    dest = out_root / f"{owner}__{repo}@{short_sha}"
    if dest.exists() and any(dest.iterdir()):
        print(f"[SKIP] Snapshot already exists: {dest}")
        return dest

    sha = commit_sha.strip()
    tok = token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    # Prefer github.com web archive URL (not subject to 60/hr unauthenticated REST API limits on shared Colab IPs)
    urls = [
        (f"https://github.com/{owner}/{repo}/archive/{sha}.tar.gz", {"User-Agent": "RepoQAHub-SnapshotFetcher/1.0"}),
        (f"https://api.github.com/repos/{owner}/{repo}/tarball/{sha}", {"User-Agent": "RepoQAHub-SnapshotFetcher/1.0", "Accept": "application/vnd.github+json"}),
    ]
    if tok:
        urls[1][1]["Authorization"] = f"Bearer {tok}"

    print(f"[FETCH] {repo_full_name}@{short_sha} -> {dest}", flush=True)
    raw = None
    last_err = None
    for url, headers in urls:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=180) as resp:
                raw = resp.read()
            break
        except Exception as exc:
            last_err = exc
            print(f"  [RETRY] {url} failed ({exc}); trying fallback...", flush=True)
    if raw is None:
        raise RuntimeError(f"All archive download attempts failed for {repo_full_name}@{sha}: {last_err}")

    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tf:
        members = tf.getmembers()
        if not members:
            raise RuntimeError(f"Empty tarball returned for {repo_full_name}@{commit_sha}")
        prefix = members[0].name.split("/")[0] + "/"
        for m in members:
            if not m.name.startswith(prefix):
                continue
            rel = m.name[len(prefix):]
            if not rel or rel == ".git" or rel.startswith(".git/"):
                continue
            # Path traversal guard
            target = (dest / rel).resolve()
            if not str(target).startswith(str(dest.resolve())):
                continue
            if m.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif m.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                src = tf.extractfile(m)
                if src is not None:
                    target.write_bytes(src.read())

    (dest / "_SNAPSHOT_META.txt").write_text(
        f"repo={repo_full_name}\ncommit={commit_sha}\ngit_stripped=true\n",
        encoding="utf-8",
    )
    print(f"[OK] Extracted {dest} ({len(raw) / 1e6:.2f} MB compressed)")
    return dest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="owner/repo")
    ap.add_argument("--commit", required=True, help="commit SHA")
    ap.add_argument("--out", required=True, help="Output root directory")
    args = ap.parse_args()
    fetch_snapshot(args.repo, args.commit, Path(args.out))


if __name__ == "__main__":
    main()
