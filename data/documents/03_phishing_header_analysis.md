# Phishing Email Header Analysis Guide

## Overview
Inspecting full SMTP email headers helps analysts distinguish legitimate messages from spoofed, relayed, or compromised-account phishing attempts.

## Essential Header Fields
1. **Authentication-Results:** Check SPF, DKIM, and DMARC verdicts (`pass`, `fail`, `softfail`, `none`). A `fail` verdict does not automatically prove malice, but combined with urgent lures it warrants escalation.
2. **Received chain:** Read from bottom (originating hop) to top (recipient mail server). Verify timestamps, hostnames, and public IP addresses for unexpected geographic or relay transitions.
3. **From vs. Reply-To vs. Return-Path:** Compare display name, envelope sender, and reply destination. Mismatched domains are common indicators of impersonation.
4. **Message-ID:** Confirm that the domain portion aligns with the legitimate sending infrastructure.

## Analyst Workflow
Export messages in `.eml` format to preserve raw headers and compute SHA-256 hashes prior to analysis. Do not click embedded links or open unverified attachments on a production workstation.
