"""Ingest Tier-1/Tier-2 lightweight GitHub repos and HuggingFace Parquet datasets
into E:\\tmp\\repoqa_stage and sync directly to Google Drive (gdrive:RepoQA_Research_Hub).
Never writes heavy datasets or HF caches to C:.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

RCLONE_FALLBACK = (
    "rclone"
    r"\Rclone.Rclone_Microsoft.Winget.Source_8wekyb3d8bbwe"
    r"\rclone-v1.76.0-windows-amd64\rclone.exe"
)


def find_rclone() -> str:
    found = shutil.which("rclone")
    if found:
        return found
    if Path(RCLONE_FALLBACK).exists():
        return RCLONE_FALLBACK
    raise FileNotFoundError("rclone not found on PATH or WinGet location")


def run(cmd: list[str], env: dict | None = None, check: bool = True) -> int:
    print(f"$ {' '.join(cmd)}", flush=True)
    proc = subprocess.run(cmd, env=env, check=False)
    if check and proc.returncode != 0:
        raise RuntimeError(f"Command failed (exit={proc.returncode}): {' '.join(cmd)}")
    return proc.returncode


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--config",
        default=str(Path(__file__).resolve().parent.parent / "configs" / "dataset_sources.json"),
    )
    parser.add_argument("--skip-upload", action="store_true")
    parser.add_argument("--pull-coderepoqa-pilot", action="store_true")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    hub_remote = cfg["hub_remote"]
    stage = Path(cfg["staging_dir"])
    gh_dir = stage / "github_repos"
    hf_dir = stage / "hf_parquet"
    cr_dir = stage / "coderepoqa_pilot"
    hf_cache = stage / ".hf_cache"
    for d in (gh_dir, hf_dir, cr_dir, hf_cache):
        d.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["HF_HOME"] = str(hf_cache)
    env["HF_DATASETS_CACHE"] = str(hf_cache / "datasets")
    env["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

    rclone = find_rclone()

    # 1. Shallow clone Tier-1/2 GitHub repos (strip .git to keep uploads crisp & fast)
    print("\n=== [1/3] Shallow-cloning GitHub repos ===", flush=True)
    git_proxy_args: list[str] = []
    if env.get("HTTP_PROXY"):
        git_proxy_args.extend(["-c", f"http.proxy={env['HTTP_PROXY']}"])
    if env.get("HTTPS_PROXY"):
        git_proxy_args.extend(["-c", f"https.proxy={env['HTTPS_PROXY']}"])

    for item in cfg["github_repos"]:
        target = gh_dir / item["id"]
        if target.exists() and any(target.iterdir()):
            print(f"[SKIP] {item['id']} already staged at {target}", flush=True)
            continue
        run(["git", *git_proxy_args, "clone", "--depth", "1", item["url"], str(target)], env=env)
        git_meta = target / ".git"
        if git_meta.exists():
            # Record HEAD sha before removing .git so provenance is preserved
            sha = subprocess.check_output(
                ["git", "-C", str(target), "rev-parse", "HEAD"], text=True
            ).strip()
            (target / "_CLONED_HEAD_SHA.txt").write_text(
                f"repo={item['repo']}\nhead={sha}\n", encoding="utf-8"
            )
            # Remove .git to keep Drive clean and small
            def _rm_readonly(func, path, _exc):
                os.chmod(path, 0o777)
                func(path)
            shutil.rmtree(git_meta, onerror=_rm_readonly)
            print(f"[OK] {item['id']} @ {sha[:10]} (stripped .git)", flush=True)

    # 2. Download lightweight HF datasets
    print("\n=== [2/3] Downloading lightweight HuggingFace datasets ===", flush=True)
    from huggingface_hub import hf_hub_download, snapshot_download

    for ds in cfg["hf_datasets"]:
        ds_out = hf_dir / ds["id"]
        ds_out.mkdir(parents=True, exist_ok=True)
        if ds.get("load_parquet_api"):
            # Download auto-converted parquet via datasets-server or snapshot README
            import urllib.request
            try:
                api_url = f"https://datasets-server.huggingface.co/parquet?dataset={ds['repo_id']}"
                req = urllib.request.Request(api_url, headers={"User-Agent": "RepoQAHub/1.0"})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    pinfo = json.loads(resp.read().decode("utf-8"))
                for pf in pinfo.get("parquet_files", []):
                    fname = f"{pf['config']}_{pf['split']}_{pf['filename']}"
                    dest = ds_out / fname
                    if not dest.exists():
                        print(f"  downloading {ds['repo_id']} -> {fname} ({pf.get('size',0)} bytes)", flush=True)
                        urllib.request.urlretrieve(pf["url"], dest)
            except Exception as exc:
                print(f"[WARN] Parquet API failed for {ds['repo_id']}: {exc}", flush=True)
        elif ds.get("files"):
            for fn in ds["files"]:
                dest_check = ds_out / fn
                if dest_check.exists():
                    continue
                hf_hub_download(
                    repo_id=ds["repo_id"],
                    repo_type="dataset",
                    filename=fn,
                    local_dir=str(ds_out),
                    cache_dir=str(hf_cache),
                )
        else:
            if not any(ds_out.iterdir()):
                snapshot_download(
                    repo_id=ds["repo_id"],
                    repo_type="dataset",
                    local_dir=str(ds_out),
                    cache_dir=str(hf_cache),
                )
        print(f"[OK] HF {ds['id']} ready in {ds_out}", flush=True)

    # 3. Upload staged raw sources to Google Drive
    #    Smart Drive rule: repos with >150 files are packed as single .tar.gz to avoid Drive API per-file throttling
    if not args.skip_upload:
        import tarfile
        print("\n=== [3/3] Syncing raw sources to Google Drive ===", flush=True)
        arch_dir = stage / "github_repos_archives"
        arch_dir.mkdir(parents=True, exist_ok=True)
        for repo_d in sorted(p for p in gh_dir.iterdir() if p.is_dir()):
            n_files = sum(len(fs) for _, _, fs in os.walk(repo_d))
            if n_files > 150:
                tgz = arch_dir / f"{repo_d.name}.tar.gz"
                if not tgz.exists():
                    print(f"[TAR] {repo_d.name} ({n_files} files) -> {tgz.name}", flush=True)
                    with tarfile.open(tgz, "w:gz", compresslevel=6) as tf:
                        tf.add(repo_d, arcname=repo_d.name)
            else:
                run([
                    rclone, "copy", str(repo_d), f"{hub_remote}/01_raw_sources/github_repos/{repo_d.name}",
                    "--transfers", "12", "--stats-one-line",
                ])
        if any(arch_dir.iterdir()):
            run([
                rclone, "copy", str(arch_dir), f"{hub_remote}/01_raw_sources/github_repos_archives",
                "--transfers", "4", "--stats-one-line", "-v",
            ])
        run([
            rclone, "copy", str(hf_dir), f"{hub_remote}/01_raw_sources/hf_parquet",
            "--transfers", "8", "--stats-one-line", "-v",
        ])

    # 4. Optionally pull compact CodeRepoQA pilot zips (5 languages, ~75 MB total) from OUR Drive hub for immediate ETL profiling
    if args.pull_coderepoqa_pilot:
        print("\n=== Pulling compact 5-language CodeRepoQA pilot zips from gdrive: ===", flush=True)
        for zname in cfg["coderepoqa_pilot_zips"]:
            dest = cr_dir / zname
            if dest.exists() and dest.stat().st_size > 0:
                print(f"[SKIP] {zname} already staged", flush=True)
                continue
            run([
                rclone, "copyto",
                f"{hub_remote}/01_raw_sources/CodeRepoQA_gdrive/{zname}",
                str(dest),
                "--stats-one-line",
            ])

    print("\n[DONE] Stage 1 ingestion finished cleanly.", flush=True)


if __name__ == "__main__":
    main()
