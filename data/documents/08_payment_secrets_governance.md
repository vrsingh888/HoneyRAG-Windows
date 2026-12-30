# Payment API Secrets Governance

## Baseline Controls
- Store payment gateway keys exclusively in a managed secrets vault or protected runtime environment variable; never place them inside shared RAG documents or source repositories.
- Segregate test-mode and live-mode keys across separate accounts and projects.
- Restrict webhook verification secrets to the endpoint service responsible for signature validation.

## Incident Response
When a payment secret is suspected compromised, rotate the key immediately, inspect transaction and webhook delivery logs for unauthorized calls, and preserve redacted forensic evidence for post-incident review.
