import { Link } from "react-router-dom";
import { ArrowRight, BrainCircuit, FileText, Network, ShieldCheck, CircleHelp, CheckCircle2, ArrowDown, BookOpen } from "lucide-react";
import { IS_PUBLIC_DEMO } from "@/lib/api";

const actions = [
  { to: "/review", icon: BrainCircuit, title: "01 · Try & review", hint: "Run a fixed fictional message through hosted extraction. See the proof, accepted facts and exceptions.", cta: "Try the model", tone: "bg-teal-50 text-teal-700" },
  { to: "/agent", icon: CircleHelp, title: "02 · Ask the workspace", hint: "Use a sample question to find decisions and suggested recipients in the archived graph.", cta: "Ask a question", tone: "bg-blue-50 text-blue-700" },
  { to: "/graph", icon: Network, title: "03 · Investigate context", hint: "Explore the people, topics and decisions behind an answer; trace their relationships.", cta: "Explore the graph", tone: "bg-violet-50 text-violet-700" },
];

export default function WelcomeGuide() {
  return (
    <section aria-labelledby="welcome-title" className="space-y-5">
      <div className="relative isolate overflow-hidden rounded-[24px] bg-slate-950 px-6 py-7 text-white shadow-xl sm:px-9 sm:py-9">
        <div aria-hidden="true" className="pointer-events-none absolute -right-12 -top-40 -z-10 size-[520px] rounded-full bg-teal-500/15 blur-3xl" />
        <div className="grid items-center gap-7 xl:grid-cols-[1.05fr_0.95fr]">
          <div>
            <div className="mb-4 flex flex-wrap items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.16em] text-teal-200"><span className="size-2 rounded-full bg-teal-300" />Decision intelligence workspace</div>
            <h1 id="welcome-title" className="max-w-xl text-3xl font-bold tracking-[-0.045em] sm:text-[43px] sm:leading-[1.12]">Turn scattered messages into <span className="text-teal-300">decisions you can trust.</span></h1>
            <p className="mt-4 max-w-xl text-sm leading-7 text-slate-300 sm:text-base">Find what changed, who needs to know, and what still needs proof. The agent separates confirmed facts from uncertain claims instead of silently treating both as truth.</p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link to="/review" className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-teal-300 px-4 py-3 text-sm font-bold text-slate-950 transition-colors hover:bg-teal-200"><BrainCircuit className="size-4" /> {IS_PUBLIC_DEMO ? "Try hosted AI" : "Inspect review queue"} <ArrowRight className="size-4" /></Link>
              <Link to="/agent" className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-white/20 px-4 py-3 text-sm font-semibold hover:bg-white/10">Ask the archive <ArrowRight className="size-4" /></Link>
            </div>
            <div className="mt-6 flex flex-wrap gap-x-5 gap-y-2 text-xs text-slate-400"><span className="inline-flex items-center gap-1.5"><ShieldCheck className="size-3.5 text-teal-300" /> Evidence checked</span><span className="inline-flex items-center gap-1.5"><BookOpen className="size-3.5 text-teal-300" /> Traceable sources</span></div>
          </div>
          <div className="min-w-0 rounded-2xl border border-white/10 bg-white/[0.055] p-4 sm:p-5">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2"><span className="text-xs font-semibold uppercase tracking-[0.15em] text-slate-300">How the guard works</span><span className="rounded-full border border-white/15 px-2 py-1 text-[10px] text-slate-400">Illustrative example</span></div>
            <div className="rounded-xl border border-white/10 bg-slate-900 p-4">
              <p className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400"><FileText className="size-4 text-teal-300" /> Input message</p>
              <p className="mt-2 text-sm leading-6">“Standard price is confirmed at €18.50. A draft 25 GB allowance still requires approval.”</p>
            </div>
            <div className="flex items-center justify-center gap-2 py-2 text-[11px] font-medium text-teal-200"><ArrowDown className="size-3" /> Extract and verify exact evidence</div>
            <div className="grid gap-2 sm:grid-cols-2">
              <div className="rounded-xl border border-teal-300/20 bg-teal-300/10 p-3"><p className="flex items-center gap-1.5 text-xs font-semibold text-teal-200"><CheckCircle2 className="size-4" /> Confirmed</p><p className="mt-2 text-lg font-semibold">€18.50</p><p className="text-xs text-teal-100/70">Price accepted</p></div>
              <div className="rounded-xl border border-amber-300/20 bg-amber-300/10 p-3"><p className="flex items-center gap-1.5 text-xs font-semibold text-amber-200"><CircleHelp className="size-4" /> Needs review</p><p className="mt-2 text-lg font-semibold">25 GB</p><p className="text-xs text-amber-100/70">Awaiting approval</p></div>
            </div>
            <p className="mt-3 text-[11px] text-slate-400">This is an explanation, not an executed model result.</p>
          </div>
        </div>
      </div>
      <div className="flex flex-col gap-1"><p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-teal-700">Start here</p><h2 className="text-xl font-semibold tracking-tight">Choose a task</h2><p className="text-sm text-muted-foreground">No setup or private data is needed for the public demo.</p></div>
      <div className="grid gap-3 lg:grid-cols-3">
        {actions.map(action => <Link key={action.to} to={action.to} className="group flex min-w-0 flex-col rounded-2xl border border-border bg-white p-5 shadow-sm hover:border-primary/40 hover:shadow-md">
          <div className={`mb-4 grid size-10 place-items-center rounded-xl ${action.tone}`}><action.icon className="size-5" aria-hidden="true" /></div>
          <h3 className="font-semibold tracking-tight">{action.title}</h3><p className="mb-4 mt-2 flex-1 text-sm leading-6 text-muted-foreground">{action.hint}</p>
          <span className="inline-flex items-center gap-2 text-sm font-semibold text-primary">{action.cta} <ArrowRight className="size-4 transition-transform group-hover:translate-x-1" /></span>
        </Link>)}
      </div>
    </section>
  );
}
