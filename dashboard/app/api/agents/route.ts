import { NextResponse } from "next/server";
import { apiFetch } from "@/lib/api";

export async function POST(request: Request) {
  const body = await request.json();
  const teamId = String(body.team_id ?? "");
  if (!teamId) {
    return NextResponse.json({ error: "team_id is required" }, { status: 400 });
  }
  try {
    const created = await apiFetch(`/v1/agents?team_id=${encodeURIComponent(teamId)}`, {
      method: "POST",
      body: JSON.stringify({
        name: String(body.name ?? ""),
        monthly_budget: Number(body.monthly_budget ?? 50),
        rate_limit_per_min: Number(body.rate_limit_per_min ?? 60),
      }),
    });
    return NextResponse.json(created);
  } catch (error) {
    return NextResponse.json({ error: String(error) }, { status: 502 });
  }
}
