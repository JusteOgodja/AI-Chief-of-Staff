import { Link } from "react-router-dom";
import { ArrowRight, CheckCircle2, CircleHelp, ArrowDown, FileText } from "lucide-react";
import { IS_PUBLIC_DEMO } from "@/lib/api";
import ResearchBoundary from "@/components/shared/ResearchBoundary";

const actions = [
  { to: "/review", title: "Choose a case", hint: "Run one fixed fictional message through the hosted model and the evidence guard.", cta: "Try the model" },
  { to: "/agent", title: "Ask the archive", hint: "Find recorded decisions, facts and suggested recipients using a sample question.", cta: "Ask a question" },
  { to: "/graph", title: "Explore relationships", hint: "Trace the people, topics and decisions behind an answer in the knowledge graph.", cta: "Explore the graph" },
];

export default function WelcomeGuide() {
  return (
    <section aria-labelledby="welcome-title">
      <div className="research-hero">
        <div className="min-w-0">
          <p className="research-kicker"><span className="research-dot" /> Decision intelligence workspace</p>
          <h1 id="welcome-title">Turn scattered messages into decisions you can trust.</h1>
          <p className="research-lead">Find what changed, who needs to know, and what still needs proof. Explore how an AI system checks evidence and separates confirmed facts from uncertain claims.</p>
          <div className="flex flex-wrap gap-3">
            <Link to="/review" className="research-button">{IS_PUBLIC_DEMO ? "Try hosted AI" : "Inspect review queue"} <ArrowRight className="size-4" aria-hidden="true" /></Link>
            <Link to="/agent" className="research-button research-button-secondary">Ask the archive <ArrowRight className="size-4" aria-hidden="true" /></Link>
          </div>
          <p className="research-muted mt-4">No personal data requested. Results include evidence and explicit review signals.</p>
        </div>
        <div className="research-evidence-board min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-2"><p className="research-kicker">How the evidence guard works</p><span className="research-muted">Illustrative example</span></div>
          <div className="research-example-source mt-4">
            <p className="flex items-center gap-2 text-xs font-bold text-primary"><FileText className="size-4" aria-hidden="true" /> Input message</p>
            <p className="mt-2 text-sm leading-6">“Standard price is confirmed at €18.50. A draft 25 GB allowance still requires approval.”</p>
          </div>
          <p className="flex items-center gap-2 py-4 text-xs font-semibold text-primary"><ArrowDown className="size-4" aria-hidden="true" /> Extract and verify exact evidence</p>
          <div className="research-evidence-pair">
            <article className="research-evidence-result">
              <p className="flex items-center gap-2 text-xs font-semibold text-primary"><CheckCircle2 className="size-4" aria-hidden="true" /> Confirmed</p>
              <p className="research-score">€18.50</p><p className="research-muted">Price accepted</p>
            </article>
            <article className="research-evidence-result alternate">
              <p className="flex items-center gap-2 text-xs font-semibold text-[#935c34]"><CircleHelp className="size-4" aria-hidden="true" /> Needs review</p>
              <p className="research-score">25 GB</p><p className="research-muted">Awaiting approval</p>
            </article>
          </div>
          <p className="research-muted mt-4">This is an explanation, not an executed model result.</p>
        </div>
      </div>
      {IS_PUBLIC_DEMO && <ResearchBoundary />}
      <div className="research-flow">
        {actions.map((action, index) => (
          <article key={action.to} className="research-flow-item">
            <span className="research-step-number">{String(index + 1).padStart(2, "0")}</span>
            <h2>{action.title}</h2>
            <p>{action.hint}</p>
            <Link to={action.to} className="research-text-link mt-4">{action.cta} <ArrowRight className="size-4" aria-hidden="true" /></Link>
          </article>
        ))}
      </div>
    </section>
  );
}
