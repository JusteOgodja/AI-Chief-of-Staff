import { ReactNode, useState } from "react";
import AppSidebar from "./AppSidebar";
import TopBar from "./TopBar";
import { IS_PUBLIC_DEMO } from "@/lib/api";

interface AppLayoutProps {
  children: ReactNode;
}

export default function AppLayout({ children }: AppLayoutProps) {
  const [collapsed, setCollapsed] = useState(false);
  return (
    <div className="flex min-h-screen bg-background">
      <AppSidebar collapsed={collapsed} onToggle={() => setCollapsed((value) => !value)} />
      <div className={`ml-[72px] min-w-0 flex-1 transition-[margin] duration-200 ${collapsed ? "" : "md:ml-64"}`}>
        <TopBar />
        <main>
          {IS_PUBLIC_DEMO && (
            <aside className="mx-auto max-w-7xl px-4 pt-5 sm:px-6 lg:px-8">
              <div role="note" className="rounded-lg border border-primary/20 bg-primary/5 px-4 py-3 text-sm text-muted-foreground">
                <strong className="text-foreground">Synthetic, read-only research demo.</strong>{" "}
                Queries run against the bundled historical graph with rule-based routing, not a live LLM.
                No actual mailbox or external writes. Please do not enter private information.
                Needs review includes a gold-supplied artificial extractor replay and a separate fixed-sample hosted inference experiment.
              </div>
            </aside>
          )}
          <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
