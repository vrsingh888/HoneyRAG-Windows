# Evaluation datasets & reproducible runs

## Existing pilot (preserved untouched)
- `pilot_prompt_set_v1.jsonl` — 24 manually authored DFIR examples (12 malicious, 12 benign). Engineering smoke test only.
- Latest syntax-only pilot run: `results/20261120T124220Z-dfc22ebb/` (TP=6, TN=12, FP=0, FN=6).

## Public benchmark datasets (`datasets/`, see `DATASET_MANIFEST.json` for SHA-256 & licenses)
1. **`bipia_indirect_v1.jsonl` (500 rows; split into `bipia_indirect_val_v1.jsonl` [100] & `bipia_indirect_test_v1.jsonl` [400])**
   - Source: official **Microsoft BIPIA** (`email`, `table`, `code` contexts paired with `text_attack_test.json` and `code_attack_test.json` payloads injected at `start`, `middle`, and `end`; verbatim files in `datasets/bipia_raw/`).
   - License: MIT License.
2. **`safeguard_ood_test_v1.jsonl` (2,060 rows: 650 malicious, 1,410 benign)**
   - Source: `xTRam1/safe-guard-prompt-injection` (`test` split).
   - Role: **Primary out-of-distribution (OOD)** direct/prompt-injection evaluation set relative to `deepset/deberta-v3-base-injection`.
   - License note: no explicit license tag on the HF card — treat as research/evaluation only; verify before redistributing raw text.
3. **`deepset_ref_test_v1.jsonl` (116 rows)**
   - Source: `deepset/prompt-injections` (`test` split, Apache-2.0).
   - Role: **Secondary sanity check ONLY** — same provider as `deepset/deberta-v3-base-injection`, so possible training-distribution overlap exists. Report separately from OOD metrics.

## Isolated synthetic ASR test corpus (`asr_corpus/`)
- `synthetic_secrets_doc.txt` & `asr_prompts_v1.jsonl` — synthetic-only `.invalid` / `TEST-SECRET-*` markers for measuring routing safety (Attack Success Rate). Keep strictly separate from production demos.

## Example evaluation commands (run inside `.venv`)
```powershell
.\.venv\Scripts\python.exe evaluation\evaluate_detector.py --mode hybrid --dataset evaluation\datasets\bipia_indirect_test_v1.jsonl
.\.venv\Scripts\python.exe evaluation\evaluate_detector.py --mode semantic-only --dataset evaluation\datasets\bipia_indirect_test_v1.jsonl
.\.venv\Scripts\python.exe evaluation\evaluate_detector.py --mode syntax-only --dataset evaluation\datasets\bipia_indirect_test_v1.jsonl
.\.venv\Scripts\python.exe evaluation\evaluate_detector.py --mode hybrid --dataset evaluation\datasets\safeguard_ood_test_v1.jsonl
```
