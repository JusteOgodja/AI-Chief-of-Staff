import { ReactNode, useState } from "react";
import AppSidebar from "./AppSidebar";
import TopBar from "./TopBar";
import { IS_PUBLIC_DEMO } from "@/lib/api";
import { ShieldCheck } from "lucide-react";

interface AppLayoutProps { children: ReactNode }

export default function AppLayout({ children }: AppLayoutProps) {
  const [collapsed, setCollapsed] = useState(false);
  return (
    <div className="min-h-screen bg-background">
      <a href="#main-content" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:rounded-lg focus:bg-white focus:p-3">Skip to content</a>
      <AppSidebar collapsed={collapsed} onToggle={() => setCollapsed(value => !value)} />
      <div className={`min-w-0 transition-[margin] duration-200 ${collapsed ? "lg:ml-[76px]" : "lg:ml-[248px]"}`}>
        <TopBar />
        <main id="main-content" className="mx-auto max-w-[1440px] px-4 pb-12 pt-5 sm:px-7 lg:px-10 lg:pt-8">
          {IS_PUBLIC_DEMO && (
            <aside role="note" className="mb-6 flex items-start gap-3 rounded-xl border border-teal-200 bg-teal-50/80 px-4 py-3 text-xs leading-relaxed text-teal-950 sm:text-sm">
              <ShieldCheck className="mt-0.5 size-5 shrink-0 text-teal-700" aria-hidden="true" />
              <div><strong>Synthetic, read-only research demo.</strong> Explore a fictional archive, or run the separate hosted model experiment. Archive queries use rule-based routing; no real mailbox, private information or external actions.</div>
            </aside>
          )}
          {children}
        </main>
      </div>
    </div>
  );
}
