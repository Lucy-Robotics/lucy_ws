# Security policy

## Reporting a vulnerability

Do not open a public issue. Use GitHub private vulnerability reporting: Security tab, then "Report a vulnerability".

Include the affected component, the steps to reproduce and the impact.

## Supported versions

Only the `master` branch receives security fixes.

## Dependencies

Dependabot opens weekly update PRs for: GitHub Actions.

Every push and every week, the Security workflow builds an SBOM and scans it for known vulnerabilities.
