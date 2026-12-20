import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";

import KnowledgeGraph from "@/pages/KnowledgeGraph";

vi.mock("@/components/layout/AppLayout", () => ({
  default: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

const sample = {
  "/api/graph/stats": {
    total_nodes: 2, total_edges: 1, people_count: 1,
    topics_count: 1, decisions_count: 0, density: 0.5,
  },
  "/api/graph/nodes?limit=100": {
    nodes: [
      { id: "alice", type: "person", label: "Alice", connections: 1 },
      { id: "catalogue", type: "topic", label: "Catalogue", connections: 1 },
    ],
    total_count: 2,
  },
  "/api/graph/edges?limit=250": {
    edges: [{ source: "alice", target: "catalogue", edge_type: "mentions_topic", weight: 1 }],
    total_count: 1,
  },
};

afterEach(() => vi.unstubAllGlobals());

describe("Knowledge Graph", () => {
  it("renders the relationships received from the API", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const data = sample[String(input) as keyof typeof sample];
      return new Response(JSON.stringify(data), { status: data ? 200 : 404 });
    });
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("ResizeObserver", class {
      observe() {}
      disconnect() {}
    });
    const { container } = render(<KnowledgeGraph />);
    expect(await screen.findByText("Catalogue")).toBeInTheDocument();
    await waitFor(() => expect(container.querySelector("svg line[x1][x2]")).toBeTruthy());
    expect(fetchMock).toHaveBeenCalledWith("/api/graph/edges?limit=250", expect.anything());
  });

  it("shows a visible error when the API fails", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("Unavailable", { status: 503 })));
    vi.stubGlobal("ResizeObserver", class {
      observe() {}
      disconnect() {}
    });
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    try {
      render(<KnowledgeGraph />);
      expect(await screen.findByRole("alert")).toHaveTextContent("Could not reach the knowledge graph API");
    } finally {
      spy.mockRestore();
    }
  });
});
