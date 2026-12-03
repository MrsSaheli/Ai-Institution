export const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

export async function api<T>(path: string, init?: { method?: string; json?: unknown }): Promise<T> {
  const r = await fetch(API + path, {
    method: init?.method || (init?.json ? "POST" : "GET"),
    headers: init?.json ? { "Content-Type": "application/json" } : undefined,
    body: init?.json ? JSON.stringify(init.json) : undefined,
    cache: "no-store",
  });
  if (!r.ok) throw new Error(`${r.status} ${(await r.text()).slice(0, 160)}`);
  return r.json() as Promise<T>;
}

export const inr = (n?: number | null) => (n == null ? "—" : "₹" + Math.round(n).toLocaleString("en-IN"));

export type Reply = { agent: "primary" | "specialist"; text: string };
export type Turn = {
  session_id: string; replies: Reply[]; current_agent: string; intents: string[]; underlying: string[]; trees: string[];
  tools_used: string[]; decision_path: string[]; profile: Record<string, unknown>; transfer: Transfer | null;
  escalation: { should_escalate: boolean; reason_code: string | null; blocked_by: string[] } | null;
};
export type Transfer = { reason_code: string; reason: string; unresolved_issue: string; at: number };
export type SessionView = {
  session_id: string; channel: string; current_agent: string; status: string; profile: Record<string, unknown>;
  transcript: { role: string; agent: string | null; text: string; ts: number; trees?: string[] }[];
  transfer: Transfer | null; tool_calls: { tool: string; ok: boolean; ms: number; agent: string }[];
  specialist_case: { case_id: string; type: string } | null; duration_seconds: number; recommended_courses: string[];
};
