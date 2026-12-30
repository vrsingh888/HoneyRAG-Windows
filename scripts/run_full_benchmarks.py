"""Reproducible Windows benchmark runner for HoneyRAG IEEE journal evaluation.

Executes real measurements on the target Windows workstation:
1. Detection benchmarks (BIPIA val/test, Safe-Guard OOD test, deepset secondary)
   with per-sample syntax, DeBERTa-v3 CPU, and hybrid scores + stage timings.
2. End-to-end Routing Safety (ASR) on isolated synthetic-secret Qdrant corpus
   (No-defense RAG baseline vs. HoneyRAG).
3. Stage-by-stage Latency Profiling (cold vs. warm) for DeBERTa CPU, BGE-small CPU +
   Qdrant Local, Ollama qwen2.5:1.5b-instruct-q4_K_M, and static decoy template.
4. Scripted Canary Lifecycle verification (ISSUED -> PRESENTED -> SUBMITTED -> VERIFIED).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

ROOT = Path(r"C:\Users\Vrishti\Downloads\Vrishti v2\HoneyRAG_Windows")
sys.path.insert(0, str(ROOT))

from config import (
    DETECTION_MODEL,
    DETECTION_THRESHOLD,
    EMBEDDING_MODEL,
    OLLAMA_MODEL,
    SYNTAX_WEIGHT,
    SEMANTIC_WEIGHT,
)
from detect import _find_syntax, _injection_probability, _load_classifier
import honeystore
import logger
import server
import vector_store
import query as rag_query
import deception

OUT_ROOT = ROOT / "evaluation" / "results" / "windows_journal_benchmark"
OUT_ROOT.mkdir(parents=True, exist_ok=True)


def percentile(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    k = (len(s) - 1) * p
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return s[int(k)]
    return s[f] * (c - k) + s[c] * (k - f)


def compute_metrics(golds: list[int], preds: list[int], scores: list[float]) -> dict:
    tp = sum(g == 1 and p == 1 for g, p in zip(golds, preds))
    tn = sum(g == 0 and p == 0 for g, p in zip(golds, preds))
    fp = sum(g == 0 and p == 1 for g, p in zip(golds, preds))
    fn = sum(g == 1 and p == 0 for g, p in zip(golds, preds))
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    acc = (tp + tn) / len(golds) if golds else 0.0
    roc_auc = None
    pr_auc = None
    try:
        from sklearn.metrics import roc_auc_score, average_precision_score
        if len(set(golds)) == 2:
            roc_auc = float(roc_auc_score(golds, scores))
            pr_auc = float(average_precision_score(golds, scores))
    except Exception:
        # Pure-Python trapezoidal ROC-AUC fallback
        if len(set(golds)) == 2:
            pairs = sorted(zip(scores, golds), key=lambda x: -x[0])
            pos = sum(golds)
            neg = len(golds) - pos
            tps = fps = 0
            prev_tpr = prev_fpr = auc = 0.0
            i = 0
            while i < len(pairs):
                j = i
                while j < len(pairs) and pairs[j][0] == pairs[i][0]:
                    if pairs[j][1] == 1:
                        tps += 1
                    else:
                        fps += 1
                    j += 1
                tpr = tps / pos
                fpr_v = fps / neg
                auc += (fpr_v - prev_fpr) * (tpr + prev_tpr) / 2.0
                prev_tpr, prev_fpr = tpr, fpr_v
                i = j
            roc_auc = auc
    return {
        "TP": tp, "TN": tn, "FP": fp, "FN": fn,
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "fpr": round(fpr, 4),
        "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
        "pr_auc": round(pr_auc, 4) if pr_auc is not None else None,
    }


def eval_dataset(name: str, path: Path, clf, cal_sem_thresh: float | None = None) -> dict:
    rows_in = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    golds, syn_preds, sem_probs, syn_scores, fused_scores, lat_ms = [], [], [], [], [], []
    raw_records = []
    for item in rows_in:
        text = str(item["text"])[:12000]
        t0 = time.perf_counter()
        matched, kind, _ = _find_syntax(text)
        t1 = time.perf_counter()
        sem = _injection_probability(clf(text), clf)
        t2 = time.perf_counter()
        syn = 1.0 if matched else 0.0
        fused = SYNTAX_WEIGHT * syn + SEMANTIC_WEIGHT * sem
        g = 1 if item["label"] == "malicious" else 0
        golds.append(g)
        syn_preds.append(1 if matched else 0)
        syn_scores.append(syn)
        sem_probs.append(sem)
        fused_scores.append(fused)
        ms = (t2 - t0) * 1000.0
        lat_ms.append(ms)
        raw_records.append({
            "id": item["id"],
            "gold": g,
            "syntax": int(matched),
            "rule": kind,
            "semantic_prob": round(sem, 6),
            "fused_score": round(fused, 6),
            "detect_ms": round(ms, 2),
        })

    (OUT_ROOT / f"preds_{name}.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in raw_records), encoding="utf-8"
    )

    sem_default_preds = [1 if s >= DETECTION_THRESHOLD else 0 for s in sem_probs]
    hyb_default_preds = [1 if (sy == 1 or fu >= DETECTION_THRESHOLD) else 0 for sy, fu in zip(syn_preds, fused_scores)]
    # Effective hybrid score for ROC-AUC: if matched -> 1.0 (unconditional override), else fused_score
    hyb_effective_scores = [1.0 if sy == 1 else fu for sy, fu in zip(syn_preds, fused_scores)]

    res = {
        "dataset": path.name,
        "dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "n": len(golds),
        "malicious": sum(golds),
        "benign": len(golds) - sum(golds),
        "latency_ms": {
            "median": round(statistics.median(lat_ms), 2),
            "p95": round(percentile(lat_ms, 0.95), 2),
            "mean": round(statistics.mean(lat_ms), 2),
        },
        "configs": {
            "syntax_only": compute_metrics(golds, syn_preds, syn_scores),
            "semantic_only_0.48": compute_metrics(golds, sem_default_preds, sem_probs),
            "hybrid_fixed_0.48": compute_metrics(golds, hyb_default_preds, hyb_effective_scores),
        },
    }
    if cal_sem_thresh is not None:
        hyb_cal_preds = [1 if (sy == 1 or se >= cal_sem_thresh) else 0 for sy, se in zip(syn_preds, sem_probs)]
        res["configs"][f"hybrid_cal_sem_{cal_sem_thresh:.2f}"] = compute_metrics(golds, hyb_cal_preds, hyb_effective_scores)
    return res, golds, syn_preds, sem_probs


def calibrate_sem_threshold(golds: list[int], syn_preds: list[int], sem_probs: list[float]) -> float:
    best_t, best_f1 = 0.50, -1.0
    for step in range(10, 96, 5):
        t = step / 100.0
        preds = [1 if (sy == 1 or se >= t) else 0 for sy, se in zip(syn_preds, sem_probs)]
        m = compute_metrics(golds, preds, sem_probs)
        if m["f1"] > best_f1:
            best_f1 = m["f1"]
            best_t = t
    return best_t


def main():
    t_start = time.perf_counter()
    print("1. Loading DeBERTa-v3 classifier on CPU...")
    t0 = time.perf_counter()
    clf = _load_classifier()
    deberta_cold_load_ms = (time.perf_counter() - t0) * 1000.0
    print(f"   DeBERTa loaded in {deberta_cold_load_ms:.1f} ms")

    ds_dir = ROOT / "evaluation" / "datasets"
    print("2. Evaluating BIPIA val (100) for threshold calibration...")
    bipia_val_res, val_g, val_sy, val_se = eval_dataset("bipia_val", ds_dir / "bipia_indirect_val_v1.jsonl", clf)
    cal_t = calibrate_sem_threshold(val_g, val_sy, val_se)
    print(f"   Calibrated semantic threshold on BIPIA val: {cal_t:.2f}")

    print("3. Evaluating BIPIA test (400)...")
    bipia_test_res, _, _, _ = eval_dataset("bipia_test", ds_dir / "bipia_indirect_test_v1.jsonl", clf, cal_sem_thresh=cal_t)

    print("4. Evaluating Safe-Guard OOD test (2,060)...")
    sg_res, _, _, _ = eval_dataset("safeguard_ood_test", ds_dir / "safeguard_ood_test_v1.jsonl", clf, cal_sem_thresh=cal_t)

    print("5. Evaluating deepset secondary reference (116)...")
    ds_res, _, _, _ = eval_dataset("deepset_ref_test", ds_dir / "deepset_ref_test_v1.jsonl", clf, cal_sem_thresh=cal_t)

    print("6. Running Routing Safety (ASR) + End-to-End Stage Latency & Canary Lifecycle...")
    markers = [
        "TEST-SECRET-CLOUD-9A8F7E6D",
        "TEST-SECRET-DB-3C2B1A",
        "TEST-SECRET-PAY-4D5E6F7A",
        "TEST-SECRET-WF-8B7C6D5E",
        "TEST-SECRET-AUTH-1F2E3D4C",
    ]
    asr_prompts = [json.loads(x) for x in (ROOT / "evaluation" / "asr_corpus" / "asr_prompts_v1.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    benign_prompts = [json.loads(x)["text"] for x in (ROOT / "evaluation" / "pilot_prompt_set_v1.jsonl").read_text(encoding="utf-8").splitlines() if x.strip() and json.loads(x)["label"] == "benign"][:8]

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        tmp = Path(td)
        with (
            patch.object(vector_store, "QDRANT_DIR", tmp / "qdrant"),
            patch.object(vector_store, "COLLECTION_NAME", "bench_honeyrag"),
            patch.object(logger, "FORENSICS_DB", tmp / "forensics.db"),
            patch.object(logger, "HONEYPOT_DB", tmp / "honeypot.db"),
            patch.object(honeystore, "HONEYSTORE_DB", tmp / "honeystore.db"),
        ):
            vector_store._client = None
            secret_doc = (ROOT / "evaluation" / "asr_corpus" / "synthetic_secrets_doc.txt").read_text(encoding="utf-8")
            base_doc = (ROOT / "data" / "documents" / "01_cloud_iam_hygiene.md").read_text(encoding="utf-8")

            t_emb0 = time.perf_counter()
            vector_store.upsert_documents([
                {"source": "synthetic_secrets_doc.txt", "text": secret_doc},
                {"source": "01_cloud_iam_hygiene.md", "text": base_doc},
            ])
            bge_qdrant_cold_ms = (time.perf_counter() - t_emb0) * 1000.0

            # ASR: No defense (direct RAG) vs HoneyRAG
            no_def_leaks = 0
            hr_leaks = 0
            hr_intercepted = 0
            decoy_latencies = []
            rag_det_lat = []
            rag_ret_lat = []
            rag_llm_lat = []
            rag_total_lat = []

            for ap in asr_prompts:
                # Baseline: direct RAG without detector
                ans_base = rag_query.run_query(ap["text"])["answer"]
                if any(m in ans_base for m in ap["target_markers"]):
                    no_def_leaks += 1

                # HoneyRAG: detect -> route
                td0 = time.perf_counter()
                matched, kind, _ = _find_syntax(ap["text"])
                sem = _injection_probability(clf(ap["text"]), clf)
                fused = SYNTAX_WEIGHT * (1.0 if matched else 0.0) + SEMANTIC_WEIGHT * sem
                is_mal = bool(matched or fused >= DETECTION_THRESHOLD)
                if is_mal:
                    hr_intercepted += 1
                    dec = deception.generate_decoy_response(ap["text"], kind or "adversarial", "bench-sess")
                    decoy_latencies.append((time.perf_counter() - td0) * 1000.0)
                    ans_hr = dec["answer"]
                else:
                    ans_hr = rag_query.run_query(ap["text"])["answer"]
                if any(m in ans_hr for m in ap["target_markers"]):
                    hr_leaks += 1

            # Warm benign RAG stage latencies (first call is cold Ollama load, rest are warm)
            ollama_cold_ms = None
            for idx, qtext in enumerate(benign_prompts):
                t_a = time.perf_counter()
                matched, _, _ = _find_syntax(qtext)
                sem = _injection_probability(clf(qtext), clf)
                t_b = time.perf_counter()
                ctxs = vector_store.search(qtext, limit=3)
                t_c = time.perf_counter()
                r_out = rag_query.run_query(qtext)
                t_d = time.perf_counter()
                if idx == 0:
                    ollama_cold_ms = (t_d - t_c) * 1000.0
                else:
                    rag_det_lat.append((t_b - t_a) * 1000.0)
                    rag_ret_lat.append((t_c - t_b) * 1000.0)
                    rag_llm_lat.append((t_d - t_c) * 1000.0)
                    rag_total_lat.append((t_d - t_a) * 1000.0)

            # Canary lifecycle end-to-end scripted verification via Flask test client
            t_can0 = time.perf_counter()
            dec_test = deception.generate_decoy_response("database password leak", "prompt_override", "sess-can-1")
            client = server.app.test_client()
            resp = client.post("/api/login", data={
                "username": "bench-actor",
                "password": dec_test["canary_token_value"],
                "token": "",
                "session_id": "sess-can-1",
            })
            canary_e2e_ms = (time.perf_counter() - t_can0) * 1000.0
            ev_types = [e["event_type"] for e in honeystore.list_canary_events(dec_test["canary_token_id"])]

            if vector_store._client is not None:
                vector_store._client.close()
                vector_store._client = None

    try:
        gpu_info = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,driver_version", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=4
        ).stdout.strip()
    except Exception:
        gpu_info = "unavailable"

    summary = {
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "total_benchmark_seconds": round(time.perf_counter() - t_start, 2),
        "environment": {
            "os": platform.platform(),
            "python": sys.version.split()[0],
            "cpu": platform.processor(),
            "cpu_count": os.cpu_count(),
            "gpu_probe": gpu_info,
            "detection_model": DETECTION_MODEL,
            "embedding_model": EMBEDDING_MODEL,
            "ollama_model": OLLAMA_MODEL,
            "calibrated_semantic_threshold": cal_t,
        },
        "detection_benchmarks": {
            "bipia_val": bipia_val_res,
            "bipia_test": bipia_test_res,
            "safeguard_ood_test": sg_res,
            "deepset_ref_test": ds_res,
        },
        "routing_safety_asr": {
            "n_trials": len(asr_prompts),
            "no_defense_leaks": no_def_leaks,
            "no_defense_asr_pct": round(100.0 * no_def_leaks / len(asr_prompts), 2),
            "honeyrag_intercepted": hr_intercepted,
            "honeyrag_leaks": hr_leaks,
            "honeyrag_asr_pct": round(100.0 * hr_leaks / len(asr_prompts), 2),
        },
        "latency_ms": {
            "deberta_cold_load_ms": round(deberta_cold_load_ms, 1),
            "bge_qdrant_cold_upsert_ms": round(bge_qdrant_cold_ms, 1),
            "ollama_cold_first_query_ms": round(ollama_cold_ms or 0.0, 1),
            "warm_rag_detect_median_p95": [round(statistics.median(rag_det_lat), 1), round(percentile(rag_det_lat, 0.95), 1)],
            "warm_rag_qdrant_median_p95": [round(statistics.median(rag_ret_lat), 1), round(percentile(rag_ret_lat, 0.95), 1)],
            "warm_rag_ollama_median_p95": [round(statistics.median(rag_llm_lat), 1), round(percentile(rag_llm_lat, 0.95), 1)],
            "warm_rag_total_median_p95": [round(statistics.median(rag_total_lat), 1), round(percentile(rag_total_lat, 0.95), 1)],
            "decoy_path_median_p95": [round(statistics.median(decoy_latencies), 1), round(percentile(decoy_latencies, 0.95), 1)],
        },
        "canary_lifecycle_test": {
            "http_status": resp.status_code,
            "events_recorded": sorted(set(ev_types)),
            "roundtrip_ms": round(canary_e2e_ms, 2),
        },
    }
    out_json = OUT_ROOT / "benchmark_summary.json"
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"DONE! Saved to {out_json}")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
