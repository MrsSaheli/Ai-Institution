"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, type SessionView, type Turn } from "@/lib/api";

type Line = { who: "me" | "primary" | "specialist" | "event"; text: string; meta?: Partial<Turn> };
type Config = { voice: { available: boolean; public_key: string | null; assistant_id: string | null }; llm_text_mode: boolean; store: string };
type VapiLike = { stop: () => void; on: (e: string, cb: (...a: any[]) => void) => void; setMuted: (m: boolean) => void; isMuted: () => boolean };

const STARTERS = [
  "I'm in class 12 with PCM, 72%. I want a career in AI",
  "I want to do B.Tech but my parents think it is too expensive",
  "My daughter wants to join. Is the hostel safe for girls?",
  "I completed a diploma in mechanical with 68%. Can I join second year?",
  "I got 57% in PCM, can I do B.Tech CSE?",
  "Why should I choose Adamas over another university? It's cheaper",
];

const PROFILE_LABELS: Record<string, string> = {
  name: "Name", user_type: "Speaking", qualification: "Qualification", stream: "Stream", subjects: "Subjects", marks_12: "Class 12",
  marks_ug: "Graduation", ug_degree: "Degree", gap_years: "Gap (years)", interests: "Interests", career_goal: "Career goal",
  course_interest: "Courses asked about", entrance: "Entrance", budget: "Budget", location: "Location", concerns: "Concerns", emotional_state: "Mood",
};
const QUAL: Record<string, string> = { class12: "Class 12", graduate: "Graduate", diploma: "Diploma", postgraduate: "Postgraduate" };

function fmt(k: string, v: unknown): string {
  if (k === "qualification") return QUAL[String(v)] || String(v);
  if (k === "marks_12" || k === "marks_ug") return `${v}%`;
  if (Array.isArray(v)) return v.join(", ");
  if (v && typeof v === "object") return Object.entries(v as Record<string, unknown>).map(([a, b]) => `${a.replace(/_/g, " ")} ${b}`).join(", ");
  return String(v);
}

export default function Talk() {
  const [cfg, setCfg] = useState<Config | null>(null);
  const [sid, setSid] = useState<string | null>(null);
  const [lines, setLines] = useState<Line[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [state, setState] = useState<SessionView | null>(null);
  const [last, setLast] = useState<Turn | null>(null);
  const [mode, setMode] = useState<"engine" | "llm">("engine");
  const [voice, setVoice] = useState<"off" | "connecting" | "live">("off");
  const [speaking, setSpeaking] = useState(false);
  const [level, setLevel] = useState(0);
  const [summary, setSummary] = useState<string | null>(null);
  const vapiRef = useRef<VapiLike | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => { api<Config>("/api/public/config").then(setCfg).catch(() => setErr("The counsellor service isn't reachable. Check NEXT_PUBLIC_API_URL and that the backend is running.")); }, []);
  useEffect(() => { if (lines.length > 1) endRef.current?.scrollIntoView({ block: "end", behavior: "smooth" }); }, [lines]);

  const refresh = useCallback(async (id: string) => {
    try { setState(await api<SessionView>(`/api/sessions/${id}`)); } catch { /* polling is best-effort */ }
  }, []);

  useEffect(() => {
    if (voice !== "live" || !sid) return;
    const t = setInterval(() => refresh(sid), 2000);
    return () => clearInterval(t);
  }, [voice, sid, refresh]);

  async function begin(channel: "text" | "voice") {
    setSummary(null); setLast(null); setErr(null);
    const s = await api<SessionView & { greeting: string | null }>("/api/sessions", { json: { channel } });
    setSid(s.session_id); setState(s);
    setLines(s.greeting ? [{ who: "primary", text: s.greeting }] : []);
    return s.session_id;
  }

  async function send(msg: string) {
    const t = msg.trim();
    if (!t || busy) return;
    setBusy(true); setErr(null); setText("");
    try {
      const id = sid || (await begin("text"));
      setLines((l) => [...l, { who: "me", text: t }]);
      const r = await api<Turn & { state: SessionView }>(`/api/sessions/${id}/messages`, { json: { text: t, mode } });
      const add: Line[] = [];
      r.replies.forEach((x, i) => {
        if (i > 0 && x.agent === "specialist" && r.replies[i - 1].agent === "primary") add.push({ who: "event", text: `Your enquiry needs admissions-office follow-up. ${r.transfer?.reason || ""}` });
        add.push({ who: x.agent, text: x.text, meta: r });
      });
      setLines((l) => [...l, ...add]);
      setLast(r); setState(r.state);
    } catch (e) { setErr((e as Error).message); }
    setBusy(false);
  }

  async function startVoice() {
    if (!cfg?.voice.available || !cfg.voice.public_key) return;
    setVoice("connecting"); setErr(null);
    try {
      const id = await begin("voice");
      const { default: Vapi } = await import("@vapi-ai/web");
      const vapi = new Vapi(cfg.voice.public_key) as unknown as VapiLike & { start: (...a: unknown[]) => Promise<{ id?: string } | null> };
      vapiRef.current = vapi;
      vapi.on("call-start", () => setVoice("live"));
      vapi.on("call-end", async () => {
        setVoice("off"); setSpeaking(false); setLevel(0);
        const r = await api<{ summary: string }>(`/api/sessions/${id}/end`, { method: "POST" }).catch(() => null);
        if (r) setSummary(r.summary);
        refresh(id);
      });
      vapi.on("speech-start", () => setSpeaking(true));
      vapi.on("speech-end", () => setSpeaking(false));
      vapi.on("volume-level", (v: number) => setLevel(v));
      vapi.on("message", (m: { type?: string; role?: string; transcriptType?: string; transcript?: string }) => {
        if (m.type === "transcript" && m.transcriptType === "final" && m.transcript) {
          setLines((l) => [...l, { who: m.role === "user" ? "me" : (stateRef.current?.current_agent === "specialist" ? "specialist" : "primary"), text: m.transcript! }]);
        }
      });
      vapi.on("error", (e: unknown) => { setErr("The voice call stopped: " + JSON.stringify(e).slice(0, 160) + ". You can keep going by typing."); setVoice("off"); });
      const overrides = { variableValues: { session_id: id } };
      const call = await vapi.start(cfg.voice.assistant_id, overrides);
      if (call?.id) await api(`/api/sessions/${id}/link-vapi`, { json: { vapi_call_id: call.id } });
    } catch (e) {
      setVoice("off");
      setErr(`Voice couldn't start (${(e as Error).message}). Allow microphone access, or type below — it's the same counsellor and tools.`);
    }
  }

  const stateRef = useRef<SessionView | null>(null);
  useEffect(() => { stateRef.current = state; }, [state]);

  async function endConversation() {
    if (voice === "live") { vapiRef.current?.stop(); return; }
    if (!sid) return;
    const r = await api<{ summary: string }>(`/api/sessions/${sid}/end`, { method: "POST" });
    setSummary(r.summary); refresh(sid);
  }

  const agent = state?.current_agent || "primary";
  const profile = Object.entries(state?.profile || last?.profile || {}).filter(([k, v]) => PROFILE_LABELS[k] && v !== "neutral" && !(k === "user_type" && v === "student"));

  return (
    <div className="grid gap-8 pt-8 lg:grid-cols-[minmax(0,1fr)_340px]">
      <section aria-label="Conversation" className="min-w-0">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-xl">
            <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-bold uppercase tracking-[0.16em] text-amber-800"><span className="h-2 w-2 rounded-full bg-emerald-500" /> Adamas University · Admissions</div><h1 className="text-4xl font-bold tracking-tight sm:text-5xl">Meet Tara, your <span className="text-amber-600">Adamas admission guide.</span></h1>
            <p className="mt-2 text-slate">Courses, eligibility, fees, scholarships, hostel and the admission process — answered from the university&apos;s official pages, with the working shown.</p>
          </div>
          <AgentBadge agent={agent} />
        </div>

        <div className="mt-6 flex flex-wrap items-center gap-4 rounded-2xl border border-line bg-white p-5 shadow-sm">
          <button onClick={voice === "off" ? startVoice : endConversation} disabled={!cfg?.voice.available || voice === "connecting"}
            aria-label={voice === "live" ? "End voice call" : "Start voice call"}
            style={{ ["--v" as string]: speaking ? Math.max(level, 0.25) : level * 0.6 }}
            className={`ring-voice grid h-16 w-16 shrink-0 place-items-center rounded-full text-white disabled:cursor-not-allowed disabled:opacity-40 ${voice === "live" ? "bg-rose" : "bg-marigold"}`}>
            <MicIcon live={voice === "live"} />
          </button>
          <div className="min-w-0 flex-1 text-[15px]">
            {voice === "live" ? (
              <p><strong>{speaking ? (agent === "specialist" ? "Specialist is speaking" : "Tara is speaking") : "Listening…"}</strong> <span className="text-slate">Speak naturally — you can interrupt at any time.</span></p>
            ) : voice === "connecting" ? <p>Connecting the call…</p> : cfg?.voice.available ? (
              <p><strong>Talk by voice.</strong> <span className="text-slate">Your browser will ask for the microphone.</span></p>
            ) : (
              <p className="text-slate">Voice needs Vapi keys on the server (see README). Typing below uses the same counsellor, tools and data.</p>
            )}
          </div>
          {cfg?.llm_text_mode && (
            <label className="flex items-center gap-2 text-sm text-slate">
              <input type="checkbox" checked={mode === "llm"} onChange={(e) => setMode(e.target.checked ? "llm" : "engine")} /> Use LLM for typed replies
            </label>
          )}
        </div>

        <div className="mt-4 min-h-[340px] space-y-4 rounded-2xl border border-line bg-white p-5 shadow-sm sm:p-7" aria-live="polite">
          {lines.length === 0 && (
            <div>
              <p className="text-slate">Try one of these, or ask your own question:</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {STARTERS.map((s) => (
                  <button key={s} onClick={() => send(s)} className="rounded-lg border border-line px-3 py-2 text-left text-[15px] hover:border-ink-soft">{s}</button>
                ))}
              </div>
            </div>
          )}
          {lines.map((l, i) => <Bubble key={i} line={l} />)}
          {busy && <p className="text-sm text-slate">Tara is checking…</p>}
          <div ref={endRef} />
        </div>

        {err && <p role="alert" className="mt-3 rounded-lg bg-rose-soft px-4 py-3 text-rose">{err}</p>}
        {summary && (
          <div className="mt-3 rounded-lg border border-line bg-white px-4 py-3">
            <h2 className="text-lg font-bold">Conversation summary</h2>
            <p className="mt-1 text-[15px]">{summary}</p>
          </div>
        )}

        <form onSubmit={(e) => { e.preventDefault(); send(text); }} className="mt-4 flex gap-2 rounded-2xl border border-line bg-white p-2 shadow-sm">
          <label htmlFor="msg" className="sr-only">Your message</label>
          <input id="msg" value={text} onChange={(e) => setText(e.target.value)} placeholder="Type your question — e.g. 'Am I eligible for BBA with 64%?'"
            className="min-w-0 flex-1 rounded-lg border border-line bg-white px-4 py-3 text-[16px] outline-none focus:border-ink-soft" />
          <button disabled={busy || !text.trim()} className="rounded-lg bg-ink px-5 py-3 font-bold text-white disabled:opacity-40">Send</button>
          {sid && <button type="button" onClick={endConversation} className="rounded-lg border border-line bg-white px-4 py-3 text-ink-soft">End</button>}
        </form>
      </section>

      <aside className="space-y-6 lg:pt-2" aria-label="Your admission profile and how she decided">
        <section>
          <h2 className="text-lg font-bold">Your admission profile</h2>
          {profile.length === 0 ? (
            <p className="mt-2 text-[15px] text-slate">Nothing yet. Details you share — marks, subjects, interests — are remembered so you&apos;re never asked twice.</p>
          ) : (
            <dl className="mt-2 divide-y divide-line border-y border-line text-[15px]">
              {profile.map(([k, v]) => (
                <div key={k} className="flex justify-between gap-4 py-1.5">
                  <dt className="text-slate">{PROFILE_LABELS[k]}</dt>
                  <dd className="text-right font-bold">{fmt(k, v)}</dd>
                </div>
              ))}
            </dl>
          )}
        </section>

        <section>
          <h2 className="text-lg font-bold">Reasoning trail</h2>
          {last ? (
            <ol className="mt-2 space-y-3 border-l-2 border-marigold pl-4 text-[15px]">
              <Step title="Understood as">{last.intents.map((x) => x.replace(/_/g, " ")).join(", ")}</Step>
              {last.underlying.length > 0 && <Step title="Underlying concern">{last.underlying.map((x) => x.replace(/_/g, " ")).join(", ")}</Step>}
              <Step title="Decision tree">{last.trees.length ? last.trees.map((x) => x.replace(/^[A-Z]_/, "").replace(/_/g, " ")).join(" → ") : "conversation"}</Step>
              <Step title="Tools used">{last.tools_used.length ? Array.from(new Set(last.tools_used)).join(", ") : "none needed"}</Step>
              {last.escalation && (
                <Step title="Escalation check">
                  {last.escalation.should_escalate ? `Approved: ${last.escalation.reason_code?.replace(/_/g, " ")}` : `Declined — ${last.escalation.blocked_by.join("; ")}`}
                </Step>
              )}
            </ol>
          ) : <p className="mt-2 text-[15px] text-slate">After each answer you&apos;ll see how Tara read the question, which decision tree she followed and which tools she used.</p>}
        </section>

        {state?.transfer && (
          <section className="rounded-lg bg-marigold-soft p-4 text-[15px]">
            <h2 className="text-lg font-bold">Admissions-office follow-up</h2>
            <p className="mt-1">{state.transfer.reason}</p>
            <p className="mt-1 text-slate">Issue: {state.transfer.unresolved_issue}</p>
            {state.specialist_case && <p className="mt-1">Case reference <strong>{state.specialist_case.case_id}</strong></p>}
          </section>
        )}

        {state && state.tool_calls.length > 0 && (
          <section>
            <h2 className="text-lg font-bold">Backend calls this session</h2>
            <ul className="mt-2 space-y-1 text-sm text-slate">
              {state.tool_calls.slice(-8).reverse().map((t, i) => (
                <li key={i} className="flex justify-between gap-2"><span>{t.tool}</span><span>{t.agent}, {t.ms} ms</span></li>
              ))}
            </ul>
          </section>
        )}
      </aside>
    </div>
  );
}

function Step({ title, children }: { title: string; children: React.ReactNode }) {
  return <li><span className="block text-sm text-slate">{title}</span><span className="font-bold">{children}</span></li>;
}

function AgentBadge({ agent }: { agent: string }) {
  const spec = agent === "specialist";
  return (
    <div className={`rounded-lg px-3 py-2 text-sm ${spec ? "bg-marigold-soft text-ink" : "bg-white text-ink"} border border-line`}>
      <span className="text-slate">Your guide </span>
      <strong>{"Tara, admission counsellor AI"}</strong>
    </div>
  );
}

function Bubble({ line }: { line: Line }) {
  if (line.who === "event") return <p className="border-y border-dashed border-marigold py-2 text-center text-sm text-ink-soft">{line.text}</p>;
  const me = line.who === "me";
  return (
    <div className={`flex ${me ? "justify-end" : "justify-start"}`}>
      <div className={`msg max-w-[85%] rounded-xl px-4 py-3 text-[16px] ${me ? "bg-ink text-white" : line.who === "specialist" ? "border-l-4 border-marigold bg-paper" : "bg-paper"}`}>
        {!me && <span className="mb-1 block text-sm font-bold text-ink-soft">{line.who === "specialist" ? "Admissions Office" : "Tara"}</span>}
        {line.text.split(/\n{2,}/).map((p, i) => <p key={i} className="whitespace-pre-line">{p}</p>)}
      </div>
    </div>
  );
}

function MicIcon({ live }: { live: boolean }) {
  return live ? (
    <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" /></svg>
  ) : (
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
      <rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" strokeLinecap="round" />
    </svg>
  );
}
