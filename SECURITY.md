# Security Policy

## Supported Versions

Security fixes are applied to the `main` branch.

## Reporting a Vulnerability

If you discover a security vulnerability, authentication bypass, or accidental secret exposure in FINORA:

1. **Do not** open a public GitHub issue with exploit details or sensitive data.
2. Contact the repository maintainer privately via GitHub Security Advisories (`https://github.com/akilcodes-7/FINORA/security/advisories/new`).
3. Include reproduction steps, affected files/endpoints, and potential impact.

## Security Practices for Contributors & Deployers

- Never commit `.env`, `.env.local`, API keys (`GEMINI_API_KEY`, `GROK_API_KEY`), JWT `SECRET_KEY` values, database dumps, or personal financial CSVs.
- In `staging` or `production` environments, `backend/app/core/config.py` enforces:
  - `DEV_AUTH_BYPASS_ENABLED=false`
  - `SECRET_KEY` at least 32 characters long without placeholder text.
- If a credential is ever committed accidentally, rotate/revoke the credential immediately and purge it from Git history before pushing.
