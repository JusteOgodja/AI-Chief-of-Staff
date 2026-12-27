import { ReactNode } from "react";
import { useLocation } from "react-router-dom";
import TopBar from "./TopBar";
import { IS_PUBLIC_DEMO } from "@/lib/api";
import ResearchBoundary from "@/components/shared/ResearchBoundary";

interface AppLayoutProps { children: ReactNode }

export default function AppLayout({ children }: AppLayoutProps) {
  const location = useLocation();
  const isOverview = location.pathname === "/";
  return (
    <div className="research-app min-h-screen bg-background">
      <a href="#main-content" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:rounded focus:bg-white focus:p-3">Skip to content</a>
      <TopBar />
      <main id="main-content" className={`research-shell min-w-0 pb-12 ${isOverview ? "" : "pt-8 sm:pt-11"}`}>
        {!isOverview && IS_PUBLIC_DEMO && <ResearchBoundary />}
        {children}
      </main>
      <footer className="research-shell research-footer">
        <div><strong>AI Chief of Staff</strong><p>{IS_PUBLIC_DEMO ? "Fictional research demonstration. No private data or external decisions." : "Inspect evidence and review uncertain claims before taking action."}</p></div>
        <a href="https://github.com/JusteOgodja/AI-Chief-of-Staff">Source and reproducibility</a>
      </footer>
    </div>
  );
}
