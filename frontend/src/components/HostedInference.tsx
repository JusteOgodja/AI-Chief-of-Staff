import { useState } from "react";
import { FlaskConical, Check, Play, ScanSearch, FileText, CheckCircle2, CircleHelp, ShieldCheck } from "lucide-react";
import { z } from "zod";
import { Badge } from "@/components/ui/badge";

const samples = [
  ["a1", "Confirmed catalogue"],
  ["a3", "Confirmed price, provisional allowance"],
  ["b3", "Allowance and validity change"],
] as const;
const resultSchema = z.object({
  sample_id: z.string(), label: z.string(), source: z.string(),
  mode: z.enum(["groq_inference", "reference_replay"]),
  model: z.string().nullable(), generated_at: z.string().nullable(),
  fallback_reason: z.string().nullable(), state: z.string(),
  facts: z.array(z.object({ field: z.string(), value: z.string(), quote: z.string() })),
  pending: z.array(z.object({ reason: z.string(), quote: z.string().nullable() })),
  replay_same_state: z.boolean(),
});
type Result = z.infer<typeof resultSchema>;
type Sample = typeof samples[number][0];

const reasons: Record<string, string> = {
  not_configured: "Hosted model not configured.",
  provider_unavailable: "Hosted model unavailable or response invalid.",
  invalid_response: "Hosted model response exceeded the permitted limits.",
  free_quota: "Free inference quota temporarily exhausted.",
  busy: "Another model request is in progress.",
  not_invoked: "The guard did not require a model.",
};

export default function HostedInference() {
  const [selected, setSelected] = useState<Sample>("a1");
  const [result, setResult] = useState<Result | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);

  async function run() {
    setLoading(true);
    setError(false);
    setResult(null);
    try {
      const response = await fetch("/api/live-demo/" + selected, { method: "GET" });
      if (!response.ok) throw new Error("Hosted demo unavailable");
      const data = resultSchema.parse(await response.json());
      if (data.sample_id !== selected) throw new Error("Unexpected sample");
      setResult(data);
    } catch {
      setError(true);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section aria-label="Hosted extraction" className="overflow-hidden rounded-[24px] border border-border bg-white shadow-sm">
      <div className="bg-slate-950 px-5 py-6 text-white sm:px-7">
        <p className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.16em] text-teal-200"><FlaskConical className="size-4" /> Interactive experiment</p>
        <h2 className="mt-2 text-2xl font-bold tracking-tight">Extract facts. Verify evidence. Flag uncertainty.</h2>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-300">Groq GPT-OSS 20B extracts claims from one fixed fictional message. The guard checks exact evidence. Results may be cached to preserve the free quota. No custom prompts, mailbox access or real catalogue changes.</p>
        <div className="mt-5 grid gap-2 sm:grid-cols-3">
          {["Choose a fictional message", "Run the guarded model", "Inspect facts and review signals"].map((step, index) => <div key={step} className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 p-3 text-xs font-medium"><span className="grid size-6 shrink-0 place-items-center rounded-full bg-teal-300/15 font-bold text-teal-200">{index + 1}</span>{step}</div>)}
        </div>
      </div>
      <div className="space-y-6 p-5 sm:p-7">
        <div>
          <p className="mb-1 text-[11px] font-semibold uppercase tracking-[0.15em] text-teal-700">Step 1 · Choose a sample</p>
          <h3 className="mb-3 text-base font-semibold">What should the agent check?</h3>
          <div className="grid gap-3 lg:grid-cols-3">
            {samples.map(([id, label], index) => (
              <button type="button" key={id} disabled={loading} aria-pressed={selected === id} className={`flex min-w-0 flex-col items-start gap-2 rounded-xl border p-4 text-left transition-colors disabled:opacity-60 ${selected === id ? "border-teal-600 bg-teal-50 ring-1 ring-teal-600" : "border-border bg-white hover:border-teal-400"}`}
                onClick={() => { setSelected(id); setResult(null); setError(false); }}>
                <div className="flex w-full items-center justify-between gap-2"><span className="text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">Case {String(index + 1).padStart(2, "0")}</span><span className={`grid size-5 shrink-0 place-items-center rounded-full border ${selected === id ? "border-teal-700 bg-teal-700 text-white" : "border-slate-300"}`}>{selected === id && <Check className="size-3" aria-hidden="true" />}</span></div>
                <span className="text-sm font-semibold leading-5">{label}</span><span className="text-xs leading-5 text-muted-foreground">{["Extract a confirmed catalogue fact.", "Separate a confirmed price from a proposal.", "Check an allowance and validity change."][index]}</span>
              </button>
            ))}
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-slate-50 p-4">
          <div><p className="text-[11px] font-semibold uppercase tracking-[0.15em] text-teal-700">Step 2 · Run the selected case</p><p className="mt-1 text-sm text-muted-foreground">Only one bounded request, no real-world action.</p></div>
          <button type="button" className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-primary px-5 py-3 text-sm font-semibold text-primary-foreground hover:opacity-90 disabled:opacity-50" disabled={loading} onClick={run}><Play className="size-4" aria-hidden="true" />{loading ? "Checking sample…" : "Run selected sample"}</button>
        </div>
        {loading && <p role="status" className="rounded-xl border border-teal-200 bg-teal-50 p-4 text-sm text-teal-900">Waiting for the guarded result…</p>}
        {error && <p role="alert" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">Model demonstration unavailable. The reference replay below remains available; try again later.</p>}
        {!loading && !error && !result && <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50/60 p-5 text-center"><ScanSearch className="mx-auto mb-2 size-6 text-slate-500" aria-hidden="true" /><p className="text-sm font-semibold">Your result will appear here</p><p className="mt-1 text-xs text-muted-foreground">Run a sample to see the original message, accepted observations and claims that require review.</p></div>}
        {result && (
          <div className="space-y-5" aria-live="polite">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div><p className="text-[11px] font-semibold uppercase tracking-[0.15em] text-teal-700">Step 3 · Inspect the evidence</p><h3 className="mt-1 text-xl font-bold tracking-tight">{result.label}</h3></div>
              <div className="flex flex-wrap items-center gap-2"><Badge variant={result.mode === "groq_inference" ? "default" : "secondary"}>{result.mode === "groq_inference" ? "Actual hosted inference result" : "Reference replay · not live AI"}</Badge><Badge variant="outline">{result.state.replace(/_/g, " ")}</Badge></div>
            </div>
            {result.mode === "groq_inference" ? <p className="break-words text-xs text-muted-foreground">Provider model: {result.model} · Inference at {result.generated_at ? new Date(result.generated_at).toLocaleString() : "Unknown time"} (may be cached).</p> : <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{reasons[result.fallback_reason || ""] || "Hosted inference unavailable."} Showing the guard with reference-supplied extraction instead.</p>}
            <div className="rounded-xl border border-border bg-slate-50 p-4 sm:p-5"><h3 className="mb-2 flex items-center gap-2 text-sm font-semibold"><FileText className="size-4 text-primary" /> Fictional source message</h3><blockquote className="break-words border-l-2 border-primary pl-3 text-sm leading-6 text-slate-700">{result.source}</blockquote></div>
            <div className="grid min-w-0 gap-3 lg:grid-cols-2">
              <section className="min-w-0 rounded-xl border border-teal-200 bg-teal-50/60 p-4"><h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-teal-900"><CheckCircle2 className="size-4 shrink-0" aria-hidden="true" /> Evidence-validated observations <span className="ml-auto rounded-full bg-teal-100 px-2 py-0.5 text-xs">{result.facts.length}</span></h3>
                {result.facts.length ? <ul className="grid gap-2">{result.facts.map(f => <li className="rounded-lg border border-teal-200 bg-white p-3 text-sm break-words" key={f.field}><p className="font-semibold">{f.field.replace(/_/g, " ")}: {f.value}</p><p className="mt-1 text-xs leading-5 text-muted-foreground">Evidence: {f.quote}</p></li>)}</ul> : <p className="text-sm text-teal-900">No accepted observations.</p>}
              </section>
              <section className="min-w-0 rounded-xl border border-amber-200 bg-amber-50/70 p-4"><h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-amber-900"><CircleHelp className="size-4 shrink-0" aria-hidden="true" /> Needs human review <span className="ml-auto rounded-full bg-amber-100 px-2 py-0.5 text-xs">{result.pending.length}</span></h3>
                {result.pending.length ? <ul className="space-y-2">{result.pending.map((pending, index) => <li className="break-words rounded-lg border border-amber-200 bg-white p-3 text-sm" key={index}><p className="font-medium">{pending.reason}</p>{pending.quote && <p className="mt-1 text-xs leading-5 text-muted-foreground">{pending.quote}</p>}</li>)}</ul> : <p className="text-sm text-amber-900">No pending claims in this result.</p>}
              </section>
            </div>
            <p className="flex items-start gap-2 rounded-xl border border-border p-3 text-xs leading-5 text-muted-foreground"><ShieldCheck className="size-4 shrink-0 text-teal-700" /> Single-message run in isolated memory; no actual decision or catalogue change. Replaying the same message {result.replay_same_state ? "kept its recorded state." : "did not preserve its state."}</p>
          </div>
        )}
      </div>
    </section>
  );
}
