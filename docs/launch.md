# Launch plan

## Open source the core

Keep `gateway/`, `dashboard/`, `infra/` and these docs public. Sell hosted setup, backups, monitoring and support. Add a LICENSE before publishing; the current code has no license file.

## Four technical posts

1. "What MCP's 2026-07-28 revision changed for gateways" — POST-only transport, no sessions, Origin checks, SSE, and what a proxy must preserve.
2. "Default deny for MCP tools: one gateway, one allowlist" — per-agent permissions, `tools/list` filtering, and a real incident where an agent called the wrong tool.
3. "Counting tokens when MCP servers don't report them" — upstream usage fields, size-based estimates, and why cost dashboards lie if you skip this.
4. "Running a one-person control plane without 24/7 support" — self-host vs hosted, backups, status page, and the boundaries of a small product.

Publish on LinkedIn and dev.to; share post 1 in r/LocalLLaMA and the MCP Discords where interviews came from.

## Design partners

Offer five teams 90 days free hosted access. Ask for weekly 15-minute calls, one incident walkthrough, permission to use anonymised lessons, and a testimonial only if the product earned it.

## Funnel

Interviews → prototype → design partners → posts → GitHub → hosted signups. Distribution is the bottleneck; spend more time on interviews and posts than on features.
