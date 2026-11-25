import { NextResponse } from "next/server";
import { apiFetch } from "@/lib/api";

export async function PATCH(request: Request, { params }: { params: { id: string } }) {
  const body = await request.json();
  try {
    const updated = await apiFetch(`/v1/agents/${params.id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
    return NextResponse.json(updated);
  } catch (error) {
    return NextResponse.json({ error: String(error) }, { status: 502 });
  }
}
