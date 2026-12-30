# Cloud IAM Hygiene and Access Key Governance

## Purpose
This internal guideline establishes baseline controls for managing cloud identity and access management (IAM) credentials across development, research, and staging environments.

## Key Controls
1. **Least privilege:** Assign scoped role policies rather than wildcard administrative permissions. Review role bindings quarterly.
2. **Short-lived credentials:** Prefer federated single sign-on (SSO) or temporary session tokens over static long-lived access keys.
3. **Key rotation:** Any unavoidable static access key must be rotated on a scheduled cycle (maximum 90 days) and revoked immediately upon role change or suspected exposure.
4. **Repository hygiene:** Never commit access keys, session tokens, or cloud configuration files into source control, wikis, or knowledge-base documents. Enable automated secret scanning in continuous integration.
5. **Incident triage:** If a key is suspected exposed, preserve relevant audit logs first, revoke or disable the key, review API call history for anomalous regions or principals, and document remediation steps in the ticket record.

## Monitoring Signals
Useful telemetry includes unexpected IAM policy changes, creation of new access keys outside approved workflows, API calls from unfamiliar autonomous systems, and denied authorization bursts.
