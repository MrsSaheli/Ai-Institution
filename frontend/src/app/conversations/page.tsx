"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";

type Row = { id: string; channel: string; status: string; current_agent: string; transferred: boolean; turns: number; started_at: string; name: string | null; courses: string[]; summary: string | null; outcome: string | null };
type Detail = {
  id: string; channel: string; status: string; started_at: string; ended_at: string | null; transcript: { role: string; agent: string | null; text: string }[];
  profile: Record<string, unknown>; summaries: { summary: string; outcome: string }[];
  transfer_events: { reason_code: string; unresolved_issue: string; context_packet: Record<string, unknown> }[];
  tool_logs: { tool: string; agent: string; ok: boolean; ms: number }[];
};

function when(s?: string | null) { return s ? new Date(s.endsWith("Z") ? s : s + "Z").toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "—"; }

function Conversations() {
  const params = useSearchParams();
  const router = useRouter();
  const id = params.get("id");
  const [rows, setRows] = useState<Row[] | null>(null);
  const [d, setD] = useState<Detail | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => { api<Row[]>("/api/dashboard/conversations").then(setRows).catch((e) => setErr((e as Error).message)); }, []);
  useEffect(() => { setD(null); if (id) api<Detail>(`/api/dashboard/conversations/${id}`).then(setD).catch((e) => setErr((e as Error).message)); }, [id]);

  return (
    <div className="grid gap-8 pt-8 lg:grid-cols-[380px_minmax(0,1fr)]">
      <section>
        <h1 className="text-3xl font-bold">Conversations</h1>
        {err && <p role="alert" className="mt-3 text-rose">Couldn&apos;t load: {err}</p>}
        {rows && rows.length === 0 && <p className="mt-3 text-slate">No conversations yet.</p>}
        <ul className="mt-4 divide-y divide-line rounded-xl border border-line bg-white">
          {rows?.map((r) => (
            <li key={r.id}>
              <button onClick={() => router.push(`/conversations?id=${r.id}`)} aria-current={r.id === id ? "true" : undefined}
                className={`w-full px-4 py-3 text-left ${r.id === id ? "bg-marigold-soft" : "hover:bg-paper"}`}>
                <div className="flex items-baseline justify-between gap-2">
                  <strong>{r.name || "Anonymous"}</strong>
                  <span className="text-sm text-slate">{when(r.started_at)}</span>
                </div>
                <p className="text-sm text-slate">{r.channel === "voice" ? "Voice" : "Text"}, {r.turns} messages{r.transferred ? ", transferred to specialist" : ""}</p>
                {r.courses.length > 0 && <p className="truncate text-sm">{r.courses.join(", ")}</p>}
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section aria-label="Conversation detail">
        {!id && <p className="mt-14 text-slate">Choose a conversation to read its transcript, summary, student details and transfer events.</p>}
        {id && !d && !err && <p className="mt-14 text-slate">Loading…</p>}
        {d && (
          <div className="space-y-6">
            <div>
              <h2 className="text-2xl font-bold">{String(d.profile?.name || "Anonymous student")}</h2>
              <p className="text-slate">{d.channel === "voice" ? "Voice" : "Text"} conversation, started {when(d.started_at)}{d.ended_at ? `, ended ${when(d.ended_at)}` : ", still open"}</p>
            </div>
            {d.summaries.map((sm, i) => (
              <div key={i} className="rounded-xl border border-line bg-white p-4">
                <h3 className="font-bold">{sm.outcome === "specialist_case_created" ? "Specialist case record" : "Summary"}</h3>
                <p className="mt-1">{sm.summary}</p>
              </div>
            ))}
            {d.transfer_events.map((t, i) => (
              <div key={i} className="rounded-xl bg-marigold-soft p-4">
                <h3 className="font-bold">Transferred to the Core Admissions Specialist AI</h3>
                <p>Reason: {t.reason_code.replace(/_/g, " ")}. Issue: {t.unresolved_issue}</p>
                <p className="mt-1 text-sm text-slate">Context passed: student profile, {String((t.context_packet as { full_transcript_turns?: number }).full_transcript_turns ?? "all")} transcript turns, eligibility checks, objections and topics already answered.</p>
              </div>
            ))}
            <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_260px]">
              <div>
                <h3 className="font-bold">Transcript</h3>
                <ol className="mt-2 space-y-3">
                  {d.transcript.map((m, i) => (
                    <li key={i} className={`rounded-lg px-4 py-2.5 text-[15px] ${m.role === "user" ? "bg-ink text-white" : m.agent === "specialist" ? "border-l-4 border-marigold bg-white" : "bg-white"}`}>
                      <span className={`block text-sm font-bold ${m.role === "user" ? "text-marigold-soft" : "text-ink-soft"}`}>{m.role === "user" ? "Student" : m.agent === "specialist" ? "Specialist AI" : "Aria"}</span>
                      <span className="whitespace-pre-line">{m.text}</span>
                    </li>
                  ))}
                </ol>
              </div>
              <div className="space-y-6">
                <div>
                  <h3 className="font-bold">Student details</h3>
                  <dl className="mt-2 divide-y divide-line border-y border-line text-sm">
                    {Object.entries(d.profile || {}).filter(([, v]) => v && v !== "neutral").map(([k, v]) => (
                      <div key={k} className="flex justify-between gap-3 py-1"><dt className="text-slate">{k.replace(/_/g, " ")}</dt><dd className="text-right font-bold">{Array.isArray(v) ? v.join(", ") : typeof v === "object" ? JSON.stringify(v) : String(v)}</dd></div>
                    ))}
                  </dl>
                </div>
                <div>
                  <h3 className="font-bold">Tools used ({d.tool_logs.length})</h3>
                  <ul className="mt-2 space-y-1 text-sm text-slate">
                    {d.tool_logs.map((t, i) => <li key={i} className="flex justify-between gap-2"><span className={t.ok ? "" : "text-rose"}>{t.tool}</span><span>{t.agent}</span></li>)}
                  </ul>
                </div>
              </div>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}

export default function Page() {
  return <Suspense fallback={<p className="mt-8 text-slate">Loading…</p>}><Conversations /></Suspense>;
}
