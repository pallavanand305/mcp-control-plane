# Runbook

## Monitoring

- ALB health checks hit `/healthz` every 30 seconds.
- `/readyz` checks database connectivity; point the uptime monitor at both endpoints behind the ALB.
- CloudWatch alarms: ALB 5xx count >= 1 in 5 minutes, target 5xx count >= 1 in 5 minutes, average target response time above 2 seconds for 10 minutes, RDS CPU above 80% for 10 minutes. All alarms publish to the SNS topic; subscribe `alert_email` before go-live.
- Budget webhook: set `ALERT_WEBHOOK_URL` to a Slack or email relay. Alerts fire once per threshold per agent per month.
- Status page: publish ALB, gateway, Postgres and Redis status from the uptime monitor. Keep it simple and automated; do not promise 24/7 support on a free or $19 tier.

## Backups

- Terraform enables 7-day RDS automated backups with deletion protection and a final snapshot.
- Follow `docs/restore-drill.md` before the first paying customer and at least once per quarter; record RPO/RTO.
- Redis holds rate-limit counters only; it can be flushed without losing audit data.
- Export `tool_calls` weekly to object storage if customers ask for long retention.

## Deploy

```bash
cd infra/terraform
terraform init
terraform plan -var="gateway_image=..." -var="dashboard_image=..." \
  -var="db_password=..." -var="admin_token=..." -var="admin_bearer_token=..." \
  -var="api_key_pepper=..." -var="public_base_url=https://ALB_DNS" \
  -var="certificate_arn=arn:aws:acm:..." -var="alert_email=ops@example.com" \
  -var="oidc_issuer=https://issuer.example.com" \
  -var="oidc_audience=mcp-control-plane" \
  -var="oidc_jwks_url=https://issuer.example.com/.well-known/jwks.json"
terraform apply
```

Push images to ECR before applying. The gateway container runs `alembic upgrade head` before uvicorn; keep `AUTO_CREATE_SCHEMA=false`. Rotate `ADMIN_TOKEN`, `ADMIN_BEARER_TOKEN` and `API_KEY_PEPPER` in Secrets Manager.

## Incidents

- Agent behaving badly: `PATCH /v1/agents/{id}` with `{"status":"disabled"}`.
- Tool should never have been allowed: remove its permission row; the next call is denied.
- Audit log gap: check gateway 5xx alarms and `tool_calls` rows around the incident window.
- Upstream outage: gateway logs `upstream_error` with latency and returns JSON-RPC -32000 / HTTP 502.

## Security notes

- Set `REQUIRE_SECRET_REFS=true` and store upstream credentials as `env_var` or `secret_ref` references, not as literal headers.
- Keep `ALLOW_INSECURE_UPSTREAMS=false` and `ALLOW_ADMIN_TOKEN_FALLBACK=false` in production.
- Map `mcp-admin` and `mcp-viewer` roles in the OIDC provider; rotate `ADMIN_BEARER_TOKEN` with the dashboard service account.
- Review `ALLOWED_ORIGINS` if browser-based MCP clients are used.
- Confirm the ALB HTTPS listener uses the ACM certificate and that HTTP redirects to HTTPS.
