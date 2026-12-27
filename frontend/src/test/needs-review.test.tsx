import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import NeedsReview from "@/pages/NeedsReview";

vi.mock("@/components/layout/AppLayout", () => ({
  default: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

function reviewPage() {
  const client = new QueryClient({ defaultOptions: { queries: { gcTime: 0 } } });
  return render(<QueryClientProvider client={client}><NeedsReview /></QueryClientProvider>);
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("Needs review", () => {
  it("shows a loading state", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    reviewPage();
    expect(screen.getByRole("status")).toHaveTextContent("Loading review queue");
  });

  it("shows review data as plain text without links or official controls", async () => {
    const quote = '<img src=x onerror="alert(1)"> https://example.invalid/source';
    const load = vi.fn(async () => Response.json({
      enabled: true,
      total: 3,
      items: [{
        message_id: "msg-42",
        scope: "Release 2.0",
        reason: "Two interpretations",
        proposed_status: "accepted",
        quote,
        source_url: "https://example.invalid/raw",
      }, {
        message_id: "msg-43",
        scope: "Release 2.1",
        reason: "No decision found",
        proposed_status: null,
        quote: null,
      }],
    }));
    vi.stubGlobal("fetch", load);
    const { container } = reviewPage();
    expect(await screen.findByText("Release 2.0")).toBeInTheDocument();
    expect(screen.getByText("Showing 2 of 3 items")).toBeInTheDocument();
    expect(screen.getByText("Message ID: msg-42")).toBeInTheDocument();
    expect(screen.getByText("Two interpretations")).toBeInTheDocument();
    expect(screen.getByText("Proposed status: accepted")).toBeInTheDocument();
    expect(screen.getByText("Proposed statuses are not official decisions.", { exact: false })).toBeInTheDocument();
    expect(screen.getByText(quote.replace("https://example.invalid/source", "[link omitted]"))).toBeInTheDocument();
    expect(container.querySelector("img, a, form, button")).toBeNull();
    expect(container).not.toHaveTextContent("https://example.invalid/raw");
    expect(container).not.toHaveTextContent("https://example.invalid/source");
    expect(screen.getAllByText(/Proposed status:/)).toHaveLength(1);
    expect(screen.getAllByText("Excerpt")).toHaveLength(1);
    expect(load).toHaveBeenCalledTimes(1);
    expect(load).toHaveBeenCalledWith("/api/intake/review-queue", expect.objectContaining({ method: "GET" }));
  });

  it.each([
    [true, "No items need review."],
    [false, "The review queue is disabled."],
  ])("distinguishes the empty and disabled states (enabled=%s)", async (enabled, message) => {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({ enabled, items: [], total: 0 })));
    reviewPage();
    expect(await screen.findByText(message)).toBeInTheDocument();
  });

  it("labels the public replay separately from recorded model evaluation", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({
      enabled: true, items: [], total: 0, mode: "synthetic_oracle_replay",
      replay: { files: 18, states: { pending_review: 7 }, accepted_facts: 18,
        transitions: 7, replay_mutations: 0 },
    })));
    reviewPage();
    expect(await screen.findByText("Guarded intake replay")).toBeInTheDocument();
    expect(screen.getByText(/reference labels, not a live model/)).toBeInTheDocument();
    expect(screen.getByText(/Separate recorded local-model evaluation/)).toBeInTheDocument();
    expect(screen.getByText("Replay mutations")).toBeInTheDocument();
  });

  it("shows a visible error when the API fails", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    vi.stubGlobal("fetch", vi.fn(async () => new Response("Unavailable", { status: 503 })));
    reviewPage();
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load the review queue");
  });

  it("handles an invalid success payload as an error", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({ enabled: true, items: null, total: 1 })));
    reviewPage();
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load the review queue");
  });
});
