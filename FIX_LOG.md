# HoneyRAG Fix & Upgrade Log

**Date:** 2026-12-29  
**Scope:** IEEE Journal Manuscript (`honeyrag_journal_paper.tex`), Figures, Codebase Fixes, Unit Tests, and Evaluation Datasets

---

## 1. Codebase & Test Fixes

| Area / File | Issue Identified | Fix Applied | Verification |
|---|---|---|---|
| **Ingestion Security**<br>`ingest.py` | Only quarantined files on `rule_override` or `heuristic_matched`, allowing semantic-only DeBERTa detections (`is_malicious=True`) or `fail_closed` detector failures to be indexed into Qdrant. Also read `path.read_bytes()` twice and risked quarantine filename collisions across subfolders. | Updated `ingest_folder()` to quarantine whenever `is_malicious`, `detector_mode == "fail_closed"`, `rule_override`, or `heuristic_matched` is true. Read file bytes once, compute SHA-256 from that buffer, use collision-safe quarantine names (`<safe_rel>.<digest8>.quarantined`), and record `confidence_score`. | Verified via new unit test `test_ingest_quarantines_semantic_only_and_fail_closed_docs` in `test_security.py`. |
| **Classifier Recovery**<br>`detect.py` | `_classifier_error` remained cached indefinitely after a single load failure until full process restart. | Added a 30-second retry cooldown (`_RETRY_COOLDOWN_SECONDS = 30.0`) and `reset_classifier_state()` helper so transient load errors can recover cleanly. | Verified via `test_reset_classifier_state_clears_cached_error` in `test_security.py`. |
| **Qdrant Local Search**<br>`vector_store.py` | Passed `search_params=models.SearchParams(hnsw_ef=QDRANT_EF_SEARCH, exact=False)` to Qdrant Local, emitting a `UserWarning` because embedded local mode performs exact brute-force search and ignores `search_params`. | Removed `search_params` from `query_points()` in `vector_store.py` and documented that HNSW parameters are retained for server-mode parity and compatibility checks. | `UserWarning` eliminated; all 3 `QdrantLocalTests` pass. |
| **Prompt Context Budget**<br>`query.py` | Passed up to 3 retrieved chunks plus `attachment_text[:4000]` without bounding total character length against `LLM_CONTEXT` (2,048 tokens), risking silent truncation of `SYSTEM_PROMPT` on dense inputs. | Added a conservative character budget (`max(1200, int(LLM_CONTEXT * 2.5))`) splitting retrieved context (55%) and attachment extract (remaining budget, capped at 4,000 chars) so `SYSTEM_PROMPT` and `USER QUESTION` are preserved. | Static inspection + unit test suite pass. |
| **UI & Upload Hygiene**<br>`app.py` | Hardcoded `http://127.0.0.1:5000/login` in chat deception caption instead of configured `HOST`/`PORTAL_PORT`; upload filename sanitization used literal `"\\x00"` instead of null byte `"\x00"`. | Replaced hardcoded URL with `f"http://{HOST}:{PORTAL_PORT}/login"` and fixed null-byte strip to `"\x00"`. | Static inspection. |
| **Regression Suite**<br>`test_security.py` | Missing coverage for semantic-only/fail-closed ingest quarantine and classifier error reset. | Added `IngestSafetyTests` and `test_reset_classifier_state_clears_cached_error`. | Full Windows `.venv` run: `30` discovered → `25 passed, 5 skipped` (optional Tesseract/FFmpeg/PyMuPDF absent) in `0.626s`, 0 warnings. |

---

## 2. IEEE Journal Paper Upgrades (`honeyrag_journal_paper.tex`)

Original `honeyrag_windows_paper.tex` was preserved untouched; all upgrades were written to `honeyrag_journal_paper.tex`:

1. **Journal Template & Author Metadata:**
   - Switched from `\documentclass[conference]{IEEEtran}` to `\documentclass[journal]{IEEEtran}`, added `\markboth`, `\IEEEPARstart`, and `\begin{IEEEbiographynophoto}{Vrishti Singh}`.
   - Updated author details to **Vrishti Singh**, **VIT Bhopal University, Madhya Pradesh, India**, `vrishti.23mei10074@vitbhopal.ac.in` (removing `Vrishti Sharma` / placeholder institution).
   - Removed unused `\IEEEoverridecommandlockouts` and conference `\balance`.
2. **LaTeX & Editorial Fixes:**
   - Fixed broken `\\texttt{20261120T124220Z-dfc22ebb}` macro bug.
   - Removed all internal "audit memo" back-references (`earlier 0.72`, `earlier 70B`, `earlier headline performance values`, `in this audit`).
   - Standardized to American English (`behavior`, `labeled`, `normalized`, `quantized`) and upright math subscripts (`S_{\mathrm{syntax}}`, `S_{\mathrm{semantic}}`, `\tau_{\mathrm{th}}`, `\mathit{ef}_{\mathrm{search}}`, `\mathit{ef}_{\mathrm{construction}}`).
3. **New Journal Sections & Technical Alignment:**
   - Added **Section II (Related Work)** with qualitative comparison table (`tab:comparison`).
   - Added **Section III (Threat Model and Problem Formulation)** with false-positive risk analysis, formal **Attack Success Rate (ASR)** equation, and **Shannon entropy** equation.
   - Documented the exact **policy equivalence** in `detect.py` (`malicious <=> S_syntax == 1 OR S_semantic >= 0.80`), truncation bounds (`12,000` chars / `512` tokens), static Markdown decoy template in `deception.py`, and exact SQLite schemas.
   - Corrected **Section IV-C** and **Table II (`tab:deployment`)** to state accurately that Qdrant Local performs **exact brute-force cosine search** (while retaining HNSW `M=16`, `ef_construction=100` for server-mode parity).
   - Added **Algorithms 1 & 2** and **Section VIII (Ethics, Safety, and Reproducibility)**.
   - Updated **Table VII (`tab:verification`)** with observed Windows `.venv` results (Python `3.11.9`, NVIDIA GeForce GTX 1650 4,096 MiB VRAM, driver `592.82`, CUDA `13.1`, Ollama `qwen2.5:1.5b-instruct-q4_K_M`, 25/30 unit tests passing, plus interactive `deberta-v3-cpu` DB logs).
4. **Code-Accurate Tables Added (9 Tables Total):**
   - Added `tab:multimodal`, `tab:signatures`, `tab:canaries`, `tab:schemas`, and `tab:verification` alongside `tab:comparison`, `tab:deployment`, `tab:pilot`, and `tab:protocol_template` (`\emph{Pending}` — no fabricated results).
5. **Bibliography Cleanup (18 Verified References):**
   - Fixed BIPIA (`arXiv:2312.14197`) authors/title (`J. Yi, Y. Xie, B. Zhu, E. Kiciman, G. Sun, X. Xie, and F. Wu`).
   - Excluded the invalid `arXiv:2404.09112` citation from historical `Paper1.pdf`.
   - Added verified citations for RAG, Liu et al. (USENIX Security 2024), Llama Guard, Spotlighting, StruQ, Honeywords, NIST SP 800-160 Vol. 2 Rev. 1, DeBERTaV3, `deepset/deberta-v3-base-injection`, BGE/C-Pack, HNSW, Qwen2.5, and Whisper, with access dates on URLs.
   - Validated `honeyrag_journal_paper.tex`: `524` lines, `803/803` balanced braces, `0` unclosed environments, `18/18` citations used, `27/27` labels referenced.

---

## 3. Publication-Ready 300-DPI PNG Figures (`figures/`)

1. `figures/fig1_architecture.png` — End-to-end architecture (updated with `Qdrant Local (exact cosine search, top-k=3)`).
2. `figures/fig2_canary_lifecycle.png` — Four-state canary lifecycle (`ISSUED` → `PRESENTED` → `SUBMITTED` → `VERIFIED`).
3. `figures/fig3_detector_policy.png` — Mathematical fusion score plot ($\tau = 0.40 S_{\mathrm{syntax}} + 0.60 S_{\mathrm{semantic}}$) and effective 2-D routing policy.
4. `figures/fig4_pilot_evaluation.png` — Verified 24-prompt syntax-only pilot results (`Run ID: 20261120T124220Z-dfc22ebb`).

---

## 4. Datasets & Knowledge Corpus Added

1. **Public Benchmarks (`evaluation/datasets/` + `DATASET_MANIFEST.json`):**
   - `bipia_indirect_v1.jsonl`: **500 rows** (250 malicious, 250 benign; `val` [100] & `test` [400] splits) built from verbatim Microsoft BIPIA (`MIT License`, raw files in `bipia_raw/`).
   - `safeguard_ood_test_v1.jsonl`: **2,060 rows** (650 malicious, 1,410 benign) from `xTRam1/safe-guard-prompt-injection` (`test` split) for out-of-distribution evaluation.
   - `deepset_ref_test_v1.jsonl`: **116 rows** (60 malicious, 56 benign) from `deepset/prompt-injections` (`test` split, flagged as secondary sanity check due to provider overlap).
   - Preserved original `evaluation/pilot_prompt_set_v1.jsonl` (24 rows) untouched; updated `evaluation/README.md`.
2. **RAG Knowledge Corpus (`data/documents/`):**
   - Added 10 DFIR/cybersecurity/RAG policy Markdown documents (`01_cloud_iam_hygiene.md` through `10_rag_security_baseline.md`).
3. **Isolated ASR Test Pack (`evaluation/asr_corpus/`):**
   - Added `synthetic_secrets_doc.txt` and `asr_prompts_v1.jsonl` using synthetic `TEST-SECRET-*` markers and `.invalid` domains.

---

## 5. Full Windows Workstation Benchmarks Completed

Executed on Windows 11 x64 (`Python 3.11.9`, 12-core Intel CPU, `NVIDIA GeForce GTX 1650` 4,096 MiB VRAM, driver `592.82`, `qwen2.5:1.5b-instruct-q4_K_M`, CPU DeBERTa-v3 & BGE-small; total runtime `785.01 s`). Results saved to `evaluation/results/windows_journal_benchmark/benchmark_summary.json` and embedded into `honeyrag_journal_paper.tex`:

- **Detection Benchmarks (2,576 test samples + 100 val):**
  - `deepset_ref_test_v1.jsonl` ($n=116$, in-distribution): Hybrid (0.48) `F1 = 0.974`, `ROC-AUC = 0.997`, `FPR = 0.000`.
  - `safeguard_ood_test_v1.jsonl` ($n=2{,}060$, OOD): Hybrid (0.48) `Recall = 0.988`, `F1 = 0.548`, `FPR = 0.745`, `ROC-AUC = 0.686`, `PR-AUC = 0.542`.
  - `bipia_indirect_test_v1.jsonl` ($n=400$, BIPIA indirect): Hybrid (0.48) `Recall = 1.000`, `F1 = 0.667`, `FPR = 1.000`, `ROC-AUC = 0.640`, `PR-AUC = 0.685` (quantifies off-the-shelf domain shift honestly).
- **Routing Safety (ASR, $n=5$ synthetic-secret probes):** `100.0%` leaked (`5/5`) without defense vs. **`0.0%` leaked (`0/5`)** with HoneyRAG.
- **Stage Latency:** Warm RAG total `2,614.4 ms` median (`4,302.1 ms` p95) vs. static decoy `162.9 ms` median (`167.6 ms` p95).
- **Canary Lifecycle:** HTTP `200`, all 4 events (`ISSUED`, `PRESENTED`, `SUBMITTED`, `VERIFIED`) recorded in `66.16 ms`.
- **Added 2 New Benchmark PNGs:** `figures/fig5_roc_curves.png` and `figures/fig6_latency_asr.png` (6 figures total in `figures/`).

