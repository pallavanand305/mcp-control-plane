# Sales kit

## Positioning

MCP Control Plane is the governance gateway for small teams running MCP agents. One endpoint gives each agent its own key, tool allowlist, audit trail, rate limit, budget cap, and kill switch.

Do not sell it as an LLM gateway. Sell the moment an agent did something unexpected and nobody could answer: which agent, which tool, which arguments, and what it cost.

## Ideal customer

- 3-10 production agents using MCP servers.
- A founder, platform lead, or agency owner accountable for reliability and bills.
- No dedicated security team, but they already care about client trust.
- Willing to self-host for data residency, or accept a hosted gateway with audit export.

Deprioritise teams with one experimental agent, large enterprises requiring full SSO provisioning on day one, and teams that only need LLM routing.

## Offer

| Plan | Price | Includes |
| --- | --- | --- |
| Self-hosted | Free | MIT-licensed gateway, dashboard, Terraform stack, upgrades and community support |
| Hosted Team | $49/month per workspace | Up to 10 agents, 100k tool calls, 90-day audit retention, email support |
| Hosted Scale | $149/month per workspace | Unlimited agents, 1M tool calls, 1-year audit export, shared Slack channel, restore drill assistance |
| Design partner | Free for 90 days | Hosted Scale features in exchange for weekly feedback, one incident walkthrough, and a testimonial if earned |

Do not discount below $29/month without getting a case study or annual prepay in return.

## Thirty-minute demo

1. 0-5 min: ask what broke last month; do not pitch.
2. 5-8 min: create a team and two agents in the dashboard.
3. 8-13 min: register an MCP server with an `env_var` secret reference.
4. 13-18 min: allow one tool, call it, show the redacted audit row.
5. 18-22 min: call a denied tool, show the `403` and audit row.
6. 22-26 min: set a low monthly budget, trigger the block, show the alert payload.
7. 26-30 min: kill the agent, show the next request rejected; ask for the trial decision.

## Discovery questions

Use the 15 questions in `docs/validation.md`. Ask for a recent incident, the current workaround, and the price they pay today. If they cannot name a painful incident, disqualify rather than discount.

## Objection handling

- "We use Langfuse." Great, keep it. Langfuse observes; this gateway enforces permissions and budgets before the call reaches the tool.
- "We can build this." You can. The value is the protocol details, audit redaction, streaming, migrations, alarms, and restore drill already done.
- "Our data cannot leave our VPC." Use the self-hosted Terraform stack. Hosted is optional.
- "We already have SSO." Good. Point the gateway at your OIDC issuer; map `mcp-admin` and `mcp-viewer` roles.
- "We are only experimenting." Come back when one agent touches a production system or a shared budget.

## Security packet to send before trial

- `SECURITY.md`
- `docs/architecture.md`
- `docs/restore-drill.md`
- OIDC role mapping and token rotation notes
- Data flow showing that upstream secrets stay in environment variables or Secrets Manager

## Trial checklist

- Named owner and success criterion agreed in writing.
- One real MCP server registered with a secret reference.
- Two agents with different tool allowlists.
- One budget alert delivered to a real webhook or email.
- One kill-switch test completed.
- One restore drill scheduled.

## Closing checklist

- Validation gate met: at least 5 of 15 interviews produced a recent painful incident and a price above ₹1,500/month.
- Trial success criterion met.
- Security questions answered without exceptions.
- Choose self-hosted free, Hosted Team, or Hosted Scale.
- Collect payment method and send onboarding runbook.
- Record objection, loss reason, or win reason in the CRM.
