# Security Design

## Password handling

SprintForge stores a salted PBKDF2-SHA256 digest with 210,000 iterations. Verification uses constant-time comparison. Password validation requires a practical minimum length and a mix of letters and digits.

## Token handling

The API issues compact HMAC-SHA256 bearer tokens with subject, email, issued-at, and expiry claims. Every protected request verifies the signature and expiry before loading the current account.

## Authorization

Project roles are owner, manager, contributor, and viewer. Owners and managers manage membership and project settings. Contributors can create and update tasks. Viewers can read project content and comment but cannot alter delivery state.

## Input and data protection

All SQL queries bind parameters. JSON payloads have size limits and field-level validation. Foreign keys and check constraints enforce valid relationships and enumerations. Audit records preserve important state-changing actions.

## Known limitations

This educational release does not include password reset, email verification, token revocation, distributed rate limiting, or encryption at rest. These are documented extension points rather than hidden assumptions.

