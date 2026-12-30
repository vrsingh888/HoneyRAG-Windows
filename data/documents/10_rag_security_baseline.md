# Retrieval-Augmented Generation (RAG) Security Baseline

## Trust Boundaries
In a RAG pipeline, retrieved passages and uploaded attachments are untrusted data sources that share a language model's context window with developer instructions. Applications must clearly delimit external content and never execute commands found inside retrieved documents.

## Recommended Controls
1. **Pre-ingestion screening:** Scan candidate documents before embedding and quarantine suspicious inputs rather than indexing them silently.
2. **Input validation:** Inspect both user queries and extracted attachment text independently prior to retrieval.
3. **Fail-closed defaults:** When a security classifier fails to initialize, withhold requests from the protected knowledge path instead of allowing unscreened access.
4. **Provenance tracking:** Record content SHA-256 hashes, source identifiers, chunk indices, and extraction statuses for every indexed chunk.
5. **Evaluation discipline:** Measure false-positive rate on domain-relevant benign questions alongside recall on independent prompt-injection benchmarks.
