# Security Policy

## Supported Versions

| Version | Supported |
| ------- | --------- |
| 0.2.x   | Yes       |
| < 0.2   | No        |

## Reporting a Vulnerability

If you find a security issue in OpenHMM, please report it privately before opening a public issue.

- Preferred: open a private GitHub security advisory for this repository.
- If private reporting is not available, contact the maintainer directly and include reproduction steps, impact, and affected version.

Please do not include secrets, serial numbers, or personal data in reports. OpenHMM's inventory API can expose sensitive identifiers when `show_serial=true` is explicitly requested; treat local API access accordingly.
