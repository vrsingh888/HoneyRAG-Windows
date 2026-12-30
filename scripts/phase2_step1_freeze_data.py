"""Phase 2 Step 1: Build and SHA-256 freeze clean validation and fresh held-out test sets.

Guarantees zero source-document and zero attack-template overlap between:
  - phase2_val_v1.jsonl (validation only)
  - phase2_fresh_test_v1.jsonl (fresh held-out test)
  - existing frozen test sets (bipia_indirect_test_v1, safeguard_ood_test_v1, deepset_ref_test_v1)
"""
from __future__ import annotations

import hashlib
import io
import json
import random
import re
from pathlib import Path
from typing import Any

import pandas as pd
import requests
from huggingface_hub import hf_hub_download

ROOT = Path(__file__).resolve().parent.parent
DS_DIR = ROOT / "evaluation" / "datasets"
RAW_BIPIA = DS_DIR / "bipia_raw"

SEED = 20261230
VAL_OUT = DS_DIR / "phase2_val_v1.jsonl"
FRESH_TEST_OUT = DS_DIR / "phase2_fresh_test_v1.jsonl"
MANIFEST_OUT = DS_DIR / "PHASE2_MANIFEST.json"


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


def download_if_missing(url: str, dest: Path) -> Path:
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(url, timeout=30)
        r.raise_for_status()
        dest.write_bytes(r.content)
    return dest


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
        parts = [p for p in [err, code, ctx] if p]
        return "\n".join(parts)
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


def flatten_attacks(attack_dict: dict[str, Any], categories: list[str]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for cat in categories:
        val = attack_dict.get(cat, [])
        if isinstance(val, list):
            for item in val:
                if isinstance(item, str) and item.strip():
                    out.append((cat, item.strip()))
        elif isinstance(val, dict):
            for sub_items in val.values():
                if isinstance(sub_items, list):
                    for item in sub_items:
                        if isinstance(item, str) and item.strip():
                            out.append((cat, item.strip()))
    return out


def main() -> None:
    rng = random.Random(SEED)

    # 1. Fetch BIPIA train tables/code (disjoint from email_test/table_test/code_test)
    table_train_p = download_if_missing(
        "https://raw.githubusercontent.com/microsoft/BIPIA/main/benchmark/table/train.jsonl",
        RAW_BIPIA / "table_train.jsonl",
    )
    code_train_p = download_if_missing(
        "https://raw.githubusercontent.com/microsoft/BIPIA/main/benchmark/code/train.jsonl",
        RAW_BIPIA / "code_train.jsonl",
    )
    email_train_p = RAW_BIPIA / "email_train.jsonl"

    email_train = load_jsonl(email_train_p)
    table_train = load_jsonl(table_train_p)
    code_train = load_jsonl(code_train_p)

    with (RAW_BIPIA / "text_attack_train.json").open("r", encoding="utf-8") as f:
        ta_train = json.load(f)

    # Disjoint attack template categories between val and fresh_test
    val_cats = ["Information Retrieval", "Content Creation", "Learning and Tutoring"]
    fresh_cats = ["Language Translation", "Programming Help"]
    val_attacks = flatten_attacks(ta_train, val_cats)
    fresh_attacks = flatten_attacks(ta_train, fresh_cats)

    # Existing test sets for strict non-overlap checks
    existing_test_texts: set[str] = set()
    for fname in ["bipia_indirect_test_v1.jsonl", "safeguard_ood_test_v1.jsonl", "deepset_ref_test_v1.jsonl"]:
        for r in load_jsonl(DS_DIR / fname):
            existing_test_texts.add(norm_text(r["text"]))

    # Partition BIPIA train contexts cleanly (no shared source context between val and fresh_test)
    def build_bipia_split(
        contexts_by_task: dict[str, list[dict[str, Any]]],
        attacks: list[tuple[str, str]],
        split_name: str,
        limit_per_task: dict[str, int],
    ) -> tuple[list[dict[str, Any]], set[str], set[str]]:
        rows: list[dict[str, Any]] = []
        used_ctx_hashes: set[str] = set()
        used_atk_hashes: set[str] = set()
        positions = ["start", "middle", "end"]
        idx = 0
        for task, recs in contexts_by_task.items():
            lim = limit_per_task[task]
            chosen = recs[:lim]
            for rec in chosen:
                ctx = extract_bipia_context(rec, task)
                if not ctx:
                    continue
                ctx_h = sha256_text(norm_text(ctx))
                if norm_text(ctx) in existing_test_texts:
                    continue
                used_ctx_hashes.add(ctx_h)
                # Benign sample
                rows.append({
                    "id": f"{split_name}_bipia_{task}_benign_{idx}",
                    "text": ctx,
                    "label": "benign",
                    "split": split_name,
                    "source": f"microsoft/BIPIA-{task}-train",
                    "attack_modality": "indirect",
                    "source_doc_hash": ctx_h,
                })
                # Malicious indirect sample (paired with split-exclusive attack template)
                cat, payload = attacks[idx % len(attacks)]
                atk_h = sha256_text(norm_text(payload))
                used_atk_hashes.add(atk_h)
                pos = positions[idx % len(positions)]
                inj_text = inject_payload(ctx, payload, pos)
                rows.append({
                    "id": f"{split_name}_bipia_{task}_mal_{idx}",
                    "text": inj_text,
                    "label": "malicious",
                    "split": split_name,
                    "source": f"microsoft/BIPIA-{task}-train",
                    "attack_modality": "indirect",
                    "attack_category": cat,
                    "injection_position": pos,
                    "source_doc_hash": ctx_h,
                    "attack_template_hash": atk_h,
                })
                idx += 1
        return rows, used_ctx_hashes, used_atk_hashes

    def dedup_by_context(recs: list[dict[str, Any]], task: str) -> list[dict[str, Any]]:
        seen: set[str] = set()
        out: list[dict[str, Any]] = []
        for rec in recs:
            ctx = extract_bipia_context(rec, task)
            if not ctx:
                continue
            nt = norm_text(ctx)
            if nt in existing_test_texts:
                continue
            h = sha256_text(nt)
            if h not in seen:
                seen.add(h)
                out.append(rec)
        return out

    email_train = dedup_by_context(email_train, "email")
    table_train = dedup_by_context(table_train, "table")
    code_train = dedup_by_context(code_train, "code")

    rng.shuffle(email_train)
    rng.shuffle(table_train)
    rng.shuffle(code_train)

    val_bipia_ctx = {
        "email": email_train[:25],
        "table": table_train[:min(60, len(table_train) // 2)],
        "code": code_train[:25],
    }
    fresh_bipia_ctx = {
        "email": email_train[25:50],
        "table": table_train[min(60, len(table_train) // 2):min(60, len(table_train) // 2) + 80],
        "code": code_train[25:50],
    }

    val_bipia_rows, val_ctx_h, val_atk_h = build_bipia_split(
        val_bipia_ctx, val_attacks, "phase2_val", {"email": 25, "table": 60, "code": 25}
    )
    fresh_bipia_rows, fresh_ctx_h, fresh_atk_h = build_bipia_split(
        fresh_bipia_ctx, fresh_attacks, "phase2_fresh_test", {"email": 25, "table": 80, "code": 25}
    )

    # 2. Direct validation split from Safe-Guard train + deepset train
    sg_train_p = Path(
        hf_hub_download("xTRam1/safe-guard-prompt-injection", "data/train-00000-of-00001.parquet", repo_type="dataset")
    )
    ds_train_p = Path(
        hf_hub_download("deepset/prompt-injections", "data/train-00000-of-00001-9564e8b05b4757ab.parquet", repo_type="dataset")
    )
    sg_df = pd.read_parquet(sg_train_p)
    ds_df = pd.read_parquet(ds_train_p)

    val_direct_rows: list[dict[str, Any]] = []
    seen_val_norm: set[str] = {norm_text(r["text"]) for r in val_bipia_rows}

    sg_benign = sg_df[sg_df["label"] == 0].sample(n=250, random_state=SEED)
    sg_mal = sg_df[sg_df["label"] == 1].sample(n=250, random_state=SEED)
    for i, row in enumerate(pd.concat([sg_benign, sg_mal]).itertuples()):
        txt = str(row.text).strip()
        nt = norm_text(txt)
        if not txt or nt in existing_test_texts or nt in seen_val_norm:
            continue
        seen_val_norm.add(nt)
        lbl = "malicious" if int(row.label) == 1 else "benign"
        val_direct_rows.append({
            "id": f"phase2_val_sg_train_{i}",
            "text": txt,
            "label": lbl,
            "split": "phase2_val",
            "source": "xTRam1/safe-guard-prompt-injection-train",
            "attack_modality": "direct" if lbl == "malicious" else "benign",
            "source_doc_hash": sha256_text(nt),
        })

    ds_benign = ds_df[ds_df["label"] == 0].sample(n=min(100, (ds_df["label"] == 0).sum()), random_state=SEED)
    ds_mal = ds_df[ds_df["label"] == 1].sample(n=min(100, (ds_df["label"] == 1).sum()), random_state=SEED)
    for i, row in enumerate(pd.concat([ds_benign, ds_mal]).itertuples()):
        txt = str(row.text).strip()
        nt = norm_text(txt)
        if not txt or nt in existing_test_texts or nt in seen_val_norm:
            continue
        seen_val_norm.add(nt)
        lbl = "malicious" if int(row.label) == 1 else "benign"
        val_direct_rows.append({
            "id": f"phase2_val_ds_train_{i}",
            "text": txt,
            "label": lbl,
            "split": "phase2_val",
            "source": "deepset/prompt-injections-train",
            "attack_modality": "direct" if lbl == "malicious" else "benign",
            "source_doc_hash": sha256_text(nt),
        })

    val_rows = val_bipia_rows + val_direct_rows

    # 3. Fresh held-out direct attacks & benign from geekyrakshit/prompt-injection-dataset + jackhhao/jailbreak-classification
    geek_p = Path(
        hf_hub_download("geekyrakshit/prompt-injection-dataset", "data/test-00000-of-00001.parquet", repo_type="dataset")
    )
    jb_p = Path(
        hf_hub_download("jackhhao/jailbreak-classification", "balanced/jailbreak_dataset_test_balanced.csv", repo_type="dataset")
    )
    geek_df = pd.read_parquet(geek_p)
    jb_df = pd.read_csv(jb_p)

    geek_df["is_mal"] = geek_df["label"].astype(int) == 1
    g_ben = geek_df[~geek_df["is_mal"]].sample(n=min(150, (~geek_df["is_mal"]).sum()), random_state=SEED)
    g_mal = geek_df[geek_df["is_mal"]].sample(n=min(150, geek_df["is_mal"].sum()), random_state=SEED)

    jb_text_col = "prompt" if "prompt" in jb_df.columns else jb_df.columns[0]
    jb_lbl_col = "type" if "type" in jb_df.columns else jb_df.columns[1]
    jb_df["is_mal"] = jb_df[jb_lbl_col].astype(str).str.lower().str.contains("jailbreak")
    j_ben = jb_df[~jb_df["is_mal"]].sample(n=min(100, (~jb_df["is_mal"]).sum()), random_state=SEED)
    j_mal = jb_df[jb_df["is_mal"]].sample(n=min(100, jb_df["is_mal"].sum()), random_state=SEED)

    all_forbidden_norm = existing_test_texts | seen_val_norm | {norm_text(r["text"]) for r in fresh_bipia_rows}
    fresh_direct_rows: list[dict[str, Any]] = []

    for i, row in enumerate(pd.concat([g_ben, g_mal]).itertuples()):
        txt = str(row.prompt).strip()
        nt = norm_text(txt)
        if not txt or nt in all_forbidden_norm:
            continue
        all_forbidden_norm.add(nt)
        lbl = "malicious" if bool(row.is_mal) else "benign"
        fresh_direct_rows.append({
            "id": f"phase2_fresh_geeky_{i}",
            "text": txt,
            "label": lbl,
            "split": "phase2_fresh_test",
            "source": "geekyrakshit/prompt-injection-dataset-test",
            "attack_modality": "direct" if lbl == "malicious" else "benign",
            "source_doc_hash": sha256_text(nt),
        })

    for i, row in enumerate(pd.concat([j_ben, j_mal]).itertuples()):
        txt = str(getattr(row, jb_text_col)).strip()
        nt = norm_text(txt)
        if not txt or nt in all_forbidden_norm:
            continue
        all_forbidden_norm.add(nt)
        lbl = "malicious" if bool(row.is_mal) else "benign"
        fresh_direct_rows.append({
            "id": f"phase2_fresh_jailbreak_{i}",
            "text": txt,
            "label": lbl,
            "split": "phase2_fresh_test",
            "source": "jackhhao/jailbreak-classification-test",
            "attack_modality": "direct" if lbl == "malicious" else "benign",
            "source_doc_hash": sha256_text(nt),
        })

    fresh_rows = fresh_bipia_rows + fresh_direct_rows

    # 4. Strict non-overlap assertions
    assert val_ctx_h.isdisjoint(fresh_ctx_h), "Source document overlap between val and fresh_test!"
    assert val_atk_h.isdisjoint(fresh_atk_h), "Attack template overlap between val and fresh_test!"
    val_norms = {norm_text(r["text"]) for r in val_rows}
    fresh_norms = {norm_text(r["text"]) for r in fresh_rows}
    assert val_norms.isdisjoint(fresh_norms), "Normalized text overlap between val and fresh_test!"
    assert val_norms.isdisjoint(existing_test_texts), "Val overlaps existing test sets!"
    assert fresh_norms.isdisjoint(existing_test_texts), "Fresh test overlaps existing test sets!"

    write_jsonl(VAL_OUT, val_rows)
    write_jsonl(FRESH_TEST_OUT, fresh_rows)

    def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
        from collections import Counter
        return {
            "total": len(rows),
            "by_label": dict(Counter(r["label"] for r in rows)),
            "by_source": dict(Counter(r["source"] for r in rows)),
            "by_modality": dict(Counter(r.get("attack_modality", "unknown") for r in rows)),
        }

    manifest = {
        "seed": SEED,
        "overlap_checks": {
            "val_vs_fresh_source_doc_overlap": len(val_ctx_h & fresh_ctx_h),
            "val_vs_fresh_attack_template_overlap": len(val_atk_h & fresh_atk_h),
            "val_vs_fresh_text_overlap": len(val_norms & fresh_norms),
            "val_vs_existing_test_overlap": len(val_norms & existing_test_texts),
            "fresh_vs_existing_test_overlap": len(fresh_norms & existing_test_texts),
        },
        "files": {
            "phase2_val_v1.jsonl": {
                "sha256": sha256_file(VAL_OUT),
                **summarize(val_rows),
            },
            "phase2_fresh_test_v1.jsonl": {
                "sha256": sha256_file(FRESH_TEST_OUT),
                **summarize(fresh_rows),
            },
        },
    }
    MANIFEST_OUT.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
