"use client";

import { useEffect, useMemo, useState } from "react";
import { api, inr } from "@/lib/api";

type Course = { id: string; name: string; school: string; level: string; duration_years: number; fee_first_sem: number | null; fee_total: number | null; eligibility: string | null; eligibility_published: boolean; entrance: string[] };
type Item = { id: string; category: string; information: string; verification_status: string; source_url: string | null; last_verified: string };

const STATUS: Record<string, [string, string]> = {
  verified: ["Verified on official site", "bg-teal-soft text-teal"],
  official_no_detail: ["Mentioned officially, no detail", "bg-marigold-soft text-ink"],
  secondary: ["Third-party, unverified", "bg-rose-soft text-rose"],
  general_guidance: ["General guidance", "bg-paper text-slate"],
  unknown: ["Not found", "bg-rose-soft text-rose"],
};

export default function Knowledge() {
  const [courses, setCourses] = useState<Course[]>([]);
  const [items, setItems] = useState<Item[]>([]);
  const [q, setQ] = useState("");
  const [level, setLevel] = useState("all");
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api<Course[]>("/api/knowledge/courses"), api<{ items: Item[] }>("/api/knowledge/items")])
      .then(([c, k]) => { setCourses(c); setItems(k.items); })
      .catch((e) => setErr((e as Error).message));
  }, []);

  const shown = useMemo(() => courses.filter((c) => (level === "all" || c.level === level) && (c.name + c.school).toLowerCase().includes(q.toLowerCase())), [courses, q, level]);

  return (
    <div className="pt-8">
      <h1 className="text-3xl font-bold">What Tara knows</h1>
      <p className="mt-2 max-w-prose text-slate">Every programme, fee and rule here was read from Adamas University&apos;s official pages on 1 December 2026. Fees are the official 2026 schedule; anything Tara can&apos;t verify is labelled as such.</p>
      {err && <p role="alert" className="mt-3 text-rose">Couldn&apos;t load: {err}</p>}

      <section className="mt-8">
        <div className="flex flex-wrap items-end gap-3">
          <h2 className="mr-auto text-xl font-bold">Programmes ({shown.length})</h2>
          <label className="text-sm">Search <input value={q} onChange={(e) => setQ(e.target.value)} className="ml-1 rounded-md border border-line bg-white px-2 py-1" /></label>
          <label className="text-sm">Level{" "}
            <select value={level} onChange={(e) => setLevel(e.target.value)} className="rounded-md border border-line bg-white px-2 py-1">
              {["all", "UG", "PG", "Diploma", "PG Diploma"].map((l) => <option key={l}>{l}</option>)}
            </select>
          </label>
        </div>
        <div className="mt-3 overflow-x-auto rounded-xl border border-line bg-white">
          <table className="w-full min-w-[820px] text-left text-[15px]">
            <thead className="border-b border-line text-sm text-slate">
              <tr><th className="px-4 py-2 font-normal">Programme</th><th className="px-2 font-normal">Years</th><th className="px-2 font-normal">Eligibility (official)</th><th className="px-2 text-right font-normal">1st semester</th><th className="px-4 text-right font-normal">Total (2026)</th></tr>
            </thead>
            <tbody className="divide-y divide-line">
              {shown.map((c) => (
                <tr key={c.id} className="align-top">
                  <td className="px-4 py-2"><strong>{c.name}</strong><span className="block text-sm text-slate">{c.school}</span></td>
                  <td className="px-2 py-2">{c.duration_years}</td>
                  <td className="max-w-md px-2 py-2">{c.eligibility_published ? c.eligibility : <span className="text-slate">Not published — Tara says to confirm with admissions</span>}</td>
                  <td className="px-2 py-2 text-right tabular-nums">{inr(c.fee_first_sem)}</td>
                  <td className="px-4 py-2 text-right font-bold tabular-nums">{inr(c.fee_total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="mt-10">
        <h2 className="text-xl font-bold">Facts and their sources</h2>
        <ul className="mt-3 divide-y divide-line rounded-xl border border-line bg-white">
          {items.map((k) => {
            const [label, cls] = STATUS[k.verification_status] || [k.verification_status, ""];
            return (
              <li key={k.id} className="grid gap-2 px-4 py-3 sm:grid-cols-[150px_minmax(0,1fr)_200px]">
                <span className="text-sm capitalize text-slate">{k.category}</span>
                <p className="text-[15px]">{k.information}</p>
                <div className="text-sm sm:text-right">
                  <span className={`inline-block rounded px-2 py-0.5 ${cls}`}>{label}</span>
                  {k.source_url && <a href={k.source_url} target="_blank" rel="noreferrer" className="mt-1 block truncate text-ink-soft underline">Source</a>}
                </div>
              </li>
            );
          })}
        </ul>
      </section>
    </div>
  );
}
