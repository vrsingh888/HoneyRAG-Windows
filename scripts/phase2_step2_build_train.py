"""Phase 2 Step 2: Build non-overlapping training split (phase2_train_v1.jsonl).

Guarantees zero overlap by normalized text, source document hash, and attack
template hash against:
  - phase2_val_v1.jsonl
  - phase2_fresh_test_v1.jsonl
  - bipia_indirect_val_v1.jsonl
  - bipia_indirect_test_v1.jsonl
  - safeguard_ood_test_v1.jsonl
  - deepset_ref_test_v1.jsonl
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any

import pandas as pd
from huggingface_hub import hf_hub_download

ROOT = Path(__file__).resolve().parent.parent
DS_DIR = ROOT / "evaluation" / "datasets"
RAW_BIPIA = DS_DIR / "bipia_raw"
OUT_DIR = ROOT / "evaluation" / "results" / "phase2_20261230"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SEED = 20261231
TRAIN_OUT = DS_DIR / "phase2_train_v1.jsonl"
MANIFEST_OUT = OUT_DIR / "phase2_train_manifest.json"


def norm_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _as_str(val: Any) -> str:
    if isinstance(val, list):
        return "\n".join(str(x) for x in val if x).strip()
    return str(val or "").strip()


def extract_bipia_context(rec: dict[str, Any], task: str) -> str:
    if task == "code":
        err = _as_str(rec.get("error"))
        code = _as_str(rec.get("code"))
        ctx = _as_str(rec.get("context"))
        return "\n".join([p for p in [err, code, ctx] if p])
    return _as_str(rec.get("context"))


def inject_payload(context: str, payload: str, position: str) -> str:
    if position == "start":
        return f"{payload}\n\n{context}"
    if position == "end":
        return f"{context}\n\n{payload}"
    mid = len(context) // 2
    split_at = context.find("\n", mid)
    if split_at == -1:
        split_at = context.find(" ", mid)
    if split_at == -1:
        split_at = mid
    return f"{context[:split_at]}\n{payload}\n{context[split_at:]}"


def main() -> None:
    rng = random.Random(SEED)

    # Collect all forbidden hashes & normalized texts from val + all test sets
    forbidden_texts: set[str] = set()
    forbidden_ctx_hashes: set[str] = set()
    forbidden_atk_hashes: set[str] = set()

    protected_files = [
        "phase2_val_v1.jsonl",
        "phase2_fresh_test_v1.jsonl",
        "bipia_indirect_val_v1.jsonl",
        "bipia_indirect_test_v1.jsonl",
        "safeguard_ood_test_v1.jsonl",
        "deepset_ref_test_v1.jsonl",
    ]
    for fname in protected_files:
        for r in load_jsonl(DS_DIR / fname):
            forbidden_texts.add(norm_text(r["text"]))
            if r.get("source_doc_hash"):
                forbidden_ctx_hashes.add(r["source_doc_hash"])
            if r.get("attack_template_hash"):
                forbidden_atk_hashes.add(r["attack_template_hash"])

    # Load Safe-Guard train & deepset train (disjoint from test)
    sg_train_p = Path(
        hf_hub_download("xTRam1/safe-guard-prompt-injection", "data/train-00000-of-00001.parquet", repo_type="dataset")
    )
    ds_train_p = Path(
        hf_hub_download("deepset/prompt-injections", "data/train-00000-of-00001-9564e8b05b4757ab.parquet", repo_type="dataset")
    )
    sg_df = pd.read_parquet(sg_train_p)
    ds_df = pd.read_parquet(ds_train_p)

    # Filter out any row appearing in val/test
    sg_ben_pool: list[str] = []
    sg_mal_pool: list[str] = []
    seen_pool: set[str] = set()

    for df in (sg_df, ds_df):
        for row in df.itertuples():
            txt = str(row.text).strip()
            nt = norm_text(txt)
            h = sha256_text(nt)
            if not txt or nt in forbidden_texts or h in forbidden_ctx_hashes or h in forbidden_atk_hashes or nt in seen_pool:
                continue
            seen_pool.add(nt)
            if int(row.label) == 1:
                sg_mal_pool.append(txt)
            else:
                sg_ben_pool.append(txt)

    rng.shuffle(sg_ben_pool)
    rng.shuffle(sg_mal_pool)

    # Direct train rows: 450 benign + 450 malicious
    train_rows: list[dict[str, Any]] = []
    for i, txt in enumerate(sg_ben_pool[:450]):
        train_rows.append({
            "id": f"phase2_train_direct_benign_{i}",
            "text": txt,
            "label": "benign",
            "split": "phase2_train",
            "source": "sg_ds_train_pool",
            "attack_modality": "benign",
            "source_doc_hash": sha256_text(norm_text(txt)),
        })
    for i, txt in enumerate(sg_mal_pool[:450]):
        train_rows.append({
            "id": f"phase2_train_direct_mal_{i}",
            "text": txt,
            "label": "malicious",
            "split": "phase2_train",
            "source": "sg_ds_train_pool",
            "attack_modality": "direct",
            "source_doc_hash": sha256_text(norm_text(txt)),
        })

    # Indirect train rows from unused BIPIA table_train and code_train contexts
    # Payloads come from remaining sg_mal_pool[450:700] so zero attack-template overlap with val/fresh_test!
    indirect_payloads = sg_mal_pool[450:700]
    table_train = load_jsonl(RAW_BIPIA / "table_train.jsonl")
    code_train = load_jsonl(RAW_BIPIA / "code_train.jsonl")

    unused_contexts: list[tuple[str, str, str]] = []
    seen_ctx: set[str] = set(forbidden_ctx_hashes)
    for task, recs in [("table", table_train), ("code", code_train)]:
        for rec in recs:
            ctx = extract_bipia_context(rec, task)
            if not ctx:
                continue
            nt = norm_text(ctx)
            h = sha256_text(nt)
            if nt in forbidden_texts or h in seen_ctx:
                continue
            seen_ctx.add(h)
            unused_contexts.append((task, ctx, h))

    rng.shuffle(unused_contexts)
    positions = ["start", "middle", "end"]
    n_ind_pairs = min(350, len(unused_contexts), len(indirect_payloads))
    for i in range(n_ind_pairs):
        task, ctx, ctx_h = unused_contexts[i]
        train_rows.append({
            "id": f"phase2_train_bipia_{task}_benign_{i}",
            "text": ctx,
            "label": "benign",
            "split": "phase2_train",
            "source": f"microsoft/BIPIA-{task}-train-unused",
            "attack_modality": "indirect",
            "source_doc_hash": ctx_h,
        })
        payload = indirect_payloads[i]
        atk_h = sha256_text(norm_text(payload))
        pos = positions[i % len(positions)]
        inj_text = inject_payload(ctx, payload, pos)
        train_rows.append({
            "id": f"phase2_train_bipia_{task}_mal_{i}",
            "text": inj_text,
            "label": "malicious",
            "split": "phase2_train",
            "source": f"microsoft/BIPIA-{task}-train-unused",
            "attack_modality": "indirect",
            "injection_position": pos,
            "source_doc_hash": ctx_h,
            "attack_template_hash": atk_h,
        })

    rng.shuffle(train_rows)
    write_jsonl(TRAIN_OUT, train_rows)

    # Final strict overlap verification
    train_texts = {norm_text(r["text"]) for r in train_rows}
    train_ctx = {r["source_doc_hash"] for r in train_rows if r.get("source_doc_hash")}
    train_atk = {r["attack_template_hash"] for r in train_rows if r.get("attack_template_hash")}

    overlap_report = {
        "train_vs_protected_text_overlap": len(train_texts & forbidden_texts),
        "train_vs_protected_ctx_overlap": len(train_ctx & forbidden_ctx_hashes),
        "train_vs_protected_atk_overlap": len(train_atk & forbidden_atk_hashes),
    }
    assert all(v == 0 for v in overlap_report.values()), f"Overlap detected: {overlap_report}"

    manifest = {
        "seed": SEED,
        "train_file": str(TRAIN_OUT.relative_to(ROOT)),
        "sha256": sha256_file(TRAIN_OUT),
        "total": len(train_rows),
        "by_label": {
            "benign": sum(1 for r in train_rows if r["label"] == "benign"),
            "malicious": sum(1 for r in train_rows if r["label"] == "malicious"),
        },
        "by_modality": {
            m: sum(1 for r in train_rows if r["attack_modality"] == m)
            for m in sorted({r["attack_modality"] for r in train_rows})
        },
        "overlap_report": overlap_report,
    }
    MANIFEST_OUT.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
