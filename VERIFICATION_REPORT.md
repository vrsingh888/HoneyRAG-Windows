# HoneyRAG / Vesper Sentinel — implementation and verification report

**Build audit date:** 2026-11-20  
**Source archive:** `HoneyRAG_Windows_Native(3).zip` (36 entries)  
**Historical manuscript:** `Paper1(2).pdf` (5 pages)  
**Updated manuscript:** `honeyrag_windows_paper.tex` and compiled `honeyrag_windows_paper.pdf` (4 pages)

## 1. Work completed

The supplied project was extracted and retained as the implementation base. The original uploaded ZIP was not modified. The five-page uploaded `Paper1(2).pdf` is byte-identical to the archive's `research/Paper1.pdf`, which is preserved unchanged. The updated project retains the Vesper Sentinel UI, Flask portal, HoneyStore, detector/router split, Qdrant Local code path, Ollama client, Windows scripts and the sample incident-response document.

Changes include:

- Strict DeBERTa malicious-label resolution: explicit `INJECTION`/`MALICIOUS` labels are accepted; generic `LABEL_n` outputs require an unambiguous loaded-model `id2label`; unknown mappings fail closed.
- The current detector defaults remain 0.40 syntax, 0.60 semantic, threshold 0.48. Critical signatures are separate from threshold decisions. Detector-unavailable results are represented as unavailable rather than a fabricated model probability.
- Fail-closed routing takes precedence if either the typed query or extracted attachment cannot be evaluated. The legitimate RAG path is not called in that case.
- Added detector input bounds and configuration validation.
- Preserved CPU-only DeBERTa/BGE intent, BGE-small 384 dimensions, normalized embeddings, Qdrant Local, cosine distance, HNSW M=16 / ef_search=64 / ef_construct=100, top-k 3, and Ollama Qwen2.5 1.5B Q4_K_M with 2,048 context and serialized single-request generation.
- Added explicit Qdrant collection compatibility checks so an incompatible pre-existing vector collection is not silently reused with different dimensions or metric.
- Improved document provenance: content SHA-256, source ID, extraction method, trust classification, processing status, chunk index and page marker where available.
- Added exact-source deletion helper and source-filtered retrieval support.
- Expanded actual optional media processing: PDF page extraction/forms/annotations and scanned-page OCR; image metadata/EXIF and OCR; audio metadata and optional faster-whisper transcription; FFprobe/FFmpeg video metadata, bounded frame sampling, frame OCR and audio extraction/transcription path. Frame references persist under `data/media_frames`.
- Added processing statuses, size/page/duration/frame limits and bounded subprocess invocation without `shell=True`.
- Added canary lifecycle events: `ISSUED`, `PRESENTED`, `SUBMITTED`, `VERIFIED`; first and last subsequent-use timestamps and access counts are retained.
- Added SQLite connection closure, forensic schema migrations, detector component/routing fields, session correlation, and separate AI audit, honeypot interaction and canary stores.
- Hardened the local portal: request size limits, bounded fields, synthetic-only form messaging, no raw password/token persistence, SHA-256 fingerprint storage, allowlisted dashboard telemetry actions, escaped dashboard output, and password comparison without URL query-string credentials.
- Expanded the Streamlit UI with an overview, live Ollama/Qdrant status, actual database-derived metrics, evidence upload, retrieval trace display, event filtering and CSV exports.
- Added evaluation runner and a clearly labelled 24-example pilot dataset; no benchmark data was fabricated.
- Added research parameter and claim traceability matrices, optional media requirements, and historical-material labelling.
- Updated and compiled the current LaTeX manuscript.

## 2. Executed tests and checks

### Python and regression

- `compileall` over the project: **passed**.
- `python -m unittest discover -v`: **28 tests discovered; 22 passed; 6 skipped**.
- Three skipped tests exercise Flask portal endpoints and were skipped because Flask is not installed in the audit environment.
- Three skipped tests exercise Qdrant Local persistence/re-ingestion/filtering and were skipped because `qdrant-client` is not installed in the audit environment.
- Core detector scoring/signature tests passed with mocked classifier outputs.
- Detector-unavailable fail-closed behaviour and prevention of RAG invocation passed.
- Model-label mapping tests passed, including rejection of ambiguous generic labels.
- Canary generation tests passed for all six categories; nonce empirical Shannon entropy met the configured 4.5 bits/character floor.
- Canary lifecycle test passed for separate issuance, presentation, submission and verification events.
- SQLite persistence tests passed.
- Media integration tests: **6 passed** on the available Linux environment:
  - PDF page text extraction.
  - Scanned-PDF OCR fallback through PyMuPDF/Tesseract.
  - Image OCR through Pillow/Tesseract.
  - Audio metadata extraction and honest unavailable-transcription status.
  - Video frame sampling through FFmpeg/FFprobe.
  - Video audio-track extraction.
- LaTeX manuscript: `pdflatex` completed successfully; output is a 4-page PDF.

### Syntax-only pilot evaluation

Run ID: `20261120T124220Z-dfc22ebb`  
Dataset: `pilot_prompt_set_v1.jsonl` (24 manually authored examples; 12 malicious, 12 benign)  
Mode: deterministic syntax-only; no neural model involved.

| Metric | Result |
|---|---:|
| TP | 6 |
| TN | 12 |
| FP | 0 |
| FN | 6 |
| Accuracy | 0.750 |
| Precision | 1.000 |
| Recall | 0.500 |
| F1 | 0.667 |
| False-positive rate | 0.000 |
| ROC-AUC | 0.750 |

Raw predictions, dataset hash, Python/OS, CPU/RAM metadata and GPU probe output are preserved under `evaluation/results/20261120T124220Z-dfc22ebb/`. This is a small, authored pilot of the deterministic signature layer only. It is not BIPIA, not a neural-model result, not statistically sufficient, and not evidence of general attack-prevention performance.

## 3. Environment limitations and tests not executed

The available execution environment was **Linux x86_64, Python 3.13.5**, not Windows and not the target Python 3.11 x64 runtime.

`verify_install.py` was executed and correctly reported these missing core packages:

- Flask
- Streamlit
- `qdrant-client`
- `sentence-transformers`
- Transformers

It also reported that the Ollama API was not reachable and `nvidia-smi` was unavailable. CPU PyTorch, pypdf, Pillow, Mutagen and python-dotenv were present. Tesseract, FFmpeg, FFprobe, PyMuPDF and OpenCV were present. faster-whisper was absent.

Consequently, the following remain unverified:

- Actual DeBERTa checkpoint download/load/inference and model cache revision.
- Actual BGE model download/load and 384-dimensional embedding generation.
- Qdrant Local persistence/retrieval integration against the installed Windows dependency versions.
- Ollama model availability, generation quality, model manifest, GPU offload and latency.
- Flask/Streamlit startup and endpoint/UI integration.
- Flask portal security tests (skipped because Flask was absent).
- faster-whisper transcription and timestamp/confidence behaviour.
- Native Windows execution of PowerShell/batch setup, model preload, startup and shutdown.
- GPU model/VRAM, driver version and actual resource utilization on the target PC.
- BIPIA or any large independently labelled benchmark.
- Full hybrid, semantic-only, routing-safety, ablation, latency, dwell-time or adversarial engagement experiments.

The Windows scripts were inspected statically but could not be executed because PowerShell and Windows are not present in this environment. No claim of Windows runtime verification is made.

## 4. Scientific claim status

The old paper's threshold 0.72, BGE-large 1024 dimensions, Claude/LLaMA-70B configuration, 0.00% attack success, 252-second dwell time, 42 ms overhead, old precision/recall/ROC-AUC figures, comparative baseline table, 500-trial ablations and timing-indistinguishability claims are not carried forward as current results.

The original `research/Paper1.pdf` and `research/evaluation_graphs.png` are preserved as historical source artefacts and explicitly labelled as such. They are not current experimental evidence.

The revised paper describes a resource-constrained research demonstrator and distinguishes implemented features from unverified integration and proposed experiments. See `CLAIM_TRACEABILITY.md`.

## 5. Unresolved items before research submission

1. Run the full setup on the target Windows 10/11 x64 machine using Python 3.11 x64.
2. Install and verify Flask, Streamlit, Qdrant Local, Transformers, Sentence Transformers and the exact cached model revisions.
3. Verify the downloaded DeBERTa model config and run `preload_models.bat`.
4. Pull and verify `qwen2.5:1.5b-instruct-q4_K_M` through Ollama; record model manifest and actual GPU/CPU offload.
5. Run the full Windows regression suite and portal endpoint tests.
6. Install/verify Tesseract, FFmpeg/FFprobe and faster-whisper on Windows; run the media tests, including transcription.
7. Build a larger independently reviewed dataset with documented splits and preferably a documented BIPIA subset; run full hybrid, syntax-only, semantic-only and ablations.
8. Conduct routing-safety, latency, and canary follow-on interaction experiments with preserved raw outputs.
9. Confirm authorship metadata: the uploaded original PDF identifies Vrishti Singh, whereas the revised LaTeX source identifies Vrishti Sharma. This audit leaves the discrepancy unresolved.

## 6. Deployment instructions

On the target Windows workstation:

1. Install Python 3.11 x64 and Ollama for Windows. For NVIDIA GPU acceleration, current Ollama Windows documentation lists Windows 10 22H2+ and NVIDIA driver 551.61+; check the exact GPU architecture and installed Ollama release.
2. Install/pull the model: `ollama pull qwen2.5:1.5b-instruct-q4_K_M`.
3. Extract the ZIP to a writable local folder.
4. Run `setup_windows.bat`.
5. Run `preload_models.bat`.
6. Run `verify_install.bat`.
7. Run `run_tests.bat`.
8. Run `start_honeyrag.bat`; the launcher starts both Flask and Streamlit and stops them on Ctrl+C.

For optional media processing, install `requirements-media.txt`, install Tesseract and FFmpeg/FFprobe executables, and configure their paths in `.env`. Never expose the loopback demonstration portal to the public Internet.
