# Digital Evidence Handling and Chain-of-Custody Standard

## Objective
Maintain the integrity, traceability, and repeatability of digital artifacts collected during security investigations.

## Required Chain-of-Custody Fields
Every collected artifact (disk image, memory dump, event log export, PDF report, or media file) must record:
- Unique evidence identifier and case reference
- Description, acquisition method, and tool version
- Collector name, role, and UTC acquisition timestamp
- Source host identifier and logical path
- Cryptographic digest (SHA-256) verified immediately after acquisition and before analysis
- Complete transfer log noting every custodian, timestamp, and reason for access

## Storage and Working Copies
Store master copies on write-protected, access-controlled media. Conduct forensic parsing, indexing, OCR, and keyword searches exclusively on verified working copies. Recompute SHA-256 digests periodically to detect silent corruption or unauthorized modification.
