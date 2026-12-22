# Security Policy

## Supported versions

Security fixes are applied to the latest release on `main`.

## Reporting a vulnerability

Please do **not** open a public issue for a suspected vulnerability. Use GitHub's private vulnerability reporting:

1. Open the repository's **Security** tab.
2. Click **Report a vulnerability**.
3. Include a description, reproduction steps, affected version/commit, and impact.

If private reporting is unavailable, open a minimal issue asking the maintainer for a private contact channel without disclosing exploit details.

## Scope

Relevant security reports include:

- HTML output that fails to escape untrusted task, metric, or path strings (XSS)
- Shell injection through GitHub Action composite inputs or workflow output handling
- Malicious JSON/TOML causing crashes, path traversal, or unintended file writes
- Incorrect gate decisions triggered by malformed input that silently hide a regression
- Supply-chain issues in packaging or CI

EvalGuard analyzes evaluation result files and does not execute models or harness code. It is not a sandbox for untrusted evaluation files beyond safe JSON/TOML parsing; still, report parser crashes or unsafe output handling.

## Disclosure process

We aim to acknowledge reports within 72 hours, agree on a remediation timeline, and credit reporters in release notes unless they prefer otherwise. Please allow reasonable time for a fix before public disclosure.