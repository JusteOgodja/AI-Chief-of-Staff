import { NavLink } from "react-router-dom";
import { LayoutDashboard, Network, Brain, CalendarClock, ClipboardList, AlertTriangle, ChevronLeft, Zap, ShieldCheck } from "lucide-react";
import { IS_PUBLIC_DEMO } from "@/lib/api";

const groups = [
  { title: "Workspace", items: [
    { to: "/", icon: LayoutDashboard, label: "Overview", short: "Home" },
    { to: "/review", icon: ClipboardList, label: "Try & review", short: "Try AI" },
    { to: "/agent", icon: Brain, label: "Ask the workspace", short: "Ask" },
  ] },
  { title: "Investigate", items: [
    { to: "/graph", icon: Network, label: "Knowledge graph", short: "Graph" },
    { to: "/changes", icon: CalendarClock, label: "Decision timeline", short: "Timeline" },
    { to: "/conflicts", icon: AlertTriangle, label: "Risk signals", short: "Risks" },
  ] },
];

export default function AppSidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  return (
    <>
      <aside aria-label="Desktop navigation" className={`fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground transition-[width] duration-200 lg:flex ${collapsed ? "w-[76px]" : "w-[248px]"}`}>
        <NavLink to="/" className="flex h-[84px] items-center gap-3 px-5" aria-label="AI Chief of Staff home">
          <div className="grid size-9 shrink-0 place-items-center rounded-xl bg-teal-300 text-slate-950"><Zap className="size-5" /></div>
          {!collapsed && <div className="min-w-0 leading-tight"><div className="text-sm font-bold tracking-tight text-white">AI Chief of Staff</div><div className="mt-1 text-[10px] font-medium uppercase tracking-[0.15em] text-slate-400">Decision intelligence</div></div>}
        </NavLink>
        <nav aria-label="Main navigation" className="flex-1 space-y-7 px-3 pt-5">
          {groups.map(group => <div key={group.title} className="space-y-1">
            {!collapsed && <p className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.19em] text-slate-400">{group.title}</p>}
            {group.items.map(item => <NavLink key={item.to} to={item.to} end={item.to === "/"} aria-label={item.label} title={item.label} className={({isActive}) => `group flex min-h-11 items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${isActive ? "bg-teal-300/15 text-teal-200 ring-1 ring-inset ring-teal-300/20" : "text-slate-300 hover:bg-white/5 hover:text-white"} ${collapsed ? "justify-center" : ""}`}>
              <item.icon className="size-[19px] shrink-0" aria-hidden="true" />{!collapsed && <span>{item.label}</span>}
            </NavLink>)}
          </div>)}
        </nav>
        {!collapsed && <div className="m-3 rounded-2xl border border-white/10 bg-white/5 p-4 text-xs leading-relaxed text-slate-300"><ShieldCheck className="mb-2 size-5 text-teal-300" /><p className="font-semibold text-white">{IS_PUBLIC_DEMO ? "Safe research sandbox" : "Local workspace"}</p><p className="mt-1">{IS_PUBLIC_DEMO ? "Fictional data. No mailbox access or external actions." : "Check the source evidence before taking action."}</p></div>}
        <div className="border-t border-white/10 p-3"><button type="button" onClick={onToggle} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} className="flex w-full items-center justify-center gap-2 rounded-lg py-2 text-xs text-slate-300 hover:bg-white/10"><ChevronLeft className={`size-4 ${collapsed ? "rotate-180" : ""}`} />{!collapsed && "Collapse navigation"}</button></div>
      </aside>
      <nav aria-label="Mobile navigation" className="sticky top-0 z-30 border-b border-slate-800 bg-slate-950 px-2 pb-2 pt-3 text-white lg:hidden">
        <div className="mb-2 flex items-center gap-2 px-2"><div className="grid size-7 place-items-center rounded-lg bg-teal-300 text-slate-950"><Zap className="size-4" /></div><span className="text-sm font-bold">AI Chief of Staff</span><span className="ml-auto text-[10px] text-teal-200">{IS_PUBLIC_DEMO ? "Research demo" : "Local"}</span></div>
        <div className="grid grid-cols-3 gap-1 sm:grid-cols-6">{groups.flatMap(group => group.items).map(item => <NavLink key={item.to} to={item.to} end={item.to === "/"} aria-label={item.label} className={({isActive}) => `flex min-h-10 items-center justify-center gap-1.5 rounded-lg px-1 text-[11px] font-medium ${isActive ? "bg-teal-300/15 text-teal-200" : "text-slate-300 hover:bg-white/10"}`}><item.icon className="size-3.5 shrink-0" aria-hidden="true" />{item.short}</NavLink>)}</div>
      </nav>
    </>
  );
}
