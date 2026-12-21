"use client";

import { useEffect, useRef, useState } from "react";
import { readSSE } from "@/lib/sse";

type Source = { n: number; manual: string; page: number; section: string };
type Phase = "searching" | "writing" | "done" | "error";
type Msg =
  | { role: "user"; text: string }
  | { role: "bot"; text: string; phase: Phase; status?: string; sources: Source[]; pii: string[];
      answerId?: string; rating?: "up" | "down"; error?: string; question: string };

const EXAMPLES = [
  "Drip pump says blocked but the tubing is totally fine",
  "pump door latch odanji pochu, use pannalama?",
  "Ventilator shows O2 supply fail, what do we do first?",
];

const STATUS: Record<string, { label: string; tone: string }> = {
  answered: { label: "Cited answer", tone: "good" },
  retrieval_only: { label: "Sources only (LLM off)", tone: "info" },
  refused_weak_evidence: { label: "Not in the manuals", tone: "warn" },
  refused_by_model: { label: "Not in the manuals", tone: "warn" },
  failed_citation_check: { label: "Uncited answer withheld", tone: "warn" },
  blocked_injection: { label: "Blocked by guardrail", tone: "bad" },
  error: { label: "Error", tone: "bad" },
};

const MANUALS: Record<string, string> = {
  "aerovent_v300_ventilator.pdf": "AeroVent V300 ventilator",
  "flowsure_p20_infusion_pump.pdf": "FlowSure P20 infusion pump",
  "vitalview_m8_patient_monitor.pdf": "VitalView M8 monitor",
};
const manualName = (f: string) => MANUALS[f] ?? f.replace(".pdf", "");

// Turn "[1]" markers in the answer into small badges that match the source chips.
function withCitations(text: string) {
  return text.split(/(\[\d+\])/g).map((part, i) =>
    /^\[\d+\]$/.test(part) ? <sup key={i} className="cite">{part.slice(1, -1)}</sup> : <span key={i}>{part}</span>
  );
}

export default function Chat() {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const busy = msgs.some((m) => m.role === "bot" && (m.phase === "searching" || m.phase === "writing"));
  const endRef = useRef<HTMLDivElement>(null);
  // Braces matter: an effect may only return a cleanup function, so the arrow must not return scrollIntoView()'s result.
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs]);

  const patchLast = (f: (m: Extract<Msg, { role: "bot" }>) => Partial<Extract<Msg, { role: "bot" }>>) =>
    setMsgs((all) => {
      const copy = [...all];
      const last = copy[copy.length - 1] as Extract<Msg, { role: "bot" }>;
      copy[copy.length - 1] = { ...last, ...f(last) };
      return copy;
    });

  async function ask(question: string) {
    if (!question.trim() || busy) return;
    setInput("");
    setMsgs((m) => [...m, { role: "user", text: question },
      { role: "bot", text: "", phase: "searching", sources: [], pii: [], question }]);
    try {
      const res = await fetch("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }) });
      if (!res.ok || !res.body) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.error ?? `Request failed (${res.status})`);
      }
      for await (const { event, data } of readSSE(res.body)) {
        if (event === "meta") patchLast(() => ({ sources: data.sources, pii: data.pii_masked, answerId: data.answer_id, phase: "writing" }));
        else if (event === "token") patchLast((m) => ({ text: m.text + data.text }));
        else if (event === "replace") patchLast(() => ({ text: data.text }));
        else if (event === "done") patchLast(() => ({ phase: data.status === "error" ? "error" : "done", status: data.status,
          error: data.status === "error" ? "The model call failed. Try again." : undefined }));
      }
    } catch (e: any) {
      patchLast(() => ({ phase: "error", status: "error", error: e.message ?? "Something went wrong" }));
    }
  }

  async function rate(i: number, rating: "up" | "down") {
    const m = msgs[i] as Extract<Msg, { role: "bot" }>;
    if (!m.answerId || m.rating) return;
    setMsgs((all) => all.map((x, j) => (j === i ? { ...(x as any), rating } : x)));
    await fetch("/api/feedback", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answer_id: m.answerId, rating }) }).catch(() => {});
  }

  return (
    <main className="shell">
      <header>
        <div>
          <h1>AMC Manual Assistant</h1>
          <p>Answers only from the AeroVent V300, FlowSure P20 and VitalView M8 service manuals, with the page.</p>
        </div>
      </header>

      <section className="thread" aria-live="polite">
        {msgs.length === 0 && (
          <div className="empty">
            <p>Ask about an alarm, a calibration step or a part. English, Tamil and Tanglish all work.</p>
            <div className="examples">
              {EXAMPLES.map((q) => <button key={q} onClick={() => ask(q)}>{q}</button>)}
            </div>
          </div>
        )}
        {msgs.map((m, i) =>
          m.role === "user" ? (
            <div key={i} className="msg user">{m.text}</div>
          ) : (
            <article key={i} className="msg bot">
              {m.phase === "searching" && <p className="loading">Searching the manuals<span className="dots" /></p>}
              {m.phase === "error" && (
                <div className="error">
                  {m.error} <button onClick={() => ask(m.question)}>Retry</button>
                </div>
              )}
              {m.text && <p className="answer">{withCitations(m.text)}{m.phase === "writing" && <span className="caret" />}</p>}
              {m.sources.length > 0 && (
                <ul className="chips">
                  {m.sources.map((s) => (
                    <li key={s.n} title={`${s.manual}, page ${s.page}`}>
                      <b>{s.n}</b> {manualName(s.manual)} · p.{s.page} · {s.section.replace(/^\d+\.\s*/, "")}
                    </li>
                  ))}
                </ul>
              )}
              {m.phase === "done" && (
                <footer>
                  {m.status && <span className={`badge ${STATUS[m.status]?.tone}`}>{STATUS[m.status]?.label ?? m.status}</span>}
                  {m.pii.length > 0 && <span className="pii">Personal details hidden before sending: {m.pii.join(", ")}</span>}
                  <span className="rate">
                    {m.rating ? <em>Thanks for the feedback</em> : (<>
                      <button aria-label="Helpful" onClick={() => rate(i, "up")}>👍</button>
                      <button aria-label="Not helpful" onClick={() => rate(i, "down")}>👎</button>
                    </>)}
                  </span>
                </footer>
              )}
            </article>
          )
        )}
        <div ref={endRef} />
      </section>

      <form onSubmit={(e) => { e.preventDefault(); ask(input); }}>
        <input value={input} onChange={(e) => setInput(e.target.value)} disabled={busy}
               placeholder={busy ? "Answering…" : "Describe the fault or ask a question"} aria-label="Question" />
        <button type="submit" disabled={busy || !input.trim()}>Ask</button>
      </form>
    </main>
  );
}
