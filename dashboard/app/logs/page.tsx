import { safeFetch, emptyLogs } from "@/lib/api";
import type { LogPage, Team } from "@/lib/types";

export const dynamic = "force-dynamic";

type Props = {
  searchParams: { team?: string; tool?: string; status?: string };
};

export default async function LogsPage({ searchParams }: Props) {
  const teamsResult = await safeFetch<Team[]>("/v1/teams", []);
  const teamId = searchParams.team ?? teamsResult.data[0]?.id ?? "";
  const params = new URLSearchParams({ team_id: teamId, limit: "100" });
  if (searchParams.tool) params.set("tool", searchParams.tool);
  if (searchParams.status) params.set("status", searchParams.status);

  const logsResult = teamId
    ? await safeFetch<LogPage>(`/v1/logs?${params.toString()}`, emptyLogs)
    : { data: emptyLogs, error: null };

  return (
    <main>
      <h1>Audit log</h1>
      {logsResult.error && <div className="error">Gateway error: {logsResult.error}</div>}
      <div className="card">
        <form className="inline" method="get">
          <select name="team" defaultValue={teamId}>
            {teamsResult.data.map((team) => (
              <option key={team.id} value={team.id}>{team.name}</option>
            ))}
          </select>
          <input name="tool" defaultValue={searchParams.tool ?? ""} placeholder="Tool name" />
          <select name="status" defaultValue={searchParams.status ?? ""}>
            <option value="">All statuses</option>
            <option value="success">Success</option>
            <option value="denied">Denied</option>
            <option value="error">Error</option>
            <option value="rate_limited">Rate limited</option>
            <option value="budget_exceeded">Budget exceeded</option>
          </select>
          <button type="submit">Filter</button>
        </form>
      </div>
      <div className="card">
        <p className="muted">{logsResult.data.total} matching calls</p>
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Agent</th>
              <th>Method / tool</th>
              <th>Status</th>
              <th>Latency</th>
              <th>Tokens</th>
              <th>Cost</th>
              <th>Arguments</th>
            </tr>
          </thead>
          <tbody>
            {logsResult.data.items.map((row) => (
              <tr key={row.id}>
                <td>{new Date(row.created_at).toLocaleString()}</td>
                <td><code>{row.agent_id.slice(0, 8)}</code></td>
                <td>{row.method}{row.tool_name ? ` / ${row.tool_name}` : ""}</td>
                <td>{row.status}</td>
                <td>{row.latency_ms} ms</td>
                <td>{row.tokens_in + row.tokens_out}</td>
                <td>${row.cost.toFixed(4)}</td>
                <td><code>{row.args_json.slice(0, 120)}</code></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </main>
  );
}
