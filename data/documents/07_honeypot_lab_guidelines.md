# Controlled Honeypot and Cyber-Deception Lab Guidelines

## Scope and Isolation
Honeypots, decoy portals, and synthetic canary tokens must remain isolated inside authorized laboratory environments. Loopback bindings (`127.0.0.1`) prevent accidental exposure to untrusted networks.

## Synthetic Asset Rules
- Use only non-functional decoy credentials with reserved `.invalid` domain names for database and email examples.
- Never seed real cloud keys, payment tokens, or employee credentials into deception stores.
- Record canary creation (`ISSUED`), exposure (`PRESENTED`), and subsequent reuse (`SUBMITTED`, `VERIFIED`) separately so issuance is never mistaken for attacker engagement.

## Logging Hygiene
Store timestamps in UTC ISO-8601 format, enable SQLite WAL mode for local concurrent reads, and replace plaintext submitted login credentials with one-way cryptographic fingerprints.
