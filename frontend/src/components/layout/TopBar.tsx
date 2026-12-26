import { useLocation } from "react-router-dom";
import { ChevronRight, Home } from "lucide-react";

const routeNames: Record<string, { label: string; description: string }> = {
  "/": { label: "Dashboard", description: "Overview of your organization" },
  "/graph": { label: "Knowledge Graph", description: "Organizational relationship mapping" },
  "/agent": { label: "AI Agent", description: "Intelligent query interface" },
  "/changes": { label: "What Changed", description: "Organizational change tracking" },
  "/conflicts": { label: "Conflicts & Alerts", description: "Contradiction and overload detection" },
  "/review": { label: "Needs review", description: "Read-only review queue" },
};

export default function TopBar() {
  const location = useLocation();
  const currentRoute = routeNames[location.pathname] || { label: "Page", description: "" };

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-border bg-background/80 backdrop-blur-lg px-6">
      {/* Left: Breadcrumb */}
      <div className="flex items-center gap-2 min-w-0">
        <div className="flex items-center gap-1.5 text-sm">
          <Home className="h-3.5 w-3.5 text-muted-foreground" />
          {location.pathname !== "/" && (
            <>
              <ChevronRight className="h-3 w-3 text-muted-foreground/50" />
              <span className="font-medium text-foreground">{currentRoute.label}</span>
            </>
          )}
          {location.pathname === "/" && (
            <span className="font-medium text-foreground">Dashboard</span>
          )}
        </div>
      </div>

      <span className="rounded-lg border border-border px-3 py-1 text-xs text-muted-foreground">Local workspace · bundled demo is synthetic</span>
    </header>
  );
}
