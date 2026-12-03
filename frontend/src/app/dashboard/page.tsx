"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Overview = {
  conversations: number; leads: number; active_sessions: number; completed_sessions: number; transfers: number; transfer_rate: number;
  primary_resolution_rate: number; courses_discussed: { name: string; count: number }[]; student_interests: { interest: string; count: number }[];
  voice_sessions: number; store: string;
};
type Transfers = {
  total_transfers: number; total_conversations: number; transfer_percentage: number; target_percentage: number;
  reasons: { reason: string; count: number }[]; primary_resolutions: number; specialist_resolutions: number;
  events: { session_id: string; reason_code: string; unresolved_issue: string; created_at: string; channel: string }[];
};

const REASON: Record<string, string> = {
  explicit_request: "Asked twice for the admissions office", exceptional_admission_decision: "Exception to published criteria",
  official_authority_required: "Needs an official decision", unresolved_after_attempts: "Unresolved after repeated attempts", high_risk: "Safety or welfare report",
};

export default function Dashboard() {
  const [o, setO] = useState<Overview | null>(null);
  const [t, setT] = useState<Transfers | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    const load = () => Promise.all([api<Overview>("/api/dashboard/overview"), api<Transfers>("/api/dashboard/transfers")])
      .then(([a, b]) => { setO(a); setT(b); setErr(null); })
      .catch((e) => setErr(`Couldn't load the dashboard: ${(e as Error).message}`));
    load();
    const id = setInterval(load, 5000);
    return () => clearInterval(id);
  }, []);

  if (err) return <p role="alert" className="mt-8 rounded-lg bg-rose-soft px-4 py-3 text-rose">{err}</p>;
  if (!o || !t) return <p className="mt-8 text-slate">Loading…</p>;
  const empty = o.conversations === 0;
  const maxC = Math.max(1, ...o.courses_discussed.map((c) => c.count));
  const maxI = Math.max(1, ...o.student_interests.map((c) => c.count));
  const over = t.transfer_percentage > t.target_percentage;

  return (
    <div className="pt-8">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h1 className="text-3xl font-bold">Admissions dashboard</h1>
        <p className="text-sm text-slate">Updates every 5 seconds. Data store: {o.store === "supabase" ? "Supabase" : "in-memory (demo)"}.</p>
      </div>

      {empty && <p className="mt-4 rounded-lg border border-line bg-white px-4 py-3">No conversations yet. Start one on the <a className="underline" href="/">Talk to Tara</a> page and it will appear here.</p>}

      <dl className="mt-6 grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-3 lg:grid-cols-6">
        {[
          ["Conversations", o.conversations], ["Leads captured", o.leads], ["Active now", o.active_sessions],
          ["Completed", o.completed_sessions], ["Voice sessions", o.voice_sessions], ["Resolved by Tara", `${o.primary_resolution_rate}%`],
        ].map(([k, v]) => (
          <div key={k as string} className="bg-white px-4 py-4">
            <dt className="text-sm text-slate">{k}</dt>
            <dd className="font-display text-2xl font-bold">{v}</dd>
          </div>
        ))}
      </dl>

      <section className="mt-10 grid gap-8 lg:grid-cols-[1.2fr_1fr]">
        <div>
          <h2 className="text-xl font-bold">Admissions follow-up analytics</h2>
          <p className="mt-1 max-w-prose text-[15px] text-slate">The specialist should be rare. This shows whether Tara is resolving conversations on her own — the design target is about 1 in 100.</p>
          <div className="mt-4 rounded-xl border border-line bg-white p-5">
            <div className="flex flex-wrap items-baseline gap-x-6 gap-y-1">
              <p><span className="font-display text-4xl font-bold">{t.transfer_percentage}%</span> <span className="text-slate">of conversations transferred</span></p>
              <p className={`text-sm font-bold ${over ? "text-rose" : "text-teal"}`}>{over ? `Above the ${t.target_percentage}% target` : `Within the ${t.target_percentage}% target`}</p>
            </div>
            <div className="mt-4 h-3 w-full overflow-hidden rounded-full bg-paper" role="img" aria-label={`${t.primary_resolutions} resolved by Tara, ${t.total_transfers} transferred`}>
              <div className="h-full bg-teal" style={{ width: `${100 - t.transfer_percentage}%` }} />
            </div>
            <div className="mt-2 flex justify-between text-sm">
              <span><strong>{t.primary_resolutions}</strong> resolved by Tara</span>
              <span><strong>{t.total_transfers}</strong> handed to the admissions office</span>
            </div>
            <h3 className="mt-6 font-bold">Why conversations were transferred</h3>
            {t.reasons.length === 0 ? <p className="mt-1 text-[15px] text-slate">No transfers yet.</p> : (
              <ul className="mt-2 divide-y divide-line text-[15px]">
                {t.reasons.map((r) => <li key={r.reason} className="flex justify-between py-1.5"><span>{REASON[r.reason] || r.reason}</span><strong>{r.count}</strong></li>)}
              </ul>
            )}
          </div>
          {t.events.length > 0 && (
            <>
              <h3 className="mt-6 font-bold">Recent admissions follow-ups</h3>
              <ul className="mt-2 divide-y divide-line rounded-xl border border-line bg-white text-[15px]">
                {t.events.slice(0, 6).map((e, i) => (
                  <li key={i} className="px-4 py-2.5">
                    <a href={`/conversations?id=${e.session_id}`} className="font-bold underline-offset-2 hover:underline">{REASON[e.reason_code] || e.reason_code}</a>
                    <p className="text-slate">{e.unresolved_issue}</p>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>

        <div className="space-y-8">
          <BarList title="Courses discussed" rows={o.courses_discussed.map((c) => [c.name, c.count])} max={maxC} />
          <BarList title="What students are interested in" rows={o.student_interests.map((c) => [c.interest, c.count])} max={maxI} />
        </div>
      </section>
    </div>
  );
}

function BarList({ title, rows, max }: { title: string; rows: [string, number][]; max: number }) {
  return (
    <div>
      <h2 className="text-xl font-bold">{title}</h2>
      {rows.length === 0 ? <p className="mt-2 text-[15px] text-slate">Nothing yet.</p> : (
        <ul className="mt-3 space-y-2">
          {rows.map(([k, v]) => (
            <li key={k} className="text-[15px]">
              <div className="flex justify-between gap-3"><span className="truncate">{k}</span><span className="font-bold">{v}</span></div>
              <div className="mt-1 h-1.5 rounded-full bg-line"><div className="h-full rounded-full bg-ink-soft" style={{ width: `${(100 * v) / max}%` }} /></div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
