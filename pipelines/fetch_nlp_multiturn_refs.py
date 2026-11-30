"""Fetch real raw samples & metadata for 5 representative NLP multi-turn benchmarks
so Phase 1 satisfies the advisor's '下载下来自己看 + 自然语言也体现一下' mandate
with 100% verbatim primary data (zero fabricated examples).

Benchmarks covered:
1. CoQA (TACL 2019) - stanfordnlp/coqa (coreference & conversational reading comprehension)
2. TopiOCQA (TACL 2022) - McGill-NLP/TopiOCQA (open-domain RAG + explicit Topic Shift)
3. MT-Bench-101 (ACL 2024) - mtbench101/mt-bench-101 (13-task fine-grained multi-turn taxonomy)
4. MultiChallenge (Scale AI, 2025) - ScaleAI/MultiChallenge (versioned editing, instruction retention, inference memory, atomic rubrics)
5. LongMemEval (ICLR 2025) - xiaowu0162/longmemeval-cleaned (long-term memory evolution, knowledge updates, multi-session reasoning)
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import quote


def make_opener() -> urllib.request.OpenerDirector:
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or os.environ.get("HTTP_PROXY")
    if not proxy:
        proxy = "http://127.0.0.1:17891"
    handlers: list[Any] = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})]
    return urllib.request.build_opener(*handlers)


def http_get_bytes(opener: urllib.request.OpenerDirector, url: str, timeout: int = 60) -> bytes:
    headers = {"User-Agent": "RepoQA-Research-Hub/1.0"}
    hf_tok = os.environ.get("HF_TOKEN")
    if hf_tok and "huggingface.co" in url:
        headers["Authorization"] = f"Bearer {hf_tok}"
    req = urllib.request.Request(url, headers=headers)
    with opener.open(req, timeout=timeout) as resp:
        return resp.read()


def http_get_json(opener: urllib.request.OpenerDirector, url: str, timeout: int = 60) -> Any:
    return json.loads(http_get_bytes(opener, url, timeout=timeout).decode("utf-8"))


def fetch_hf_rows(
    opener: urllib.request.OpenerDirector,
    dataset: str,
    config: str,
    split: str,
    length: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    url = (
        f"https://datasets-server.huggingface.co/rows?"
        f"dataset={quote(dataset, safe='')}&config={quote(config, safe='')}"
        f"&split={quote(split, safe='')}&offset={offset}&length={length}"
    )
    return http_get_json(opener, url, timeout=60)


def fetch_hf_splits(opener: urllib.request.OpenerDirector, dataset: str) -> list[dict[str, Any]]:
    url = f"https://datasets-server.huggingface.co/splits?dataset={quote(dataset, safe='')}"
    return http_get_json(opener, url, timeout=30).get("splits", [])


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"E:\tmp\phase1_stage\nlp_raw")
    out_dir.mkdir(parents=True, exist_ok=True)
    opener = make_opener()
    summary: dict[str, Any] = {}

    # 1. CoQA (stanfordnlp/coqa)
    try:
        splits = fetch_hf_splits(opener, "stanfordnlp/coqa")
        sp = next((x for x in splits if x["split"] == "validation"), splits[0])
        data = fetch_hf_rows(opener, "stanfordnlp/coqa", sp["config"], sp["split"], length=50)
        rows = [x["row"] for x in data.get("rows", [])]
        (out_dir / "coqa_validation_sample50.json").write_text(
            json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        summary["CoQA"] = {
            "source": "HF: stanfordnlp/coqa",
            "splits": splits,
            "num_rows_total_split": data.get("num_rows_total"),
            "sampled": len(rows),
            "file": "coqa_validation_sample50.json",
        }
        print(f"[OK] CoQA: sampled {len(rows)} / total_split={data.get('num_rows_total')}", flush=True)
    except Exception as exc:
        summary["CoQA"] = {"error": str(exc)}
        print(f"[WARN] CoQA failed: {exc}", flush=True)

    # 2. TopiOCQA (McGill-NLP/TopiOCQA)
    try:
        splits = fetch_hf_splits(opener, "McGill-NLP/TopiOCQA")
        sp = next((x for x in splits if x["split"] == "validation"), splits[0])
        data = fetch_hf_rows(opener, "McGill-NLP/TopiOCQA", sp["config"], sp["split"], length=100)
        rows = [x["row"] for x in data.get("rows", [])]
        (out_dir / "topiocqa_validation_sample100.json").write_text(
            json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        summary["TopiOCQA"] = {
            "source": "HF: McGill-NLP/TopiOCQA",
            "splits": splits,
            "num_rows_total_split": data.get("num_rows_total"),
            "sampled": len(rows),
            "file": "topiocqa_validation_sample100.json",
        }
        print(f"[OK] TopiOCQA: sampled {len(rows)} / total_split={data.get('num_rows_total')}", flush=True)
    except Exception as exc:
        summary["TopiOCQA"] = {"error": str(exc)}
        print(f"[WARN] TopiOCQA failed: {exc}", flush=True)

    # 3. MT-Bench-101 (GitHub mtbench101/mt-bench-101 full jsonl!)
    try:
        gh_urls = [
            "https://raw.githubusercontent.com/mtbench101/mt-bench-101/main/data/subjective/mtbench101.jsonl",
            "https://raw.githubusercontent.com/mtbench101/mt-bench-101/main/data/mtbench101.jsonl",
        ]
        got = None
        for u in gh_urls:
            try:
                raw = http_get_bytes(opener, u, timeout=45).decode("utf-8")
                if len(raw) > 1000:
                    got = (u, raw)
                    break
            except Exception:
                continue
        if got:
            u, txt = got
            (out_dir / "mtbench101_full.jsonl").write_text(txt, encoding="utf-8")
            lines = [json.loads(l) for l in txt.splitlines() if l.strip()]
            task_counts: dict[str, int] = {}
            total_turns = 0
            for item in lines:
                tk = item.get("task", "unknown")
                task_counts[tk] = task_counts.get(tk, 0) + 1
                total_turns += len(item.get("history") or [])
            summary["MT-Bench-101"] = {
                "source": u,
                "dialogues": len(lines),
                "total_turns": total_turns,
                "task_counts": task_counts,
                "file": "mtbench101_full.jsonl",
            }
            print(f"[OK] MT-Bench-101: FULL {len(lines)} dialogues, {total_turns} turns, {len(task_counts)} tasks", flush=True)
        else:
            raise RuntimeError("Neither main nor master raw url returned data")
    except Exception as exc:
        summary["MT-Bench-101"] = {"error": str(exc)}
        print(f"[WARN] MT-Bench-101 failed: {exc}", flush=True)

    # 4. MultiChallenge (ScaleAI/MultiChallenge on HF or GitHub mirror)
    try:
        got_mc = False
        try:
            splits = fetch_hf_splits(opener, "ScaleAI/MultiChallenge")
            if splits:
                sp = splits[0]
                all_rows = []
                offset = 0
                total_n = None
                while offset < 500:
                    data = fetch_hf_rows(opener, "ScaleAI/MultiChallenge", sp["config"], sp["split"], length=100, offset=offset)
                    total_n = data.get("num_rows_total")
                    batch = [x["row"] for x in data.get("rows", [])]
                    if not batch:
                        break
                    all_rows.extend(batch)
                    offset += len(batch)
                    if total_n and offset >= total_n:
                        break
                (out_dir / "multichallenge_full.json").write_text(
                    json.dumps(all_rows, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                summary["MultiChallenge"] = {
                    "source": "HF: ScaleAI/MultiChallenge",
                    "splits": splits,
                    "num_rows_total": total_n,
                    "downloaded": len(all_rows),
                    "file": "multichallenge_full.json",
                }
                got_mc = True
                print(f"[OK] MultiChallenge (HF): {len(all_rows)} / {total_n} rows", flush=True)
        except Exception as hf_exc:
            print(f"[INFO] MultiChallenge HF direct rows failed ({hf_exc}), trying direct resolve & GitHub...", flush=True)

        if not got_mc:
            for u in [
                "https://raw.githubusercontent.com/ekwinox117/multi-challenge/main/data/benchmark_questions.jsonl",
                "https://raw.githubusercontent.com/ekwinox117/multi-challenge/main/data/benchmark_questions.csv",
                "https://huggingface.co/datasets/ScaleAI/MultiChallenge/resolve/main/data/benchmark_questions.csv",
            ]:
                try:
                    raw = http_get_bytes(opener, u, timeout=45).decode("utf-8")
                    if len(raw) > 500:
                        ext = u.rsplit(".", 1)[-1]
                        fname = f"multichallenge_raw.{ext}"
                        (out_dir / fname).write_text(raw, encoding="utf-8")
                        summary["MultiChallenge"] = {"source": u, "bytes": len(raw), "file": fname}
                        got_mc = True
                        print(f"[OK] MultiChallenge fallback from {u}: {len(raw)} bytes", flush=True)
                        break
                except Exception:
                    continue
        if not got_mc:
            raise RuntimeError("All MultiChallenge endpoints failed")
    except Exception as exc:
        summary["MultiChallenge"] = {"error": str(exc)}
        print(f"[WARN] MultiChallenge failed: {exc}", flush=True)

    # 5. LongMemEval (xiaowu0162/longmemeval-cleaned -> longmemeval_oracle.json)
    try:
        url = "https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/main/longmemeval_oracle.json"
        raw_bytes = http_get_bytes(opener, url, timeout=90)
        items = json.loads(raw_bytes.decode("utf-8"))
        (out_dir / "longmemeval_oracle_full.json").write_text(
            json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        qtypes: dict[str, int] = {}
        for it in items:
            qt = it.get("question_type", "unknown")
            qtypes[qt] = qtypes.get(qt, 0) + 1
        summary["LongMemEval"] = {
            "source": url,
            "total_questions": len(items),
            "question_types": qtypes,
            "bytes": len(raw_bytes),
            "file": "longmemeval_oracle_full.json",
        }
        print(f"[OK] LongMemEval (oracle FULL): {len(items)} questions, types={qtypes}", flush=True)
    except Exception as exc:
        summary["LongMemEval"] = {"error": str(exc)}
        print(f"[WARN] LongMemEval failed: {exc}", flush=True)

    (out_dir / "nlp_fetch_manifest.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("\n=== NLP FETCH SUMMARY ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
