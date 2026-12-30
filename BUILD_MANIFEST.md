# Build manifest

- Project: HoneyRAG / Vesper Sentinel
- Build: Windows-native research build v0.2.0
- Date: 2026-11-20
- Base: `HoneyRAG_Windows_Native(3).zip` (36 original entries)
- Updated research paper: `honeyrag_windows_paper.tex` + compiled PDF
- Current research defaults: DeBERTa injection classifier, 0.40/0.60 fusion, threshold 0.48, BGE-small 384D, Qdrant Local, cosine, HNSW M=16 / ef_search=64 / ef_construct=100, top-k 3, Ollama Qwen2.5 1.5B Q4_K_M, 2048 context, single-request serialization.
- Test summary: 28 discovered; 22 passed; 6 skipped for missing Flask and qdrant-client in the audit environment.
- Target Windows runtime verification: pending.
- Full hybrid neural benchmark: pending.
- Quantitative claims from the historical paper: withdrawn unless reproduced.
- See `VERIFICATION_REPORT.md`, `RESEARCH_PARAMETER_MATRIX.md`, and `CLAIM_TRACEABILITY.md`.

This build is an implementation/research handoff, not a claim of fully verified Windows deployment or publication-grade security performance.
