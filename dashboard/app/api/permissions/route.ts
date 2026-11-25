import { NextResponse } from "next/server";
import { apiFetch } from "@/lib/api";

export async function PUT(request: Request) {
  const body = await request.json();
  const agentId = String(body.agent_id ?? "");
  if (!agentId) {
    return NextResponse.json({ error: "agent_id is required" }, { status: 400 });
  }
  try {
    const saved = await apiFetch(`/v1/agents/${agentId}/permissions`, {
      method: "PUT",
      body: JSON.stringify({ items: body.items ?? [] }),
    });
    return NextResponse.json(saved);
  } catch (error) {
    return NextResponse.json({ error: String(error) }, { status: 502 });
  }
}
