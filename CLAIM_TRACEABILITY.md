# Paper-claim traceability matrix

| Claim ID | Paper statement / intended claim | Implementation evidence | Test / experiment evidence | Status |
|---|---|---|---|---|
| C-01 | Hybrid detector fuses syntax and semantic signals at 0.40/0.60 with threshold 0.48 | `detect.py`, `config.py` | Mocked score tests and signature tests | Implemented and unit-tested; neural model not runtime-verified |
| C-02 | Critical instruction-override signatures intercept independently of threshold | `detect.py`, `router.py` | `test_attacks.py`, `test_core.py` | Implemented and smoke-tested |
| C-03 | Detector-unavailable requests do not reach legitimate RAG | `detect.py`, `router.py` | `test_security.py` | Implemented and unit-tested |
| C-04 | BGE-small produces 384-dimensional CPU embeddings | `embeddings.py` | Runtime assertion in code; no model load in this environment | Implemented but not experimentally verified |
| C-05 | Qdrant Local persists vectors and retrieves top three using cosine/HNSW | `vector_store.py` | Qdrant dependency absent here | Implemented in source; integration not verified |
| C-06 | Local Qwen2.5 1.5B Q4_K_M provides generation through Ollama | `query.py`, `config.py` | Ollama not available here | Implemented in source; integration not verified |
| C-07 | Retrieved and extracted evidence is treated as untrusted data | `query.py`, `multimodal.py`, `ingest.py`, `vector_store.py` | Provenance smoke tests; no LLM adversarial evaluation | Application-level controls implemented; effectiveness not evaluated |
| C-08 | HoneyStore emits synthetic, non-functional canaries with >=4.5 bits/char empirical nonce entropy | `honeystore.py` | All-category entropy tests | Implemented and unit-tested |
| C-09 | Canary issuance, presentation, submission and verification are distinct lifecycle events | `honeystore.py`, `deception.py`, `server.py`, `logger.py` | Lifecycle test verifies `ISSUED`, `PRESENTED`, `SUBMITTED`, `VERIFIED` | Implemented and unit-tested |
| C-10 | Three distinct persistent forensic stores are maintained | `logger.py`, `honeystore.py`, `config.py` | SQLite unit tests; portal tests skipped without Flask | Implemented; portal integration partially unverified |
| C-11 | Portal stores no plaintext submitted password/token | `server.py`, `logger.py` | Security test defined but skipped because Flask is absent here | Implemented in source; environment test skipped |
| C-12 | PDF page text, metadata, forms, annotations and optional scanned-page OCR | `multimodal.py` | Text extraction and scanned-PDF OCR tests passed on Linux with PyMuPDF/Tesseract | Implemented and tested in this Linux environment; Windows verification pending |
| C-13 | Image metadata/EXIF and optional OCR | `multimodal.py` | Image OCR test passed on Linux with Pillow/Tesseract | Implemented and tested in this Linux environment; Windows verification pending |
| C-14 | Audio metadata and optional timestamped faster-whisper transcript | `multimodal.py` | WAV metadata path tested; faster-whisper absent, so transcription not run | Metadata implemented/tested; transcription implemented but not evaluated |
| C-15 | Video metadata, sampled frames, frame OCR, audio extraction/transcription | `multimodal.py` | FFprobe/FFmpeg frame sampling and audio extraction tests passed on Linux; transcription backend unavailable | Frame/audio extraction tested; speech transcription not evaluated; Windows verification pending |
| C-16 | Windows-native deployment with no mandatory Docker/WSL | `setup_windows.ps1`, `.bat` scripts, `run_vesper.py` | Static inspection only; execution environment is Linux | Implemented in scripts; Windows runtime verification pending |
| C-17 | Pilot syntactic detector performance on the authored 24-example set | `evaluation/evaluate_detector.py`, `pilot_prompt_set_v1.jsonl` | Run `20261120T124220Z-dfc22ebb`: TP=6, TN=12, FP=0, FN=6; accuracy=0.75, precision=1.0, recall=0.5, F1=0.667, FPR=0.0, ROC-AUC=0.75; raw predictions preserved | Measured pilot only; not a benchmark and not neural-model performance |
| C-18 | Full hybrid precision/recall/ROC-AUC on BIPIA | No BIPIA dataset execution in this build | No neural model or BIPIA run | Proposed / not evaluated |
| C-19 | Zero attack success / zero production data leakage | No evidence sufficient to support universal claim | No valid large-scale routing-safety experiment | Withdrawn |
| C-20 | 252-second dwell time / 42 ms overhead | No corresponding current experiment | Not reproduced | Withdrawn |
| C-21 | 0.985 ROC-AUC / 97-98% precision and recall | No current benchmark outputs | Not reproduced | Withdrawn |
| C-22 | Timing indistinguishability / stochastic latency equalization | No current implementation of measured equalization | Not tested | Withdrawn |
| C-23 | ISO/IEC 27037 compliance, Merkle proof or tamper-proof logs | No Merkle chain or certification implementation | Not tested | Withdrawn |
| C-24 | Production AWS/payment/database integration or distributed honeynet | Synthetic-only values and loopback portal | Not implemented | Unsupported / explicitly out of scope |

## Claim language allowed in the current draft

The manuscript may state that the prototype **implements** the corresponding routing, local persistence, synthetic canary, and optional extraction mechanisms, while explicitly stating that integration and empirical effectiveness remain unverified where indicated above.

The manuscript must not claim that a finite pilot set proves general security, that canary issuance equals attacker engagement, or that application-level provenance tags cause the language model to internally understand trust boundaries.
