# SQL Injection Prevention and Code Review Checklist

## Threat Summary
SQL injection occurs when untrusted input is concatenated directly into database query strings, allowing attackers to alter query logic or access unintended records.

## Primary Defenses
1. **Parameterized queries (prepared statements):** Always bind user-supplied values as typed parameters rather than string interpolation.
2. **Input validation:** Enforce strict allowlists for sorting columns, enum flags, and numeric identifiers.
3. **Least-privilege database roles:** Grant applications only the minimum `SELECT`/`INSERT`/`UPDATE`/`DELETE` rights needed on required tables.
4. **Error handling:** Return generic error messages to clients while recording structured diagnostics safely in server logs.
5. **Defense in depth:** Combine ORM parameterization with automated static analysis (SAST) and periodic dependency updates.
