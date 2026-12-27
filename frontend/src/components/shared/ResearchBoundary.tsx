import { ShieldCheck } from "lucide-react";

export default function ResearchBoundary() {
  return (
    <aside role="note" className="research-notice">
      <div className="flex items-start gap-3">
        <ShieldCheck className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden="true" />
        <div><strong>Synthetic, read-only research demo.</strong><p>Explore fictional archived data or run the separate hosted model experiment. Archive queries use rule-based routing. No real mailbox, private information or external actions.</p></div>
      </div>
    </aside>
  );
}
