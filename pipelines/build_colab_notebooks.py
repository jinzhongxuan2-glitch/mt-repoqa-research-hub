"""Build valid Colab notebooks for gdrive:RepoQA_Research_Hub following the user's
verified RCLONE_CONF_B64 + HF_TOKEN + CPU High-RAM cost-guardrail convention.
"""
from __future__ import annotations

import json
from pathlib import Path


def md_cell(text: str) -> dict:
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": [line + "\n" for line in text.splitlines()],
    }


def code_cell(code: str) -> dict:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [line + "\n" for line in code.splitlines()],
    }


def make_notebook(cells: list[dict]) -> dict:
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "colab": {"provenance": []},
            "kernelspec": {"display_name": "Python 3", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "cells": cells,
    }


BOOTSTRAP_CELL = '''# Cell 2: Bootstrap rclone (from Colab Secret `RCLONE_CONF_B64`) & Sync Control Plane
import base64, os, shutil, subprocess, time
from pathlib import Path

RCLONE_REMOTE = "gdrive"  # @param {type:"string"}
HUB_ROOT = "RepoQA_Research_Hub"  # @param {type:"string"}
WORK_DIR = Path("/content/repoqa_work")
CTRL_DIR = WORK_DIR / "control_plane"
WORK_DIR.mkdir(parents=True, exist_ok=True)
CTRL_DIR.mkdir(parents=True, exist_ok=True)

def get_secret_retry(name: str, retries: int = 3) -> str:
    for attempt in range(1, retries + 1):
        try:
            from google.colab import userdata
            val = userdata.get(name)
            if val:
                return val.strip()
        except Exception as exc:
            print(f"[INFO] Secret `{name}` attempt {attempt}/{retries}: {exc}", flush=True)
            time.sleep(1.5)
    return os.environ.get(name, "").strip()

if not shutil.which("rclone") or not shutil.which("zstd"):
    subprocess.run("apt-get update -qq && apt-get install -y -qq rclone zstd", shell=True, check=True)

rclone_cfg = Path.home() / ".config" / "rclone" / "rclone.conf"
rclone_cfg.parent.mkdir(parents=True, exist_ok=True)

b64 = get_secret_retry("RCLONE_CONF_B64")
if b64:
    rclone_cfg.write_bytes(base64.b64decode(b64))
    print("[OK] Loaded rclone.conf from Colab Secret `RCLONE_CONF_B64`.", flush=True)
elif not rclone_cfg.exists():
    from google.colab import drive
    drive.mount("/content/drive", force_remount=False)
    for cand in [
        Path("/content/drive/MyDrive/AI_Studio_Vault/00_secrets/rclone.conf"),
        Path(f"/content/drive/MyDrive/{HUB_ROOT}/00_control_plane/rclone.conf"),
    ]:
        if cand.exists():
            shutil.copy2(cand, rclone_cfg)
            print(f"[OK] Loaded rclone.conf from {cand}", flush=True)
            break

hf_token = get_secret_retry("HF_TOKEN")
if hf_token:
    os.environ["HF_TOKEN"] = hf_token
    print("[OK] HF_TOKEN loaded.", flush=True)

os.environ["HF_HOME"] = str(WORK_DIR / ".hf_cache")
os.environ["HF_DATASETS_CACHE"] = str(WORK_DIR / ".hf_cache/datasets")

subprocess.run(["rclone", "lsd", f"{RCLONE_REMOTE}:{HUB_ROOT}"], check=True)
subprocess.run(
    ["rclone", "sync", f"{RCLONE_REMOTE}:{HUB_ROOT}/00_control_plane", str(CTRL_DIR), "--fast-list"],
    check=True,
)
print(f"[OK] Control plane synced to {CTRL_DIR}")'''


def build_nb01() -> dict:
    cells = [
        md_cell(
            "# 01 · RepoQA Cloud ETL & Snapshot Harvester (CPU + High-RAM, ~0.1 CU/hr)\n\n"
            "> **COST RULE**: Always switch Colab Runtime to **CPU + High-RAM** (~0.1 CU/hr) before running this notebook!\n"
            "> All heavy datasets live permanently on your **20 TiB Google Drive** (`gdrive:RepoQA_Research_Hub/`).\n\n"
            "**What this notebook does:**\n"
            "1. Pulls all 30 `CodeRepoQA` zips (2.59 GiB / 585,687 multi-turn issues) from Drive to fast `/content` NVMe, runs full multi-turn & `cite/cited_by/fixed_by` ETL, converts to compressed Parquet, and uploads back to `03_processed_lake/canonical/`.\n"
            "2. Fetches commit-pinned **zero-`.git`** source code snapshots (SWE-Explore GitHub Archive mode) for `RepoProbe` (50 recent 2024–2025 repos) and/or `SWE-QA` (15 repos), optionally runs `strip_docs.py` (Code-QA-Bench §3.2), and archives as `.tar.zst` into `02_code_snapshots/`."
        ),
        code_cell(
            '''# Cell 1: Hardware Guardrail + Install Data Engineering Libraries
import shutil, subprocess

if shutil.which("nvidia-smi"):
    gpu = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], text=True
    ).strip()
    print(f"[COST WARNING] GPU detected ({gpu})! Switch to CPU + High-RAM (~0.1 CU/hr) for data ETL & downloads!")
else:
    print("[OK] Running on CPU runtime (~0.1 CU/hr) — optimal for cloud ETL.")

subprocess.run(["pip", "install", "-q", "-U", "duckdb", "polars", "pyarrow", "huggingface_hub", "hf_transfer"], check=True)
print("[OK] duckdb, polars, pyarrow, huggingface_hub installed.")'''
        ),
        code_cell(BOOTSTRAP_CELL),
        code_cell(
            '''# Cell 3: Full 30-Repo CodeRepoQA Cloud ETL (585,687 Multi-Turn Issues -> Streaming Per-Repo Parquet + Merged Parquet on Drive)
import json, shutil, subprocess, sys
from pathlib import Path
import duckdb

MAX_PER_ZIP = 200000  # @param {type:"integer"}  # 200000 covers ALL 585,687 issues across all 30 repos (largest vscode=148,293)
RUN_FULL_CODEREPOQA = True  # @param {type:"boolean"}

if RUN_FULL_CODEREPOQA:
    cr_local = WORK_DIR / "coderepoqa_all_zips"
    cr_local.mkdir(parents=True, exist_ok=True)
    print("[1/4] Pulling 30 CodeRepoQA zips (2.59 GiB) from Google Drive to Colab NVMe...", flush=True)
    subprocess.run(
        ["rclone", "copy", f"{RCLONE_REMOTE}:{HUB_ROOT}/01_raw_sources/CodeRepoQA_gdrive",
         str(cr_local), "--transfers", "16", "--drive-acknowledge-abuse", "--stats-one-line"],
        check=True,
    )
    sys.path.insert(0, str(CTRL_DIR / "pipelines"))
    import etl_normalize

    out_dir = WORK_DIR / "processed_full"
    parts_dir = out_dir / "coderepoqa_parts"
    parts_dir.mkdir(parents=True, exist_ok=True)

    # Stream one zip at a time so RAM stays low and every repo gets its own clean zstd Parquet + global aggregate stats
    agg_stats = {
        "zips_scanned": 0, "total_raw_issues": 0, "multi_turn_ge2": 0,
        "has_cite_edge": 0, "has_cited_by_edge": 0, "has_fixed_by_edge": 0, "has_duplicate_edge": 0,
        "by_year": {}, "by_language": {}, "by_repo": {}, "followup_intent_counts": {},
    }
    con = duckdb.connect()
    zips = sorted(cr_local.glob("*.zip"))
    print(f"[2/4] Processing {len(zips)} repos one-by-one into ZSTD Parquet...", flush=True)

    for zi, zp in enumerate(zips, start=1):
        one_dir = WORK_DIR / "_one_zip"
        if one_dir.exists():
            shutil.rmtree(one_dir)
        one_dir.mkdir()
        shutil.copy2(zp, one_dir / zp.name)
        rows, st = etl_normalize.load_coderepoqa_zips(one_dir, max_per_zip=MAX_PER_ZIP)
        shutil.rmtree(one_dir, ignore_errors=True)

        # Merge stats
        agg_stats["zips_scanned"] += 1
        for k in ("total_raw_issues", "multi_turn_ge2", "has_cite_edge", "has_cited_by_edge", "has_fixed_by_edge", "has_duplicate_edge"):
            agg_stats[k] += st.get(k, 0)
        agg_stats["by_repo"][zp.stem] = st.get("total_raw_issues", 0)
        for dkey in ("by_year", "by_language", "followup_intent_counts"):
            for k, v in (st.get(dkey) or {}).items():
                agg_stats[dkey][k] = agg_stats[dkey].get(k, 0) + v

        # Write compact per-repo Parquet (flatten turns JSON string to guarantee 100% uniform Parquet schema across all 30 repos!)
        tmp_jsonl = out_dir / f"{zp.stem}.tmp.jsonl"
        with tmp_jsonl.open("w", encoding="utf-8") as fh:
            for r in rows:
                flat = {
                    "sample_id": r["sample_id"],
                    "source_benchmark": r["source_benchmark"],
                    "repo_full_name": r["repo_full_name"],
                    "repo_language": r["repo_language"],
                    "event_date": r["event_date"] or "",
                    "recency_bucket": r["recency_bucket"],
                    "is_multi_turn": bool(r["is_multi_turn"]),
                    "num_turns": int(r["num_turns"]),
                    "l1_wh": (r.get("question_taxonomy") or {}).get("l1", "Other"),
                    "labels": (r.get("question_taxonomy") or {}).get("l2", ""),
                    "cite_count": int((r.get("inter_question_links") or {}).get("cite_count", 0)),
                    "cited_by_count": int((r.get("inter_question_links") or {}).get("cited_by_count", 0)),
                    "fixed_by_count": int((r.get("inter_question_links") or {}).get("fixed_by_count", 0)),
                    "duplicate_count": int((r.get("inter_question_links") or {}).get("duplicate_count", 0)),
                    "turns_json": json.dumps(r.get("turns") or [], ensure_ascii=False),
                }
                fh.write(json.dumps(flat, ensure_ascii=False) + "\\n")

        pq_part = parts_dir / f"{zp.stem}.parquet"
        con.execute(f"""
            COPY (
                SELECT * FROM read_json(
                    '{str(tmp_jsonl)}',
                    format='newline_delimited',
                    columns={{
                        'sample_id': 'VARCHAR', 'source_benchmark': 'VARCHAR',
                        'repo_full_name': 'VARCHAR', 'repo_language': 'VARCHAR',
                        'event_date': 'VARCHAR', 'recency_bucket': 'VARCHAR',
                        'is_multi_turn': 'BOOLEAN', 'num_turns': 'INTEGER',
                        'l1_wh': 'VARCHAR', 'labels': 'VARCHAR',
                        'cite_count': 'INTEGER', 'cited_by_count': 'INTEGER',
                        'fixed_by_count': 'INTEGER', 'duplicate_count': 'INTEGER',
                        'turns_json': 'VARCHAR'
                    }}
                )
            ) TO '{str(pq_part)}' (FORMAT PARQUET, COMPRESSION ZSTD)
        """)
        tmp_jsonl.unlink(missing_ok=True)
        zp.unlink(missing_ok=True)
        print(f"  [{zi:02d}/{len(zips)}] {zp.stem}: {len(rows):,} issues -> {pq_part.stat().st_size/1e6:.2f} MB Parquet", flush=True)

    print("[3/4] Merging all 30 Parquet partitions into single unified coderepoqa_full_585k.parquet...", flush=True)
    merged_pq = out_dir / "coderepoqa_full_585k.parquet"
    con.execute(f"""
        COPY (SELECT * FROM read_parquet('{str(parts_dir)}/*.parquet'))
        TO '{str(merged_pq)}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    (out_dir / "coderepoqa_full_30repo_stats.json").write_text(
        json.dumps(agg_stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[OK] FULL 30-REPO CODEREPOQA: {agg_stats['total_raw_issues']:,} issues -> {merged_pq.stat().st_size/1e6:.1f} MB ZSTD Parquet!", flush=True)

    print("[4/4] Uploading full Parquet + stats to Google Drive...", flush=True)
    subprocess.run(
        ["rclone", "copyto", str(merged_pq), f"{RCLONE_REMOTE}:{HUB_ROOT}/03_processed_lake/canonical/coderepoqa_full_585k.parquet",
         "--drive-chunk-size", "64M", "--timeout", "30s", "--stats-one-line", "-v"],
        check=True,
    )
    subprocess.run(
        ["rclone", "copyto", str(out_dir / "coderepoqa_full_30repo_stats.json"), f"{RCLONE_REMOTE}:{HUB_ROOT}/03_processed_lake/profiles/coderepoqa_full_30repo_stats.json", "-v"],
        check=True,
    )
    shutil.rmtree(cr_local, ignore_errors=True)
    shutil.rmtree(parts_dir, ignore_errors=True)
    merged_pq.unlink(missing_ok=True)
    print("[DONE CELL 3] Full 585k CodeRepoQA Parquet & 30-repo stats safely archived on Google Drive!", flush=True)'''
        ),
        code_cell(
            '''# Cell 4: Harvest Commit-Pinned Zero-.git Code Snapshots + Code-Only Stripped Mirrors -> Google Drive
import json, subprocess, sys
from pathlib import Path

BENCHMARK_TARGET = "SWE-QA"  # @param ["SWE-QA", "RepoProbe", "BOTH"]
LIMIT_REPOS = 15  # @param {type:"integer"}
ALSO_STRIP_DOCS = True  # @param {type:"boolean"}
GITHUB_TOKEN = ""  # @param {type:"string"}  # Optional PAT to raise GitHub API rate limit from 60/hr to 5000/hr

if GITHUB_TOKEN:
    os.environ["GITHUB_TOKEN"] = GITHUB_TOKEN

sys.path.insert(0, str(CTRL_DIR / "pipelines"))
import fetch_snapshot, strip_docs

raw_gh = WORK_DIR / "raw_gh_meta"
subprocess.run(
    ["rclone", "copy", f"{RCLONE_REMOTE}:{HUB_ROOT}/01_raw_sources/github_repos/SWE-QA-Bench/repo_commit.txt",
     str(raw_gh / "SWE-QA-Bench")], check=False
)
subprocess.run(
    ["rclone", "copy", f"{RCLONE_REMOTE}:{HUB_ROOT}/01_raw_sources/github_repos/RepoProbe/repos_info.json",
     str(raw_gh / "RepoProbe")], check=False
)

targets = []
if BENCHMARK_TARGET in ("SWE-QA", "BOTH"):
    rc = raw_gh / "SWE-QA-Bench" / "repo_commit.txt"
    if rc.exists():
        for ln in rc.read_text().splitlines():
            ps = ln.strip().split()
            if len(ps) >= 2:
                slug = "/".join(ps[0].rstrip("/").split("/")[-2:])
                targets.append((slug, ps[1]))

if BENCHMARK_TARGET in ("RepoProbe", "BOTH"):
    ri = raw_gh / "RepoProbe" / "repos_info.json"
    if ri.exists():
        for entry in json.loads(ri.read_text()):
            sha = ((entry.get("snapshot") or {}).get("git") or {}).get("head")
            if entry.get("name") and sha:
                targets.append((entry["name"], sha))

snap_root = WORK_DIR / "snapshots"
strip_root = WORK_DIR / "stripped"
snap_root.mkdir(parents=True, exist_ok=True)
strip_root.mkdir(parents=True, exist_ok=True)

for slug, sha in targets[:LIMIT_REPOS]:
    try:
        sp = fetch_snapshot.fetch_snapshot(slug, sha, snap_root)
        tar_zst = snap_root / f"{sp.name}.tar.zst"
        subprocess.run(["tar", "-I", "zstd -T0 -3", "-cf", str(tar_zst), "-C", str(snap_root), sp.name], check=True)
        subprocess.run(
            ["rclone", "copyto", str(tar_zst), f"{RCLONE_REMOTE}:{HUB_ROOT}/02_code_snapshots/{tar_zst.name}"],
            check=True,
        )
        if ALSO_STRIP_DOCS:
            dp = strip_root / sp.name
            st = strip_docs.strip_repo(sp, dp)
            strip_zst = strip_root / f"{sp.name}.code_only.tar.zst"
            subprocess.run(["tar", "-I", "zstd -T0 -3", "-cf", str(strip_zst), "-C", str(strip_root), dp.name], check=True)
            subprocess.run(
                ["rclone", "copyto", str(strip_zst), f"{RCLONE_REMOTE}:{HUB_ROOT}/03_processed_lake/stripped_code_only/{strip_zst.name}"],
                check=True,
            )
            shutil.rmtree(dp, ignore_errors=True)
            strip_zst.unlink(missing_ok=True)
            print(f"  [STRIP OK] {sp.name}: {st}")
        shutil.rmtree(sp, ignore_errors=True)
        tar_zst.unlink(missing_ok=True)
    except Exception as exc:
        print(f"[WARN] Failed {slug}@{sha[:10]}: {exc}")

print("[DONE] Snapshot harvesting complete.")'''
        ),
    ]
    return make_notebook(cells)


def build_nb02() -> dict:
    cells = [
        md_cell(
            "# 02 · RepoQA Experiment & Multi-Turn Construction Workbench (Cloud Drive Backed)\n\n"
            "**Runtime Selection Guide:**\n"
            "- API evaluation (GPT / Claude / DeepSeek) & DuckDB data exploration → **CPU + High-RAM** (~0.1 CU/hr)\n"
            "- Open-weight embedders / SWE-Pruner / LaMR / 7B–14B models → **NVIDIA L4 (24GB)** (~2–3 CU/hr)\n"
            "- Large 32B–70B open coder models / vLLM / LoRA training → **NVIDIA G4 RTX PRO 6000 (96GB)** (~9–10 CU/hr)"
        ),
        code_cell(
            '''# Cell 1: Inspect Runtime & Install Core Packages
import shutil, subprocess

if shutil.which("nvidia-smi"):
    print(subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], text=True).strip())
else:
    print("[CPU Runtime] Ideal for DuckDB analytics & external API evaluation.")

subprocess.run(["pip", "install", "-q", "-U", "duckdb", "polars", "pyarrow", "openai", "httpx", "pyyaml"], check=True)
print("[OK] Workbench packages ready.")'''
        ),
        code_cell(BOOTSTRAP_CELL),
        code_cell(
            '''# Cell 3: Sync Canonical Processed Lake from Google Drive & Run DuckDB 4D Exploration
import duckdb, subprocess
from pathlib import Path

LAKE_DIR = WORK_DIR / "processed_lake"
LAKE_DIR.mkdir(parents=True, exist_ok=True)
subprocess.run(
    ["rclone", "sync", f"{RCLONE_REMOTE}:{HUB_ROOT}/03_processed_lake/canonical",
     str(LAKE_DIR / "canonical"), "--fast-list", "--stats-one-line"],
    check=True,
)
subprocess.run(
    ["rclone", "sync", f"{RCLONE_REMOTE}:{HUB_ROOT}/03_processed_lake/profiles",
     str(LAKE_DIR / "profiles"), "--fast-list"],
    check=True,
)

con = duckdb.connect()
single_jsonl = str(LAKE_DIR / "canonical" / "all_single_turn.canonical.jsonl")
print("=== Live DuckDB Summary of Normalized Single-Turn Benchmarks ===")
print(con.execute(f"""
    SELECT source_benchmark,
           COUNT(*) AS n_samples,
           COUNT(DISTINCT repo_full_name) AS n_repos,
           COUNT(DISTINCT repo_language) AS n_langs,
           SUM(CASE WHEN commit_sha IS NOT NULL THEN 1 ELSE 0 END) AS pinned_commits
    FROM read_json_auto('{single_jsonl}', maximum_object_size=16777216)
    GROUP BY 1
    ORDER BY 2 DESC
""").fetchdf().to_string(index=False))'''
        ),
        code_cell(
            '''# Cell 4: Preview Sample Records (RepoProbe Checklist, SWE-QA Evidence, SWE-Atlas Multi-Part, CodeRepoQA Multi-Turn)
import json
from pathlib import Path

for fname in ["repoprobe.canonical.jsonl", "swe_qa.canonical.jsonl", "swe_atlas_qa.canonical.jsonl", "coderepoqa_multiturn_sample.canonical.jsonl"]:
    p = LAKE_DIR / "canonical" / fname
    if p.exists():
        first = json.loads(p.open(encoding="utf-8").readline())
        print(f"\\n--- {fname} ---")
        print("  id:", first.get("sample_id"), "| repo:", first.get("repo_full_name"),
              "| lang:", first.get("repo_language"), "| recency:", first.get("recency_bucket"),
              "| turns:", first.get("num_turns"))
        print("  taxonomy:", first.get("question_taxonomy"), "| links:", first.get("inter_question_links"))'''
        ),
    ]
    return make_notebook(cells)


def main() -> None:
    nb_dir = Path(__file__).resolve().parent.parent / "colab_notebooks"
    nb_dir.mkdir(parents=True, exist_ok=True)
    for name, builder in [
        ("01_repoqa_cloud_etl_cpu.ipynb", build_nb01),
        ("02_repoqa_eval_workbench.ipynb", build_nb02),
    ]:
        out_p = nb_dir / name
        out_p.write_text(json.dumps(builder(), ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[OK] Built {out_p} ({out_p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
