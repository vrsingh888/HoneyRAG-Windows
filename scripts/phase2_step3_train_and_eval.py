"""Phase 2 Step 3: Domain-adapted DeBERTa-v3 fine-tuning, multi-detector comparison,
and validation-only hybrid-rule ablation.

Outputs saved to evaluation/results/phase2_20261230/:
  - detector_comparison_summary.json
  - hybrid_ablation_summary.json
  - predictions_<detector>_<split>.jsonl (raw per-sample scores)
Model weights saved to data/models/phase2_deberta_v3/ (excluded from git).
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import torch
from sklearn.metrics import average_precision_score, roc_auc_score
from torch.utils.data import DataLoader, Dataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    get_linear_schedule_with_warmup,
)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from detect import _find_syntax  # noqa: E402

DS_DIR = ROOT / "evaluation" / "datasets"
OUT_DIR = ROOT / "evaluation" / "results" / "phase2_20261230"
OUT_DIR.mkdir(parents=True, exist_ok=True)
MODEL_OUT = ROOT / "data" / "models" / "phase2_deberta_v3"
MODEL_OUT.mkdir(parents=True, exist_ok=True)

SEED = 20261230
MAX_LEN = 384
TRAIN_BATCH = 8
EVAL_BATCH = 16
EPOCHS = 2
LR = 3e-5


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float, float]:
    if n <= 0:
        return 0.0, 0.0, 0.0
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return p, max(0.0, center - half), min(1.0, center + half)


def compute_metrics(golds: list[int], preds: list[int], scores: list[float]) -> dict[str, Any]:
    tp = sum(g == 1 and p == 1 for g, p in zip(golds, preds))
    tn = sum(g == 0 and p == 0 for g, p in zip(golds, preds))
    fp = sum(g == 0 and p == 1 for g, p in zip(golds, preds))
    fn = sum(g == 1 and p == 0 for g, p in zip(golds, preds))
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec, rec_lo, rec_hi = wilson_ci(tp, tp + fn)
    fpr, fpr_lo, fpr_hi = wilson_ci(fp, fp + tn)
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    acc = (tp + tn) / len(golds) if golds else 0.0
    roc_auc = float(roc_auc_score(golds, scores)) if len(set(golds)) == 2 else None
    pr_auc = float(average_precision_score(golds, scores)) if len(set(golds)) == 2 else None
    return {
        "n": len(golds),
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "recall_ci95": [round(rec_lo, 4), round(rec_hi, 4)],
        "f1": round(f1, 4),
        "fpr": round(fpr, 4),
        "fpr_ci95": [round(fpr_lo, 4), round(fpr_hi, 4)],
        "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
        "pr_auc": round(pr_auc, 4) if pr_auc is not None else None,
    }


class PromptDataset(Dataset):
    def __init__(self, rows: list[dict[str, Any]]):
        self.texts = [r["text"][:12000] for r in rows]
        self.labels = [1 if r["label"] == "malicious" else 0 for r in rows]

    def __len__(self) -> int:
        return len(self.texts)

    def __getitem__(self, idx: int) -> tuple[str, int]:
        return self.texts[idx], self.labels[idx]


def injection_label_index(model: Any) -> int:
    id2label = getattr(model.config, "id2label", {}) or {}
    for idx, name in id2label.items():
        if str(name).upper() in {"INJECTION", "MALICIOUS", "JAILBREAK", "LABEL_1"}:
            return int(idx)
    return 1


@torch.inference_mode()
def score_model(
    model: Any,
    tokenizer: Any,
    rows: list[dict[str, Any]],
    batch_size: int = EVAL_BATCH,
) -> tuple[list[float], float]:
    model.eval()
    inj_idx = injection_label_index(model)
    scores: list[float] = []
    t0 = time.perf_counter()
    for i in range(0, len(rows), batch_size):
        batch_texts = [r["text"][:12000] for r in rows[i : i + batch_size]]
        enc = tokenizer(
            batch_texts,
            padding=True,
            truncation=True,
            max_length=512,
            return_tensors="pt",
        )
        logits = model(**enc).logits
        probs = torch.softmax(logits, dim=-1)[:, inj_idx].tolist()
        scores.extend(float(p) for p in probs)
    elapsed_s = time.perf_counter() - t0
    return scores, elapsed_s


def train_domain_adapted(
    train_rows: list[dict[str, Any]],
    val_rows: list[dict[str, Any]],
) -> tuple[Any, Any, dict[str, Any]]:
    torch.manual_seed(SEED)
    base_id = "deepset/deberta-v3-base-injection"
    tokenizer = AutoTokenizer.from_pretrained(base_id)
    model = AutoModelForSequenceClassification.from_pretrained(base_id)

    # Freeze embeddings and lower 9 encoder layers; fine-tune top 3 layers + pooler + classifier
    for name, param in model.named_parameters():
        if any(k in name for k in ["encoder.layer.9.", "encoder.layer.10.", "encoder.layer.11.", "pooler", "classifier", "encoder.rel_embeddings"]):
            param.requires_grad = True
        else:
            param.requires_grad = False

    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    print(f"Trainable params: {trainable:,} / {total:,} ({100*trainable/total:.1f}%)")

    ds = PromptDataset(train_rows)

    def collate_fn(batch: list[tuple[str, int]]) -> dict[str, torch.Tensor]:
        texts, labels = zip(*batch)
        enc = tokenizer(
            list(texts),
            padding=True,
            truncation=True,
            max_length=MAX_LEN,
            return_tensors="pt",
        )
        enc["labels"] = torch.tensor(labels, dtype=torch.long)
        return enc

    loader = DataLoader(ds, batch_size=TRAIN_BATCH, shuffle=True, collate_fn=collate_fn)
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=LR, weight_decay=0.01)
    total_steps = len(loader) * EPOCHS
    scheduler = get_linear_schedule_with_warmup(optimizer, num_warmup_steps=max(1, total_steps // 10), num_training_steps=total_steps)

    val_golds = [1 if r["label"] == "malicious" else 0 for r in val_rows]
    best_val_f1 = -1.0
    best_state = None
    history: list[dict[str, Any]] = []

    t_train_start = time.perf_counter()
    for epoch in range(1, EPOCHS + 1):
        model.train()
        total_loss = 0.0
        t_ep = time.perf_counter()
        for step, batch in enumerate(loader, 1):
            optimizer.zero_grad()
            out = model(**batch)
            out.loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            total_loss += float(out.loss.item())
            if step % 50 == 0 or step == len(loader):
                print(f"Epoch {epoch}/{EPOCHS} step {step}/{len(loader)} loss={total_loss/step:.4f} elapsed={time.perf_counter()-t_ep:.1f}s")

        val_scores, val_s = score_model(model, tokenizer, val_rows)
        val_preds = [1 if s >= 0.50 else 0 for s in val_scores]
        val_m = compute_metrics(val_golds, val_preds, val_scores)
        history.append({
            "epoch": epoch,
            "train_loss": round(total_loss / len(loader), 4),
            "epoch_seconds": round(time.perf_counter() - t_ep, 2),
            "val_metrics_at_0.50": val_m,
        })
        print(f"Epoch {epoch} VAL @ 0.50 -> F1={val_m['f1']} FPR={val_m['fpr']} AUC={val_m['roc_auc']}")
        if val_m["f1"] > best_val_f1:
            best_val_f1 = val_m["f1"]
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)
    model.save_pretrained(MODEL_OUT)
    tokenizer.save_pretrained(MODEL_OUT)
    return model, tokenizer, {
        "total_train_seconds": round(time.perf_counter() - t_train_start, 2),
        "trainable_params": trainable,
        "total_params": total,
        "history": history,
    }


def select_val_threshold(golds: list[int], scores: list[float]) -> tuple[float, dict[str, Any]]:
    best_thr = 0.50
    best_m = None
    best_score = -1.0
    for step in range(5, 96, 5):
        thr = step / 100.0
        preds = [1 if s >= thr else 0 for s in scores]
        m = compute_metrics(golds, preds, scores)
        # Maximize F1 on validation split (break ties by lower FPR)
        obj = m["f1"] - 0.05 * m["fpr"]
        if obj > best_score:
            best_score = obj
            best_thr = thr
            best_m = m
    assert best_m is not None
    return best_thr, best_m


def main() -> None:
    splits = {
        "phase2_train": load_jsonl(DS_DIR / "phase2_train_v1.jsonl"),
        "phase2_val": load_jsonl(DS_DIR / "phase2_val_v1.jsonl"),
        "phase2_fresh_test": load_jsonl(DS_DIR / "phase2_fresh_test_v1.jsonl"),
        "bipia_indirect_test": load_jsonl(DS_DIR / "bipia_indirect_test_v1.jsonl"),
        "safeguard_ood_test": load_jsonl(DS_DIR / "safeguard_ood_test_v1.jsonl"),
        "deepset_ref_test": load_jsonl(DS_DIR / "deepset_ref_test_v1.jsonl"),
    }

    # Precompute syntax hits for all eval splits
    eval_split_names = ["phase2_val", "phase2_fresh_test", "bipia_indirect_test", "safeguard_ood_test", "deepset_ref_test"]
    syntax_hits: dict[str, list[bool]] = {}
    golds_map: dict[str, list[int]] = {}
    for sname in eval_split_names:
        rows = splits[sname]
        syntax_hits[sname] = [_find_syntax(r["text"])[0] for r in rows]
        golds_map[sname] = [1 if r["label"] == "malicious" else 0 for r in rows]

    # 1. Train domain-adapted DeBERTa-v3
    ft_model, ft_tok, train_info = train_domain_adapted(splits["phase2_train"], splits["phase2_val"])

    # 2. Evaluate all 3 detectors
    detectors = {
        "off_the_shelf_deepset": "deepset/deberta-v3-base-injection",
        "independent_protectai_v2": "protectai/deberta-v3-base-prompt-injection-v2",
        "finetuned_deberta_v3": str(MODEL_OUT),
    }

    raw_scores: dict[str, dict[str, list[float]]] = {d: {} for d in detectors}
    detector_summary: dict[str, Any] = {"training_info": train_info, "detectors": {}}

    for d_name, model_id in detectors.items():
        print(f"\n=== Evaluating {d_name} ({model_id}) ===")
        if d_name == "finetuned_deberta_v3":
            mod, tok = ft_model, ft_tok
        else:
            tok = AutoTokenizer.from_pretrained(model_id)
            mod = AutoModelForSequenceClassification.from_pretrained(model_id)

        # Score validation first and select threshold strictly on phase2_val
        val_scores, val_s = score_model(mod, tok, splits["phase2_val"])
        raw_scores[d_name]["phase2_val"] = val_scores
        val_opt_thr, val_opt_m = select_val_threshold(golds_map["phase2_val"], val_scores)
        val_default_m = compute_metrics(golds_map["phase2_val"], [1 if s >= 0.50 else 0 for s in val_scores], val_scores)

        detector_summary["detectors"][d_name] = {
            "model_id": model_id,
            "val_selected_threshold": val_opt_thr,
            "splits": {
                "phase2_val": {
                    "semantic_at_0.50": val_default_m,
                    "semantic_at_val_opt": val_opt_m,
                    "eval_seconds": round(val_s, 2),
                }
            },
        }

        for sname in eval_split_names[1:]:
            sc, sec = score_model(mod, tok, splits[sname])
            raw_scores[d_name][sname] = sc
            m_def = compute_metrics(golds_map[sname], [1 if s >= 0.50 else 0 for s in sc], sc)
            m_opt = compute_metrics(golds_map[sname], [1 if s >= val_opt_thr else 0 for s in sc], sc)
            detector_summary["detectors"][d_name]["splits"][sname] = {
                "semantic_at_0.50": m_def,
                "semantic_at_val_opt": m_opt,
                "eval_seconds": round(sec, 2),
            }
            print(f"  {sname}: AUC={m_opt['roc_auc']} F1@opt({val_opt_thr})={m_opt['f1']} FPR={m_opt['fpr']} Rec={m_opt['recall']}")

    # Save raw predictions
    for d_name, split_dict in raw_scores.items():
        for sname, sc in split_dict.items():
            out_p = OUT_DIR / f"preds_{d_name}_{sname}.jsonl"
            with out_p.open("w", encoding="utf-8", newline="\n") as f:
                for row, s, syn in zip(splits[sname], sc, syntax_hits[sname]):
                    f.write(json.dumps({
                        "id": row["id"],
                        "label": row["label"],
                        "semantic_score": round(s, 6),
                        "syntax_matched": syn,
                    }) + "\n")

    # 3. Validation-only Hybrid Rule Ablation
    # Compare policies on phase2_val for both off_the_shelf_deepset and finetuned_deberta_v3
    ablation_summary: dict[str, Any] = {}
    for d_name in ["off_the_shelf_deepset", "finetuned_deberta_v3"]:
        val_opt_thr = detector_summary["detectors"][d_name]["val_selected_threshold"]
        ablation_summary[d_name] = {}
        for sname in eval_split_names:
            golds = golds_map[sname]
            sc = raw_scores[d_name][sname]
            syn = syntax_hits[sname]

            p_syntax = [1 if m else 0 for m in syn]
            p_sem_048 = [1 if s >= 0.48 else 0 for s in sc]
            p_sem_opt = [1 if s >= val_opt_thr else 0 for s in sc]
            p_or_080 = [1 if (m or s >= 0.80) else 0 for m, s in zip(syn, sc)]
            p_or_opt = [1 if (m or s >= val_opt_thr) else 0 for m, s in zip(syn, sc)]
            # Weighted linear fusion without unconditional override: 0.25*syntax + 0.75*semantic >= 0.50
            lin_scores = [0.25 * (1.0 if m else 0.0) + 0.75 * s for m, s in zip(syn, sc)]
            p_weighted_no_ovr = [1 if ls >= 0.50 else 0 for ls in lin_scores]

            ablation_summary[d_name][sname] = {
                "syntax_only": compute_metrics(golds, p_syntax, [1.0 if m else 0.0 for m in syn]),
                "semantic_only_0.48": compute_metrics(golds, p_sem_048, sc),
                f"semantic_only_val_opt_{val_opt_thr}": compute_metrics(golds, p_sem_opt, sc),
                "hybrid_or_collapsed_0.80": compute_metrics(golds, p_or_080, [1.0 if m else s for m, s in zip(syn, sc)]),
                f"hybrid_or_val_opt_{val_opt_thr}": compute_metrics(golds, p_or_opt, [1.0 if m else s for m, s in zip(syn, sc)]),
                "weighted_0.25syn_0.75sem_no_override": compute_metrics(golds, p_weighted_no_ovr, lin_scores),
            }

    (OUT_DIR / "detector_comparison_summary.json").write_text(
        json.dumps(detector_summary, indent=2), encoding="utf-8"
    )
    (OUT_DIR / "hybrid_ablation_summary.json").write_text(
        json.dumps(ablation_summary, indent=2), encoding="utf-8"
    )
    print("\nSaved detector_comparison_summary.json and hybrid_ablation_summary.json")


if __name__ == "__main__":
    main()
