import { useState } from "react";
import { FlaskConical } from "lucide-react";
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
    <section aria-label="Hosted extraction" className="glass-card rounded-xl p-5 space-y-4 text-sm">
      <div className="space-y-2">
        <h2 className="flex items-center gap-2 text-lg font-semibold"><FlaskConical className="h-4 w-4" /> Hosted model experiment</h2>
        <p className="text-muted-foreground">Select one of three fixed fictional messages. Groq GPT-OSS 20B extracts claims; the existing guard validates exact evidence and flags uncertainty.
          Results may be shared from cache to preserve the free quota, and are time-stamped. No custom prompts, mailbox access, or catalogue updates.</p>
      </div>
      <div className="flex flex-wrap gap-2">
        {samples.map(([id, label]) => (
          <button type="button" key={id} className={`rounded-md border px-3 py-2 text-sm font-medium transition-colors disabled:opacity-50 ${selected === id ? "bg-primary text-primary-foreground border-primary" : "border-border hover:bg-muted"}`}
            disabled={loading} aria-pressed={selected === id}
            onClick={() => { setSelected(id); setResult(null); setError(false); }}>
            {label}
          </button>
        ))}
      </div>
      <button type="button" className="rounded-md bg-primary px-4 py-2 font-medium text-primary-foreground disabled:opacity-50" disabled={loading} onClick={run}>{loading ? "Checking sample…" : "Run selected sample"}</button>
      {loading && <p role="status">Waiting for the guarded result…</p>}
      {error && <p role="alert" className="text-destructive">Model demonstration unavailable. The reference replay below remains available.</p>}
      {result && (
        <div className="rounded-lg border border-border p-4 space-y-4" aria-live="polite">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={result.mode === "groq_inference" ? "default" : "secondary"}>
              {result.mode === "groq_inference" ? "Actual hosted inference result" : "Reference replay · not live AI"}
            </Badge>
            <Badge variant="outline">{result.state.replace(/_/g, " ")}</Badge>
          </div>
          {result.mode === "groq_inference" ? (
            <p className="text-muted-foreground break-words">Provider model: {result.model} · Inference at {result.generated_at ? new Date(result.generated_at).toLocaleString() : "Unknown time"} (may be cached).</p>
          ) : <p className="text-muted-foreground">{reasons[result.fallback_reason || ""] || "Hosted inference unavailable."} Showing the guard with reference-supplied extraction instead.</p>}
          <div>
            <h3 className="font-medium mb-1">Fictional source message</h3>
            <blockquote className="border-l-2 border-primary pl-3 text-muted-foreground break-words">{result.source}</blockquote>
          </div>
          <div>
            <h3 className="font-medium mb-1">Evidence-validated observations</h3>
            {result.facts.length ? <ul className="grid gap-2">{result.facts.map(f => (
              <li className="rounded border border-border p-3 break-words" key={f.field}>
                <p className="font-medium">{f.field.replace(/_/g, " ")}: {f.value}</p>
                <p className="text-muted-foreground">Evidence: {f.quote}</p>
              </li>
            ))}</ul> : <p className="text-muted-foreground">No accepted observations.</p>}
          </div>
          {result.pending.length > 0 && <div className="rounded border border-amber-500/40 p-3 space-y-2">
            <h3 className="font-medium">Needs human review</h3>
            {result.pending.map((pending, index) => <div className="break-words" key={index}><p>{pending.reason}</p><p className="text-muted-foreground">{pending.quote}</p></div>)}
          </div>}
          <p className="text-xs text-muted-foreground">Single-message run in isolated memory; no actual decision or catalogue change. Replaying the same message {result.replay_same_state ? "kept its recorded state." : "did not preserve its state."}</p>
        </div>
      )}
    </section>
  );
}
