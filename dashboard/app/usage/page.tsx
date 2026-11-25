import { emptyUsage, safeFetch } from "@/lib/api";
import type { Team, UsageResponse } from "@/lib/types";

export const dynamic = "force-dynamic";

type Props = {
  searchParams: { team?: string };
};

export default async function UsagePage({ searchParams }: Props) {
  const teamsResult = await safeFetch<Team[]>("/v1/teams", []);
  const teamId = searchParams.team ?? teamsResult.data[0]?.id ?? "";
  const usageResult = teamId
    ? await safeFetch<UsageResponse>(`/v1/usage?team_id=${teamId}`, emptyUsage)
    : { data: emptyUsage, error: null };

  const totals = usageResult.data.rows.reduce(
    (acc, row) => ({
      calls: acc.calls + row.calls,
      tokens: acc.tokens + row.tokens_in + row.tokens_out,
      cost: acc.cost + row.cost,
    }),
    { calls: 0, tokens: 0, cost: 0 }
  );

  return (
    <main>
      <h1>Usage and cost</h1>
      {usageResult.error && <div className="error">Gateway error: {usageResult.error}</div>}
      <div className="card">
        <form className="inline" method="get">
          <select name="team" defaultValue={teamId}>
            {teamsResult.data.map((team) => (
              <option key={team.id} value={team.id}>{team.name}</option>
            ))}
          </select>
          <button type="submit">Switch team</button>
        </form>
      </div>
      <div className="card row">
        <div>Calls: <strong>{totals.calls}</strong></div>
        <div>Tokens: <strong>{totals.tokens}</strong></div>
        <div>Cost: <strong>${totals.cost.toFixed(4)}</strong></div>
      </div>
      <div className="card">
        <table>
          <thead>
            <tr>
              <th>Day</th>
              <th>Agent</th>
              <th>Calls</th>
              <th>Tokens in</th>
              <th>Tokens out</th>
              <th>Cost</th>
            </tr>
          </thead>
          <tbody>
            {usageResult.data.rows.map((row) => (
              <tr key={`${row.day}:${row.agent_id}`}>
                <td>{row.day}</td>
                <td>{row.agent_name}</td>
                <td>{row.calls}</td>
                <td>{row.tokens_in}</td>
                <td>{row.tokens_out}</td>
                <td>${row.cost.toFixed(4)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </main>
  );
}
