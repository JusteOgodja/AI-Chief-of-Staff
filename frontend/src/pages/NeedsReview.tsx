import { useQuery } from "@tanstack/react-query";
import { AlertCircle, ClipboardList } from "lucide-react";
import AppLayout from "@/components/layout/AppLayout";
import HostedInference from "@/components/HostedInference";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiClient, IS_PUBLIC_DEMO, type ReviewQueueItem } from "@/lib/api";

function withoutSourceUrls(value: string) {
  return value.replace(/\b(?:(?:https?|ftp|file):\/\/|www\.)[^\s<>"']+/gi, "[link omitted]");
}

function ReviewItem({ item }: { item: ReviewQueueItem }) {
  return (
    <li className="min-w-0">
      <Card className="h-full">
        <CardHeader className="gap-1">
          <CardTitle className="break-words text-base">{withoutSourceUrls(item.scope) || "Unknown scope"}</CardTitle>
          <CardDescription className="break-all">Message ID: {withoutSourceUrls(item.message_id)}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col items-start gap-3 text-sm">
          <div className="w-full min-w-0">
            <p className="font-medium">Why it needs review</p>
            <p className="whitespace-pre-wrap break-words text-muted-foreground">{withoutSourceUrls(item.reason)}</p>
          </div>
          {item.proposed_status && (
            <Badge variant="outline" className="max-w-full whitespace-normal break-all">
              Proposed status: {withoutSourceUrls(item.proposed_status)}
            </Badge>
          )}
          {item.quote && (
            <figure className="w-full min-w-0">
              <figcaption className="mb-1 font-medium">Excerpt</figcaption>
              <blockquote className="whitespace-pre-wrap break-words border-l-2 border-border pl-3 text-muted-foreground">
                {withoutSourceUrls(item.quote)}
              </blockquote>
            </figure>
          )}
        </CardContent>
      </Card>
    </li>
  );
}

export default function NeedsReview() {
  const { data, isPending, isError } = useQuery({
    queryKey: ["intake", "review-queue"],
    queryFn: ({ signal }) => apiClient.getReviewQueue(signal),
    retry: false,
  });

  return (
    <AppLayout>
      <section className="flex min-w-0 flex-col gap-6" aria-labelledby="needs-review-heading">
        <header className="flex flex-col gap-2">
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-teal-700">Guided experiment &amp; oversight</p>
          <h1 id="needs-review-heading" className="flex items-center gap-2 text-3xl font-bold tracking-tight">
            <ClipboardList className="size-6 shrink-0 text-primary" aria-hidden="true" />
            Try &amp; review
          </h1>
          <p className="text-sm text-muted-foreground">
            Run a controlled model experiment, then explore the archived review queue. These signals are read-only. Proposed statuses are not official decisions.
          </p>
        </header>

        {(IS_PUBLIC_DEMO || (data?.mode === "synthetic_oracle_replay" && data.replay)) && <HostedInference />}
        {data?.mode === "synthetic_oracle_replay" && data.replay && (
          <div className="glass-card rounded-xl p-5 space-y-4 text-sm">
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-teal-700">Archive · separate from live extraction</p><h2 className="font-semibold text-xl">Guarded intake replay</h2>
            <p className="text-muted-foreground">
              The server ran the actual guard and deduplication code on a frozen fictional inbox at startup.
              Extraction outputs in this replay are supplied from reference labels, not a live model. The optional hosted experiment above is separate.
            </p>
            <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                ["Files processed", data.replay.files],
                ["Accepted observations", data.replay.accepted_facts],
                ["Review transitions", data.replay.transitions],
                ["Replay mutations", data.replay.replay_mutations],
              ].map(([label, value]) => (
                <div key={label} className="rounded-lg border border-border p-3">
                  <dt className="text-xs text-muted-foreground">{label}</dt>
                  <dd className="text-xl font-semibold">{value}</dd>
                </div>
              ))}
            </dl>
            <p className="text-muted-foreground">
              Separate recorded local-model evaluation (26 Dec 2026, 18 fictional messages):
              14/14 emitted facts correct, 14/18 expected facts recovered; 6/6 emitted transitions correct,
              6/7 expected recovered; 7/7 expected pending interpretations detected. Not a reliability guarantee.{" "}
              <a className="text-primary underline" href="https://github.com/JusteOgodja/AI-Chief-of-Staff/blob/main/docs/esim-guarded-validation.md">
                Review methodology and limitations
              </a>.
            </p>
          </div>
        )}
        {isPending ? (
          <p role="status" className="text-sm text-muted-foreground">Loading review queue…</p>
        ) : isError || !data ? (
          <Alert variant="destructive">
            <AlertCircle aria-hidden="true" />
            <AlertTitle>Could not load the review queue.</AlertTitle>
            <AlertDescription>Check that the backend is running and reload this page.</AlertDescription>
          </Alert>
        ) : !data.enabled ? (
          <p role="status" className="text-sm text-muted-foreground">The review queue is disabled.</p>
        ) : data.items.length === 0 ? (
          <p role="status" className="text-sm text-muted-foreground">No items need review.</p>
        ) : (
          <div className="flex min-w-0 flex-col gap-3">
            <div><p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-teal-700">Archived signals</p><h2 className="text-xl font-semibold">Review queue</h2><p className="mt-1 text-sm text-muted-foreground">Inspect why each claim was held and the source excerpt, without changing the archived state.</p></div>
            <h2 className="text-sm font-medium">
              {data.total === data.items.length
                ? data.total + (data.total === 1 ? " item" : " items")
                : "Showing " + data.items.length + " of " + data.total + " items"}
            </h2>
            <ul className="grid min-w-0 gap-4 xl:grid-cols-2" aria-label="Review queue items">
              {data.items.map((item, index) => (
                <ReviewItem key={item.message_id + ":" + item.scope + ":" + index} item={item} />
              ))}
            </ul>
          </div>
        )}
      </section>
    </AppLayout>
  );
}
