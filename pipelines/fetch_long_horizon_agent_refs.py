"""Fetch real raw task files for 2 representative general/NLP long-horizon multi-step agent benchmarks:
1. BFCL v3/v4 Multi-Turn (Berkeley Function Calling Leaderboard, ShishirPatil/gorilla)
   - multi_turn_base, multi_turn_miss_func, multi_turn_miss_param, multi_turn_long_context
   - plus ground-truth multi-turn action chains (`possible_answer`)
2. tau-bench (Sierra Research, sierra-research/tau-bench)
   - retail/tasks_test.py (115 tasks) and airline/tasks_test.py (50 tasks)
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any


def make_opener() -> urllib.request.OpenerDirector:
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or os.environ.get("HTTP_PROXY")
    if not proxy:
        proxy = "http://127.0.0.1:17891"
    return urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))


def get_text(opener: urllib.request.OpenerDirector, url: str, timeout: int = 45) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "RepoQA-Research-Hub/1.0"})
    with opener.open(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"E:\tmp\phase2_stage\agent_refs")
    out_dir.mkdir(parents=True, exist_ok=True)
    opener = make_opener()
    manifest: dict[str, Any] = {"BFCL_MultiTurn": {}, "tau_bench": {}}

    # 1. Discover exact BFCL multi_turn filenames in gorilla repo (v3 or v4)
    try:
        api_url = "https://api.github.com/repos/ShishirPatil/gorilla/contents/berkeley-function-call-leaderboard/bfcl_eval/data"
        items = json.loads(get_text(opener, api_url, timeout=30))
        mt_files = [x for x in items if "multi_turn" in x.get("name", "") and x.get("name", "").endswith(".json")]
        for fobj in mt_files:
            name = fobj["name"]
            raw_url = fobj["download_url"]
            txt = get_text(opener, raw_url, timeout=60)
            (out_dir / name).write_text(txt, encoding="utf-8")
            n_lines = len([l for l in txt.splitlines() if l.strip()])
            manifest["BFCL_MultiTurn"][name] = {"url": raw_url, "bytes": len(txt), "lines": n_lines}
            print(f"[OK] BFCL data: {name} ({n_lines} items, {len(txt):,} bytes)", flush=True)

        # Also fetch matching possible_answer files for exact multi-step ground-truth calls
        ans_api = "https://api.github.com/repos/ShishirPatil/gorilla/contents/berkeley-function-call-leaderboard/bfcl_eval/data/possible_answer"
        ans_items = json.loads(get_text(opener, ans_api, timeout=30))
        mt_ans = [x for x in ans_items if "multi_turn" in x.get("name", "") and x.get("name", "").endswith(".json")]
        ans_dir = out_dir / "bfcl_possible_answer"
        ans_dir.mkdir(exist_ok=True)
        for fobj in mt_ans:
            name = fobj["name"]
            raw_url = fobj["download_url"]
            txt = get_text(opener, raw_url, timeout=60)
            (ans_dir / name).write_text(txt, encoding="utf-8")
            n_lines = len([l for l in txt.splitlines() if l.strip()])
            manifest["BFCL_MultiTurn"][f"possible_answer/{name}"] = {"url": raw_url, "bytes": len(txt), "lines": n_lines}
            print(f"[OK] BFCL answer: {name} ({n_lines} items)", flush=True)
    except Exception as exc:
        manifest["BFCL_MultiTurn"]["error"] = str(exc)
        print(f"[WARN] BFCL fetch failed: {exc}", flush=True)

    # 2. Fetch tau-bench retail & airline tasks_test.py (plus wiki policy summaries)
    tau_targets = [
        ("tau_retail_tasks_test.py", "https://raw.githubusercontent.com/sierra-research/tau-bench/main/tau_bench/envs/retail/tasks_test.py"),
        ("tau_airline_tasks_test.py", "https://raw.githubusercontent.com/sierra-research/tau-bench/main/tau_bench/envs/airline/tasks_test.py"),
        ("tau_retail_wiki.md", "https://raw.githubusercontent.com/sierra-research/tau-bench/main/tau_bench/envs/retail/wiki.md"),
        ("tau_airline_wiki.md", "https://raw.githubusercontent.com/sierra-research/tau-bench/main/tau_bench/envs/airline/wiki.md"),
    ]
    for fname, url in tau_targets:
        try:
            txt = get_text(opener, url, timeout=45)
            (out_dir / fname).write_text(txt, encoding="utf-8")
            manifest["tau_bench"][fname] = {"url": url, "bytes": len(txt)}
            print(f"[OK] tau-bench: {fname} ({len(txt):,} bytes)", flush=True)
        except Exception as exc:
            manifest["tau_bench"][fname] = {"error": str(exc)}
            print(f"[WARN] tau-bench {fname} failed: {exc}", flush=True)

    (out_dir / "agent_refs_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("\n[DONE] Agent long-horizon refs manifest written.")


if __name__ == "__main__":
    main()
