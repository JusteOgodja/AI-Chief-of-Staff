import { useEffect, useState } from "react";
import { AlertTriangle, Users } from "lucide-react";
import AppLayout from "@/components/layout/AppLayout";
import { apiClient, type ConflictsResponse, type NodeInfo, type OverloadResponse } from "@/lib/api";

export default function Conflicts() {
  const [conflicts, setConflicts] = useState<ConflictsResponse["conflicts"] | null>(null);
  const [people, setPeople] = useState<NodeInfo[] | null>(null);
  const [person, setPerson] = useState("");
  const [result, setResult] = useState<OverloadResponse | null>(null);
  const [loadError, setLoadError] = useState("");
  const [personError, setPersonError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([apiClient.detectConflicts(), apiClient.getNodes("person")])
      .then(([detected, nodes]) => {
        if (!active) return;
        setConflicts(detected.conflicts);
        setPeople(nodes.nodes);
      })
      .catch(() => { if (active) setLoadError("Could not load conflicts or stakeholders. Check that the backend is running."); });
    return () => { active = false; };
  }, []);

  async function checkLoad(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!person || busy) return;
    setResult(null);
    setPersonError("");
    setBusy(true);
    try {
      setResult(await apiClient.checkOverload(person));
    } catch {
      setPersonError("Could not check information load for this stakeholder.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppLayout>
      <div className="space-y-6">
        <header>
          <p className="mb-1 text-[11px] font-semibold uppercase tracking-[0.16em] text-teal-700">Investigate risk</p><h1 className="text-3xl font-bold tracking-tight">Risk signals</h1>
          <p className="text-sm text-muted-foreground">Inspect potential contradictions and information load from the current dataset. These are signals to investigate, not final judgments.</p>
        </header>
        <p className="rounded-xl border border-border bg-white p-4 text-sm leading-6 text-muted-foreground"><strong className="text-foreground">How to use:</strong> Read contradictory records on the left; select a fictional stakeholder on the right to check the recorded information load.</p>
        {loadError && <p role="alert" className="text-sm text-destructive">{loadError}</p>}
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="glass-card space-y-4 rounded-xl p-5">
            <h2 className="flex items-center gap-2 font-semibold"><AlertTriangle className="h-4 w-4" /> Potential conflicts</h2>
            {conflicts === null && !loadError && <p role="status">Loading conflict signals…</p>}
            {conflicts?.length === 0 && <p className="text-sm text-muted-foreground">No conflicts flagged in the current result.</p>}
            {conflicts?.map((conflict, index) => (
              <article key={index} className="rounded-lg border border-border p-3">
                <h3 className="text-sm font-medium capitalize">{(conflict.type ?? conflict.conflict_type ?? "Potential conflict").replace(/_/g, " ")}</h3>
                <p className="mt-2 text-sm">{conflict.decision1 ?? conflict.topic1 ?? "First source not available"}</p>
                <p className="mt-1 text-sm">{conflict.decision2 ?? conflict.topic2 ?? "Second source not available"}</p>
              </article>
            ))}
          </section>
          <section className="glass-card space-y-4 rounded-xl p-5">
            <h2 className="flex items-center gap-2 font-semibold"><Users className="h-4 w-4" /> Information load</h2>
            <form onSubmit={checkLoad} className="space-y-3">
              <label htmlFor="stakeholder" className="block text-sm">Stakeholder</label>
              <select id="stakeholder" className="w-full rounded-lg border border-border bg-card p-2 text-sm" value={person} disabled={busy}
                onChange={(event) => { setPerson(event.target.value); setResult(null); setPersonError(""); }}>
                <option value="">Select a stakeholder</option>
                {people?.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}
              </select>
              <button className="rounded-lg bg-primary px-3 py-2 text-sm text-primary-foreground disabled:opacity-50" disabled={!person || busy}>
                {busy ? "Checking…" : "Check information load"}
              </button>
            </form>
            {personError && <p role="alert" className="text-sm text-destructive">{personError}</p>}
            {result && <div className="space-y-1 text-sm" role="status">
              <p className="font-medium">{result.is_overloaded ? "Above the review threshold" : "Below the review threshold"}</p>
              <p>{result.relevant_changes} relevant changes · threshold: {result.threshold}</p>
              <p className="text-muted-foreground">{result.recommendation}</p>
            </div>}
          </section>
        </div>
      </div>
    </AppLayout>
  );
}
