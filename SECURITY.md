# Security Policy

## Supported Versions

This is a small, local workaround proxy. Security fixes are applied to the latest commit on the `main` branch.

| Version | Supported |
| --- | --- |
| latest `main` | :white_check_mark: |
| older commits | :x: |

## Reporting a Vulnerability

If you discover a security issue, please do **not** open a public issue. Instead, report it privately by emailing the repository maintainer or by using GitHub's private vulnerability reporting feature if enabled.

Please include as much detail as possible:

- A description of the vulnerability.
- Steps to reproduce or a proof of concept.
- The affected version or commit hash.
- Any suggested mitigation or fix.

We aim to respond to security reports within 7 days and will keep you informed of our progress.

## Security Notes

This proxy is intended to run on `localhost` as a bridge between local tools. Do not expose it to the public internet unless you understand the risks, including potential forwarding of API keys and request bodies.

Always review the upstream URL (`CC_SWITCH_UPSTREAM`) and ensure it points to a trusted endpoint.
