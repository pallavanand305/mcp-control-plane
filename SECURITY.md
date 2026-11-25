# Security policy

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.x | Yes |
| < 0.1 | No |

## Reporting a vulnerability

Do not open a public issue for a security problem.

Email `security@mcp-control-plane.example` with:

- affected version and deployment mode
- reproduction steps or proof of concept
- impact assessment
- suggested fix, if known

You should receive an acknowledgement within 2 business days. Critical issues receive a mitigation plan within 5 business days. We coordinate disclosure after a fix is released.

## Production hardening checklist

- Set `ALLOW_ADMIN_TOKEN_FALLBACK=false` and configure OIDC issuer, audience and JWKS URL.
- Grant `mcp-admin` and `mcp-viewer` roles from the identity provider.
- Set `ADMIN_BEARER_TOKEN` only for the dashboard's service account and rotate it on the same schedule as other service tokens.
- Set `AUTO_CREATE_SCHEMA=false`; apply migrations with `make migrate` before starting the gateway.
- Set `REQUIRE_SECRET_REFS=true` and store upstream credentials as `env_var` or `secret_ref` references, never as literal headers.
- Use HTTPS at the public listener; TLS is terminated at the ALB in the Terraform stack.
- Enable the SNS alert topic and subscribe an on-call address.
- Run the restore drill in `docs/restore-drill.md` at least once per quarter.

## Out of scope

The open-source gateway does not provide SSO provisioning, DLP, prompt injection detection, or upstream OAuth client registration. Those are deployment or enterprise-layer concerns.
