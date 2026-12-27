import { IS_PUBLIC_DEMO } from "@/lib/api";
import { Link, useLocation } from "react-router-dom";
import { ChevronRight, Home, ShieldCheck } from "lucide-react";

const routeNames: Record<string, string> = {
  "/": "Overview", "/graph": "Knowledge graph", "/agent": "Ask the workspace",
  "/changes": "Decision timeline", "/conflicts": "Risk signals", "/review": "Try & review",
};

export default function TopBar() {
  const location = useLocation();
  return (
    <header className="flex min-h-[58px] items-center justify-between gap-3 border-b border-border bg-white px-4 py-3 sm:px-7 lg:sticky lg:top-0 lg:z-20 lg:px-10">
      <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-2 text-xs sm:text-sm">
        <Link to="/" className="flex shrink-0 items-center gap-2 text-muted-foreground hover:text-primary"><Home className="size-4" aria-hidden="true" /> <span className="hidden sm:inline">Workspace</span><span className="sr-only sm:hidden">Workspace home</span></Link>
        <ChevronRight className="size-3 shrink-0 text-muted-foreground" aria-hidden="true" />
        <span aria-current="page" className="truncate font-semibold">{routeNames[location.pathname] || "Page"}</span>
      </nav>
      <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-border bg-slate-50 px-2.5 py-1.5 text-[10px] font-medium text-slate-600 sm:text-xs"><ShieldCheck className="size-3.5 text-teal-700" aria-hidden="true" />{IS_PUBLIC_DEMO ? "Read-only demo" : "Local workspace"}</span>
    </header>
  );
}
