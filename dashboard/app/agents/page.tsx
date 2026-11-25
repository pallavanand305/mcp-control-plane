import { safeFetch } from "@/lib/api";
import type { Agent, Permission, Server, Team } from "@/lib/types";
import AgentControls from "./agent-controls";

export const dynamic = "force-dynamic";

export default async function AgentsPage() {
  const teamsResult = await safeFetch<Team[]>("/v1/teams", []);
  const teamId = teamsResult.data[0]?.id ?? "";
  const agentsResult = teamId
    ? await safeFetch<Agent[]>(`/v1/agents?team_id=${teamId}`, [])
    : { data: [], error: null };
  const serversResult = teamId
    ? await safeFetch<Server[]>(`/v1/servers?team_id=${teamId}`, [])
    : { data: [], error: null };

  const entries = await Promise.all(
    agentsResult.data.map(async (agent) => {
      const result = await safeFetch<Permission[]>(`/v1/agents/${agent.id}/permissions`, []);
      return [agent.id, result.data] as const;
    })
  );
  const permissions = Object.fromEntries(entries) as Record<string, Permission[]>;
  const errors = [teamsResult.error, agentsResult.error, serversResult.error].filter(Boolean);

  return (
    <main>
      <h1>Agents and permissions</h1>
      {errors.map((error) => (
        <div className="error" key={error}>Gateway error: {error}</div>
      ))}
      <div className="card">
        <p className="muted">
          Create an agent, copy its API key once, then allow only the tools it needs. The key is shown only at creation.
        </p>
        <AgentControls
          teams={teamsResult.data}
          agents={agentsResult.data}
          servers={serversResult.data}
          permissions={permissions}
        />
      </div>
    </main>
  );
}
