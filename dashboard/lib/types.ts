export type Team = {
  id: string;
  name: string;
  plan: string;
  created_at: string;
};

export type Agent = {
  id: string;
  team_id: string;
  name: string;
  status: string;
  monthly_budget: number;
  rate_limit_per_min: number;
  created_at: string;
};

export type AgentCreated = Agent & { api_key: string };

export type Server = {
  id: string;
  team_id: string;
  name: string;
  url: string;
  created_at: string;
};

export type Permission = {
  server_id: string;
  tool_name: string;
  allowed: boolean;
};

export type LogRow = {
  id: string;
  agent_id: string;
  server_id: string | null;
  method: string;
  tool_name: string | null;
  args_json: string;
  status: string;
  http_status: number | null;
  latency_ms: number;
  tokens_in: number;
  tokens_out: number;
  cost: number;
  error_message: string | null;
  created_at: string;
};

export type LogPage = {
  total: number;
  limit: number;
  offset: number;
  items: LogRow[];
};

export type UsageRow = {
  agent_id: string;
  agent_name: string;
  day: string;
  calls: number;
  tokens_in: number;
  tokens_out: number;
  cost: number;
};

export type UsageResponse = {
  from_date: string;
  to_date: string;
  rows: UsageRow[];
};
