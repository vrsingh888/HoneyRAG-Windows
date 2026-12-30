# HoneyRAG research-parameter reconciliation

**Revision:** Windows-native implementation audit, 2026-11-20  
**Authority:** current research specification supplied with this task; original manuscript is historical.

| Parameter | Original five-page manuscript | Current established specification | Current implementation / location | Verification and status |
|---|---|---|---|---|
| Detector model | DeBERTa-v3 hybrid guard; exact model ID not named | `deepset/deberta-v3-base-injection` | `config.py`, `detect.py` | Config default present; model weights not loaded in this environment |
| Detector mode | Regex + DeBERTa semantic guard | CPU neural classifier + deterministic syntactic signal | `detect.py` | Scoring unit tests pass; actual model inference unverified |
| Syntactic weighting | 0.40 | 0.40 | `config.py`, `detect.py` | Test suite validates score path |
| Semantic weighting | 0.60 | 0.60 | `config.py`, `detect.py` | Test suite validates score path |
| Detection threshold | 0.72 | 0.48 | `config.py`, `.env.example`, `detect.py` | Current default verified; not calibrated |
| Critical signature override | Described as syntax trigger | Separate deterministic high-confidence override | `detect.py`, `router.py` | Attack signature smoke tests pass |
| Detector label mapping | Not specified | `LEGIT` = class 0; `INJECTION` = class 1 | `detect.py`, `preload_models.py` | Verified against the model's published `config.json`; local checkpoint inference not executed |
| Detector failure behaviour | Not specified | Fail closed; optional heuristic fallback explicitly enabled | `detect.py`, `router.py` | Unit test verifies fail-closed and no RAG call |
| Embedding model | BGE-large-en-v1.5 | `BAAI/bge-small-en-v1.5` | `config.py`, `embeddings.py` | Code specifies 384-dim; model not downloaded here |
| Embedding dimension | 1024 | 384 | `config.py`, `embeddings.py`, `vector_store.py` | Runtime dimension assertion present |
| Embedding normalization | Not stated | Unresolved historically; current code uses normalized embeddings | `embeddings.py` (`normalize_embeddings=True`) | Code inspected; model runtime not exercised |
| Vector database | Qdrant instance; legacy references also mention other DBs | Qdrant Local embedded persistent mode only | `vector_store.py` | Qdrant client package absent in audit environment; integration unverified |
| Similarity metric | Cosine | Cosine | `vector_store.py` | Static inspection; runtime unverified |
| HNSW M | 16 | 16 | `config.py`, `vector_store.py` | Config/code match |
| HNSW ef_search | 64 | 64 | `config.py`, `vector_store.py` | Config/code match |
| HNSW ef_construction | Not stated | Unresolved; selected engineering default 100 | `config.py`, `.env.example`, `vector_store.py` | Explicitly labelled engineering default |
| Retrieval top-k | Formula uses top-k; value not stated | 3 | `config.py`, `vector_store.py` | Config and query path inspected |
| RAG chunk size | Not stated | Unresolved historically; selected default 700 characters | `config.py`, `.env.example`, `vector_store.py` | Engineering default, not a prior agreement |
| RAG chunk overlap | Not stated | Unresolved historically; selected default 100 characters | `config.py`, `.env.example`, `vector_store.py` | Engineering default, not a prior agreement |
| Collection name | Not stated | Unresolved historically; selected `honeyrag_knowledge` | `config.py`, `.env.example` | Config default inspected |
| Local LLM | Claude 3.5 Sonnet / LLaMA-3-70B-Instruct | Ollama `qwen2.5:1.5b-instruct-q4_K_M` | `config.py`, `query.py`, setup scripts | Ollama unavailable in audit environment |
| Quantization | Not stated for both alternatives | Q4_K_M | Model identifier in config/setup | Exact downloaded manifest not verified |
| LLM context | Not stated | 2,048 tokens | `config.py`, `query.py` | Request option present |
| Concurrent inference | Not stated | One parallel request | `config.py`, `query.py` semaphore | Application-side serialization present; Ollama server setting still depends on host runtime |
| CPU/GPU allocation | Not stated | DeBERTa + BGE CPU; Ollama GPU offload best effort | `detect.py`, `embeddings.py`, README | Static code inspection; target GPU not available |
| OS target | Server-oriented / unspecified | Windows 10 22H2 or Windows 11 x64 | Windows scripts and README | Not run on Windows |
| Python | Not stated | Python 3.11 x64 | `setup_windows.ps1` | Audit runtime was Python 3.13.5 on Linux |
| Persistence | Qdrant instance; two SQLite DBs named in manuscript | Qdrant Local + three separate SQLite stores | `config.py`, `vector_store.py`, `logger.py`, `honeystore.py` | SQLite unit tests pass; Qdrant persistence not run |
| Canary generation | Cryptographic seed, entropy floor >=4.5 bits/char | `secrets`-based nonce; empirical Shannon entropy >=4.5 bits/char; non-functional values | `honeystore.py` | Unit tests cover all six categories and entropy floor |
| Canary lifecycle | Tripwire registration; issuance/use distinction not explicit | Separate issuance and subsequent use | `honeystore.py`, `server.py`, `logger.py` | Issue/use persistence test passes |
| Canary hostnames | Example `canary.internal` | Reserved `.invalid` domain for DB decoys | `honeystore.py` | Static inspection |
| Services | Ports not specified | Flask 127.0.0.1:5000; Streamlit 127.0.0.1:8501; Ollama 127.0.0.1:11434 | `config.py`, `server.py`, `run_vesper.py` | Defaults inspected; Windows bind not runtime-tested |
| Attachment size | Not stated | Unresolved; selected 25 MiB default | `multimodal.py`, `.env.example` | Size-limit unit test passes |
| Media timeout | Not stated | Unresolved; selected per-process timeouts and 180-second media-duration cap | `multimodal.py` | Optional media paths not runtime-tested |
| Video sampling | Not stated | Unresolved; selected 10-second interval, maximum 12 frames | `multimodal.py`, `.env.example` | Static inspection; FFmpeg absent/unverified |
| OCR engine | Metadata extraction only claimed | Optional Tesseract + PyMuPDF/Pillow | `multimodal.py`, `requirements-media.txt` | Not installed in audit environment |
| Transcription model | Metadata extraction only claimed | Optional faster-whisper `base`, CPU int8 | `multimodal.py`, `requirements-media.txt` | Not installed / not downloaded |
| Evaluation dataset | Manuscript claims 1,500 BIPIA + 250 proprietary vectors | Current local pilot set: 24 authored examples; not BIPIA | `evaluation/pilot_prompt_set_v1.jsonl` | Syntax-only pilot run executed; no neural benchmark |
| Test configuration | Manuscript claims 500 ablation trials | Existing regression tests + added security/media tests | `test_*.py`, `run_tests.bat` | 18 discovered; 15 pass, 3 Flask-dependent tests skipped |
| Hardware | Server-class environment implied | Constrained target ~4 GB VRAM, 16 GB RAM recommended | README / runbook | Actual target hardware unknown; this Linux environment has no target GPU validation |

## Unresolved / target-machine values

- **Authorship metadata conflict:** the original uploaded manuscript identifies Vrishti Singh, while the revised LaTeX draft in the ZIP identifies Vrishti Sharma. Confirm the correct author list and affiliations before submission; this audit does not infer or alter authorship.
- Exact DeBERTa model revision hash and downloaded label map.
- Exact BGE model revision hash.
- Ollama runtime version and model manifest digest.
- Actual Windows GPU model, VRAM, NVIDIA driver, and observed Ollama offload.
- Windows 10/11 native runtime test.
- OCR/Tesseract version and local executable path.
- faster-whisper model cache revision and transcription quality.
- Qdrant Local integration test under the pinned Windows dependency set.
- Complete PDF/image/audio/video integration tests on Windows.
- Independent evaluation dataset, tuning/test separation, and a documented random seed.
- End-to-end latency, warm/cold model measurements, attack-success evaluation, canary follow-on interaction study, and ablations.

No unresolved value above is silently represented as a historical decision or a measured result.
