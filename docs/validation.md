# Validation pack

Research checked 25 November 2026. Prices change; re-check vendor pages before using these figures externally.

## What the research says

MCP revision 2026-07-28 is current. Streamable HTTP is POST-only, each JSON-RPC message is its own POST, clients must send both `application/json` and `text/event-stream` in `Accept`, Origin headers must be validated, and protocol-level sessions and the GET stream endpoint were removed. Authorization is optional but follows OAuth 2.1 with RFC 9728 protected resource metadata when used.

Competitor snapshot:

| Product | Price | What it lacks for a 3-10 agent team |
| --- | --- | --- |
| LiteLLM | Open source $0; Enterprise by quote | MCP is secondary to LLM routing; audit logs, SSO and secret management are paid and self-hosted ops remain |
| Langfuse Cloud | Hobby free, Core $29/mo, Pro $199/mo, Enterprise $2,499/mo | Observability, not a gateway; no runtime tool allowlist or kill switch; audit logs are Enterprise |
| Portkey | Developer free, Production $49/mo plus $9/100k logs | Priced for LLM gateway users; MCP plan details must be confirmed |
| Bifrost | Apache 2.0 free; Enterprise by quote | Free tier is broad; governance features are Enterprise |
| Squidbrake | Brake $9, Brake Pro $19, Crew $49, Crew Plus $99 | Closest direct competitor: agent action approvals and audit export at the target price |
| Nirmata AIControls | $5 per identity plus 10k requests | Identity-priced runtime control, but aimed at larger governance programmes |

Verdict: the "small teams pay $19-49/month" gap is not empty. It is partly covered by Squidbrake and general-purpose tools. Do not build the hosted business on assumption; run the interviews.

## 15-question script (20 minutes each)

Do not pitch. Listen for what they already do and what it costs them.

1. What are you building with AI agents or MCP right now?
2. How many agents or tools are running in production, versus experiments?
3. Which MCP servers or tools do your agents call?
4. When something went wrong last time, how did you find out what the agent did?
5. Do you keep a record of every tool call? How?
6. Has an agent ever called a tool it shouldn't have? What happened?
7. How do you control which agent can use which tool?
8. When you want to change permissions, do you redeploy or edit config?
9. Do you track token or API cost per agent? How, and how often do you check?
10. Has a bill ever surprised you?
11. What tools do you use today for this (LiteLLM, Langfuse, custom scripts)? What annoys you?
12. Who else cares: security, finance, a client?
13. Would your data be allowed through a third-party hosted service, or must it stay self-hosted?
14. If this solved the problem well, what would you expect to pay per month? Let them name a number first.
15. Can I show you a prototype in 3-4 weeks? Would you try it, and would you pay for it?

Pass/fail: at least 5 of 15 must describe a recent painful incident and name a price above ₹1,500/month. Otherwise switch to the Indian vertical idea.

## Outreach message

Subject: 20 minutes on what broke in your MCP setup?

Hi [name] — I'm researching how small teams run AI agents in production, especially with MCP. I'm not selling anything yet. I'm doing 20-minute calls to learn what actually broke last month: tool permissions, audit trails, surprise bills, rate limits, that kind of thing. Would you be open to a call this week? I'll ask 15 questions, no demo, and I'll share what I learn across the interviews. If it helps, here are the times I have: [slots]. Thanks, [your name].

Where to find people: r/LocalLLaMA, MCP Discord servers, LinkedIn posts about production agents, and agency teams with 3-10 agents.

## Design partner offer

Five teams get free hosted access for 90 days in exchange for weekly feedback, one incident walkthrough, and a testimonial if the gateway earns it.
