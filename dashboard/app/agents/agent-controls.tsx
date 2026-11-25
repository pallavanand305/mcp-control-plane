"use client";

import { useState } from "react";
import type { Agent, AgentCreated, Permission, Server, Team } from "@/lib/types";

type Props = {
  teams: Team[];
  agents: Agent[];
  servers: Server[];
  permissions: Record<string, Permission[]>;
};

export default function AgentControls({ teams, agents: initialAgents, servers, permissions: initialPermissions }: Props) {
  const [agents, setAgents] = useState(initialAgents);
  const [permissions, setPermissions] = useState(initialPermissions);
  const [teamId, setTeamId] = useState(teams[0]?.id ?? "");
  const [name, setName] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  async function send<T>(path: string, method: string, body: unknown): Promise<T> {
    const response = await fetch(path, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.error ?? response.statusText);
    }
    return payload as T;
  }

  async function createAgent(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    try {
      const created = await send<AgentCreated>("/api/agents", "POST", { team_id: teamId, name });
      setAgents((current) => [created, ...current]);
      setPermissions((current) => ({ ...current, [created.id]: [] }));
      setName("");
      setNotice(`New API key for ${created.name}: ${created.api_key}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not create agent");
    }
  }

  async function patchAgent(id: string, patch: Partial<Agent>) {
    setError("");
    try {
      const updated = await send<Agent>(`/api/agents/${id}`, "PATCH", patch);
      setAgents((current) => current.map((agent) => (agent.id === id ? updated : agent)));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not update agent");
    }
  }

  async function savePermissions(agentId: string, items: Permission[]) {
    setError("");
    try {
      const saved = await send<Permission[]>("/api/permissions", "PUT", { agent_id: agentId, items });
      setPermissions((current) => ({ ...current, [agentId]: saved }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not save permissions");
    }
  }

  if (teams.length === 0) {
    return <p>Create a team through POST /v1/teams to get started.</p>;
  }

  return (
    <>
      {notice && <div className="notice">{notice}</div>}
      {error && <div className="error">{error}</div>}

      <form className="inline" onSubmit={createAgent}>
        <select value={teamId} onChange={(event) => setTeamId(event.target.value)}>
          {teams.map((team) => (
            <option key={team.id} value={team.id}>{team.name}</option>
          ))}
        </select>
        <input value={name} onChange={(event) => setName(event.target.value)} placeholder="Agent name" required />
        <button type="submit">Create agent</button>
      </form>

      <table>
        <thead>
          <tr>
            <th>Agent</th>
            <th>Status and limits</th>
            <th>Allowed tools</th>
          </tr>
        </thead>
        <tbody>
          {agents.map((agent) => (
            <tr key={agent.id}>
              <td>
                <strong>{agent.name}</strong>
                <br />
                <code>{agent.id}</code>
              </td>
              <td>
                <form
                  className="inline"
                  onSubmit={(event) => {
                    event.preventDefault();
                    const form = new FormData(event.currentTarget);
                    void patchAgent(agent.id, {
                      monthly_budget: Number(form.get("budget")),
                      rate_limit_per_min: Number(form.get("rate")),
                    });
                  }}
                >
                  <button
                    type="button"
                    className="secondary"
                    onClick={() =>
                      void patchAgent(agent.id, { status: agent.status === "active" ? "disabled" : "active" })
                    }
                  >
                    {agent.status === "active" ? "Kill switch" : "Enable"}
                  </button>
                  <input name="budget" type="number" step="0.01" defaultValue={agent.monthly_budget} aria-label="Monthly budget" />
                  <input name="rate" type="number" defaultValue={agent.rate_limit_per_min} aria-label="Requests per minute" />
                  <button type="submit">Save</button>
                </form>
              </td>
              <td>
                {(permissions[agent.id] ?? []).map((permission) => (
                  <div className="row" key={`${permission.server_id}:${permission.tool_name}`}>
                    <code>{permission.tool_name}</code>
                    <button
                      className="secondary"
                      onClick={() =>
                        void savePermissions(
                          agent.id,
                          (permissions[agent.id] ?? []).filter(
                            (item) => !(item.server_id === permission.server_id && item.tool_name === permission.tool_name)
                          )
                        )
                      }
                    >
                      Remove
                    </button>
                  </div>
                ))}
                <form
                  className="inline"
                  onSubmit={(event) => {
                    event.preventDefault();
                    const form = new FormData(event.currentTarget);
                    const server_id = String(form.get("server") ?? "");
                    const tool_name = String(form.get("tool") ?? "").trim();
                    if (!server_id || !tool_name) return;
                    void savePermissions(agent.id, [
                      ...(permissions[agent.id] ?? []),
                      { server_id, tool_name, allowed: true },
                    ]);
                    event.currentTarget.reset();
                  }}
                >
                  <select name="server" defaultValue="">
                    <option value="" disabled>Select server</option>
                    {servers.map((server) => (
                      <option key={server.id} value={server.id}>{server.name}</option>
                    ))}
                  </select>
                  <input name="tool" placeholder="Tool name" required />
                  <button type="submit">Allow</button>
                </form>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
