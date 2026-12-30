# Database Password Rotation and Secrets Management Policy

## Scope
Applies to relational and document database instances used in enterprise applications and isolated testing laboratories.

## Rotation Requirements
- Production and staging database passwords should be managed through an approved secrets manager rather than static environment text files or embedded source constants.
- Rotate database credentials automatically after personnel offboarding, suspected disclosure, or scheduled maintenance intervals.
- Enforce unique service-account credentials per application component to simplify attribution and limit blast radius.

## Secure Configuration Practices
- Use TLS encryption for client-to-database connections where supported.
- Restrict network listeners to internal subnets or loopback interfaces for single-user lab deployments.
- Audit failed authentication attempts and privilege-escalation queries without logging plaintext passwords or authentication tokens.

## Documentation Note
When recording credential incidents in a ticket or forensic report, reference an opaque identifier or truncated one-way fingerprint instead of copying the raw secret value.
