import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import Dashboard from "@/pages/Index";

vi.mock("@/components/layout/AppLayout", () => ({
  default: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("Dashboard evidence display", () => {
  it("distinguishes an unavailable API from observed zero activity", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("Unavailable", { status: 503 })));
    vi.spyOn(console, "error").mockImplementation(() => {});
    render(<MemoryRouter><Dashboard /></MemoryRouter>);
    expect(await screen.findByText("Backend unavailable")).toBeInTheDocument();
    expect(screen.getByText("Activity is unavailable.")).toBeInTheDocument();
    expect(screen.getByText("Recent activity is unavailable.")).toBeInTheDocument();
    expect(screen.queryByText("4 active alerts")).not.toBeInTheDocument();
    expect(screen.queryByText("78%")).not.toBeInTheDocument();
    expect(within(screen.getByText("People").parentElement!).getByText("—")).toBeInTheDocument();
  });

  it("shows actual API counts, including true zero, and backend truth entries", async () => {
    const sample: Record<string, unknown> = {
      "/api/graph/stats": { total_nodes: 5, total_edges: 3, people_count: 2, topics_count: 3, decisions_count: 0, density: 0.15 },
      "/api/health": { status: "healthy", graph_nodes: 5, truth_entries: 21 },
      "/api/changes?hours=168": { summary: { total_changes: 0, new_decisions: 0, new_topics: 0, new_facts: 0 }, changes: [] },
      "/api/conflicts/detect": { conflicts_found: 0, conflicts: [] },
    };
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const data = sample[String(input)];
      return new Response(JSON.stringify(data), { status: data ? 200 : 404 });
    }));
    vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
    render(<MemoryRouter><Dashboard /></MemoryRouter>);
    expect(await screen.findByText("Backend connected")).toBeInTheDocument();
    expect(within(screen.getByText("Truth Entries").parentElement!).getByText("21")).toBeInTheDocument();
    expect(within(screen.getByText("Potential Conflicts").parentElement!).getByText("0")).toBeInTheDocument();
    expect(screen.getByText("No recent changes in the current dataset.")).toBeInTheDocument();
  });
});
