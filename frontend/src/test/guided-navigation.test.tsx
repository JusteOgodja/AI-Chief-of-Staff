import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import AppLayout from "@/components/layout/AppLayout";
import QueryInput from "@/components/shared/QueryInput";
import WelcomeGuide from "@/components/shared/WelcomeGuide";

describe("Guided workspace navigation", () => {
  it("offers clear entry points and identifies example output as illustrative", () => {
    render(<MemoryRouter><WelcomeGuide /></MemoryRouter>);
    expect(screen.getByRole("heading", { name: /Turn scattered messages/ })).toBeInTheDocument();
    expect(screen.getByText("Illustrative example")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Try hosted AI|Inspect review queue/ })).toHaveAttribute("href", "/review");
    expect(screen.getByRole("link", { name: /Ask the archive/ })).toHaveAttribute("href", "/agent");
    expect(screen.getByRole("link", { name: /Explore the graph/ })).toHaveAttribute("href", "/graph");
  });
  it("provides a single primary navigation with all six destinations", () => {
    render(<MemoryRouter initialEntries={["/review"]}><AppLayout><h1>Review</h1></AppLayout></MemoryRouter>);
    const destinations = { "Overview": "/", "Try & review": "/review", "Ask the workspace": "/agent", "Knowledge graph": "/graph", "Decision timeline": "/changes", "Risk signals": "/conflicts" };
    for (const [label, path] of Object.entries(destinations)) {
      const links = screen.getAllByRole("link", { name: label });
      expect(links).toHaveLength(1);
      links.forEach(link => expect(link).toHaveAttribute("href", path));
    }
    expect(screen.getByRole("main")).toHaveAttribute("id", "main-content");
    expect(screen.getByRole("link", { name: "Try & review" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("navigation", { name: "Primary navigation" })).toBeInTheDocument();
  });
  it("carries a draft query into the input without auto-sending", () => {
    const submit = vi.fn();
    render(<MemoryRouter><QueryInput initialValue="Who needs to know?" onSubmit={submit} large /></MemoryRouter>);
    expect(screen.getByRole("textbox", { name: "Archive query" })).toHaveValue("Who needs to know?");
    expect(submit).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(submit).toHaveBeenCalledExactlyOnceWith("Who needs to know?");
  });
});
