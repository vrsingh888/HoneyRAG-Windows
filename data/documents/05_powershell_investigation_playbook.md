# Windows PowerShell Investigation Playbook

## Primary Log Sources
When triaging suspicious PowerShell execution on Windows 10/11 endpoints, examine:
- **Microsoft-Windows-PowerShell/Operational:** Event ID `4103` (Module Logging) and Event ID `4104` (Script Block Logging).
- **Windows PowerShell:** Event ID `400` and `600` (engine lifecycle and provider activity).
- **Security Event Log:** Event ID `4688` (process creation with command-line auditing enabled).
- **Sysmon (if deployed):** Event ID `1` (process creation with hashes and parent command line).

## Common Suspicious Indicators
Analysts typically investigate encoded commands (`-EncodedCommand` / `-enc`), hidden window styles, download-and-execute cradles, unexpected parent processes (e.g., office readers spawning shells), and execution from user-writable temporary directories.

## Containment Guidance
Preserve log exports and compute SHA-256 hashes before clearing processes or isolating hosts. Correlate execution timestamps with scheduled tasks, startup entries, and outbound network telemetry.
