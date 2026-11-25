import type { LogPage, UsageResponse } from "./types";

const gatewayUrl = process.env.GATEWAY_URL ?? "http://localhost:8000";
const adminToken = process.env.ADMIN_TOKEN ?? "dev-admin-token";
const adminBearer = process.env.ADMIN_BEARER_TOKEN ?? "";

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${gatewayUrl}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(adminBearer
        ? { Authorization: `Bearer ${adminBearer}` }
        : { "X-Admin-Token": adminToken }),
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`${response.status} ${await response.text()}`);
  }
  return (await response.json()) as T;
}

export async function safeFetch<T>(path: string, fallback: T): Promise<{ data: T; error: string | null }> {
  try {
    return { data: await apiFetch<T>(path), error: null };
  } catch (error) {
    return { data: fallback, error: error instanceof Error ? error.message : "Unknown error" };
  }
}

export const emptyLogs: LogPage = { total: 0, limit: 50, offset: 0, items: [] };
export const emptyUsage: UsageResponse = { from_date: "", to_date: "", rows: [] };
