import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import HostedInference from "@/components/HostedInference";

const sample = {
  sample_id: "a1", label: "Confirmed catalogue", source: "Allowance: 12 GB.",
  model: "openai/gpt-oss-20b", mode: "groq_inference", generated_at: "2026-12-27T20:15:00Z",
  fallback_reason: null, state: "processed", facts: [{ field: "data_gb", value: "12 GB", quote: "Allowance: 12 GB." }],
  pending: [], replay_same_state: true,
};

afterEach(() => vi.unstubAllGlobals());

describe("Hosted extraction", () => {
  it("requests a fixed sample only after a click and labels actual inference", async () => {
    const fetch = vi.fn(async () => Response.json(sample));
    vi.stubGlobal("fetch", fetch);
    render(<HostedInference />);
    expect(fetch).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Run selected sample" }));
    expect(await screen.findByText("Actual hosted inference result")).toBeInTheDocument();
    expect(screen.getByText(/Provider model: openai\/gpt-oss-20b/)).toBeInTheDocument();
    expect(screen.getByText("Evidence: Allowance: 12 GB.")).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledExactlyOnceWith("/api/live-demo/a1", { method: "GET" });
  });
  it("labels a quota fallback and avoids claiming live inference", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({
      ...sample, mode: "reference_replay", model: null, generated_at: null, fallback_reason: "free_quota",
    })));
    render(<HostedInference />);
    fireEvent.click(screen.getByRole("button", { name: "Run selected sample" }));
    expect(await screen.findByText("Reference replay · not live AI")).toBeInTheDocument();
    expect(screen.getByText(/Free inference quota temporarily exhausted/)).toBeInTheDocument();
    expect(screen.queryByText(/Actual hosted inference result/)).not.toBeInTheDocument();
  });
});
