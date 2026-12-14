# Security

The tool is local-only and omits branch names, commit identifiers and tracked paths by default. The --include-identifiers option includes these potentially confidential values. Reports still reveal timestamps and change counts/status codes. Errors may expose local Git diagnostics. No comprehensive security audit has been performed.

Review every report before sharing. Never commit credentials, private source or confidential reports.

Report vulnerabilities privately using GitHub's private vulnerability reporting if enabled; otherwise request a private reporting channel without disclosing vulnerability details.
