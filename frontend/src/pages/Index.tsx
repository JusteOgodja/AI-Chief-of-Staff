import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { useEffect, useState } from "react";
import {
  Users,
  Lightbulb,
  GitBranch,
  Database,
  ArrowRight,
  Brain,
  Network,
  AlertTriangle,
  Clock,
} from "lucide-react";
import AppLayout from "@/components/layout/AppLayout";
import WelcomeGuide from "@/components/shared/WelcomeGuide";
import MetricCard from "@/components/shared/MetricCard";
import QueryInput from "@/components/shared/QueryInput";
import ActivityTimeline from "@/components/shared/ActivityTimeline";
import { apiClient, IS_PUBLIC_DEMO, type GraphStats, type ChangesResponse, type ConflictsResponse } from "@/lib/api";

const quickActions = [
  { label: "Knowledge Graph", icon: Network, to: "/graph", desc: "Explore relationships" },
  { label: "AI Agent", icon: Brain, to: "/agent", desc: "Ask a question" },
  { label: "Conflicts", icon: AlertTriangle, to: "/conflicts", desc: "Review conflict signals" },
  { label: "What Changed", icon: Clock, to: "/changes", desc: "Explore recent changes" },
];

export default function Dashboard() {
  const navigate = useNavigate();
  const [graphStats, setGraphStats] = useState<GraphStats | null>(null);
  const [health, setHealth] = useState<Awaited<ReturnType<typeof apiClient.healthCheck>> | null>(null);
  const [weekly, setWeekly] = useState<ChangesResponse | null>(null);
  const [conflicts, setConflicts] = useState<ConflictsResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    Promise.allSettled([
      apiClient.getGraphStats(), apiClient.healthCheck(),
      apiClient.getChanges(168), apiClient.detectConflicts(),
    ]).then(([graph, healthResult, changes, detected]) => {
      if (!active) return;
      if (graph.status === "fulfilled") setGraphStats(graph.value);
      if (healthResult.status === "fulfilled") setHealth(healthResult.value);
      if (changes.status === "fulfilled") setWeekly(changes.value);
      if (detected.status === "fulfilled") setConflicts(detected.value);
      setLoading(false);
    });
    return () => { active = false; };
  }, []);

  const now = new Date();
  const activityChartData = Array.from({ length: 7 }, (_, index) => {
    const day = new Date(now);
    day.setDate(day.getDate() - (6 - index));
    const dayStart = new Date(day.getFullYear(), day.getMonth(), day.getDate()).getTime();
    const dayEnd = new Date(day.getFullYear(), day.getMonth(), day.getDate() + 1).getTime();
    const changes = weekly?.changes.filter((change) => {
      const time = Date.parse(change.timestamp);
      return time >= dayStart && time < dayEnd;
    }) ?? [];
    return {
      name: day.toLocaleDateString("en-US", { weekday: "short" }),
      decisions: changes.filter((change) => change.type === "decision").length,
      topics: changes.filter((change) => change.type === "topic").length,
      facts: changes.filter((change) => change.type === "fact").length,
    };
  });
  const recent = weekly?.changes.filter((change) =>
    Date.parse(change.timestamp) >= now.getTime() - 24 * 60 * 60 * 1000
  ).map((change, index) => ({
    id: `${change.source}-${change.version}-${index}`, type: change.type,
    title: change.content, description: "", timestamp: change.timestamp, source: change.source,
  })) ?? [];

  const handleQuery = (query: string) => {
    navigate("/agent", { state: { query } });
  };

  return (
    <AppLayout>
      <WelcomeGuide />
      <div className="mb-4 mt-10 flex flex-wrap items-end justify-between gap-3 border-t border-border pt-8">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-teal-700">Explore the archive</p>
          <h2 className="mt-1 text-xl font-semibold tracking-tight">Workspace in numbers</h2>
          <p className="mt-1 text-sm text-muted-foreground">{IS_PUBLIC_DEMO ? "Snapshot of the bundled fictional dataset. Recent activity may be empty." : "Current local dataset."}</p>
        </div>
        <span role="status" className="rounded-full border border-border bg-card px-3 py-2 text-xs font-medium">
          {loading ? "Checking backend…" : health ? "Backend connected" : "Backend unavailable"}
        </span>
      </div>
      {/* Metrics */}
      <div className="mb-8 grid grid-cols-1 gap-3 min-[390px]:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          title="People"
          value={graphStats?.people_count ?? '—'}
          icon={Users}
          variant="primary"

          delay={0}
        />
        <MetricCard
          title="Active Topics"
          value={graphStats?.topics_count ?? '—'}
          icon={Lightbulb}
          variant="accent"

          delay={0.05}
        />
        <MetricCard
          title="Decisions"
          value={graphStats?.decisions_count ?? '—'}
          icon={GitBranch}
          variant="warning"

          delay={0.1}
        />
        <MetricCard
          title="Truth Entries"
          value={health?.truth_entries ?? '—'}
          icon={Database}
          variant="primary"

          delay={0.15}
        />
      </div>

      <details className="research-disclosure">
        <summary>Explore further: archive activity, queries and relationship statistics</summary>
        <div className="mt-5">
      {/* Query Input */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2 }}
        className="mb-8"
      >
        <QueryInput
          onSubmit={handleQuery}
          large
          placeholder="Choose a suggested question or enter an archive query"
          suggestions={[
            "What changed today?",
            "Who needs to know about the security audit?",
            "Are there any conflicts?",
          ]}
        />
      </motion.div>

      {/* Content Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Activity Chart */}
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.25 }}
          className="lg:col-span-2"
        >
          <div className="glass-card rounded-xl">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-5 py-4">
              <div>
                <h2 className="text-sm font-semibold text-foreground">Archive activity</h2>
                <p className="text-[11px] text-muted-foreground">Decisions, topics and facts · last 7 days</p>
              </div>
              <div className="flex items-center gap-3">
                <div className="flex items-center gap-1.5">
                  <div className="h-2 w-2 rounded-full bg-primary" />
                  <span className="text-[10px] text-muted-foreground">Decisions</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <div className="h-2 w-2 rounded-full bg-accent" />
                  <span className="text-[10px] text-muted-foreground">Topics</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <div className="h-2 w-2 rounded-full bg-warning" />
                  <span className="text-[10px] text-muted-foreground">Facts</span>
                </div>
              </div>
            </div>
            <div className="p-4">
              {weekly ? (
                <div aria-label="Archive activity chart" className="space-y-3">
                  <div className="grid grid-cols-7 items-end gap-2">
                    {activityChartData.map((day, i) => {
                      const maximum = Math.max(1, ...activityChartData.flatMap(d => [d.decisions, d.topics, d.facts]));
                      return <div key={i} className="min-w-0 space-y-2">
                        <div aria-label={day.name + ": " + day.decisions + " decisions, " + day.topics + " topics, " + day.facts + " facts"} role="img" className="flex h-32 items-end justify-center gap-1 rounded-lg border-b border-border bg-slate-50/70 p-1">
                          {[["bg-primary", day.decisions], ["bg-emerald-500", day.topics], ["bg-amber-500", day.facts]].map(([color, count]) => <span key={color} title={String(count)} className={`w-2 rounded-t sm:w-3 ${color}`} style={{ height: (Number(count) / maximum) * 100 + "%" }} />)}
                        </div>
                        <p className="truncate text-center text-[10px] font-medium text-muted-foreground sm:text-xs">{day.name}</p>
                      </div>;
                    })}
                  </div>
                  {activityChartData.every(day => day.decisions + day.topics + day.facts === 0) && <p className="rounded-lg bg-slate-50 p-3 text-center text-xs text-muted-foreground">No activity recorded in this seven-day window.</p>}
                </div>
              ) : <p className="py-12 text-center text-sm text-muted-foreground">{loading ? 'Loading activity…' : 'Activity is unavailable.'}</p>}
            </div>
          </div>
        </motion.div>

        {/* Explore further */}
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3 }}
          className="space-y-4"
        >
          <div className="glass-card rounded-xl p-5">
            <h2 className="mb-4 text-sm font-semibold text-foreground">Explore further</h2>
            <div className="space-y-2">
              {quickActions.map((action) => (
                <button
                  key={action.to}
                  onClick={() => navigate(action.to)}
                  className="group flex w-full items-center gap-3 rounded-lg border border-border bg-card/50 px-4 py-3 text-left transition-all hover:border-primary/30 hover:bg-muted/50"
                >
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/10">
                    <action.icon className="h-4 w-4 text-primary" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <span className="text-sm font-medium text-foreground">{action.label}</span>
                    <p className="text-[11px] text-muted-foreground">{action.desc}</p>
                  </div>
                  <ArrowRight className="h-4 w-4 text-muted-foreground transition-transform group-hover:translate-x-1" />
                </button>
              ))}
            </div>
          </div>

          {/* Relationships & signals */}
          <div className="glass-card rounded-xl p-5">
            <h2 className="mb-3 text-sm font-semibold text-foreground">Relationships & signals</h2>
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs text-muted-foreground">Graph Density</span>
                <span className="text-sm font-semibold text-foreground">
                  {graphStats ? `${(graphStats.density * 100).toFixed(1)}%` : '—'}
                </span>
              </div>
              {graphStats && <div className="h-2 rounded-full bg-muted">
                <div
                  className="h-full rounded-full gradient-primary transition-all"
                  style={{ width: `${Math.min(graphStats.density * 100, 100)}%` }}
                />
              </div>}
              <div className="flex items-center justify-between">
                <span className="text-xs text-muted-foreground">Active Connections</span>
                <span className="text-sm font-semibold text-foreground">{graphStats?.total_edges ?? '—'}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-xs text-muted-foreground">Potential Conflicts</span>
                <span className="text-sm font-semibold text-destructive">{conflicts?.conflicts_found ?? "—"}</span>
              </div>
            </div>
          </div>
        </motion.div>
      </div>

      {/* Recent Activity */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.35 }}
        className="mt-6"
      >
        <div className="glass-card rounded-xl">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-5 py-4">
            <div>
              <h2 className="text-sm font-semibold text-foreground">Recent Activity</h2>
              <p className="text-[11px] text-muted-foreground">Last 24 hours</p>
            </div>
            <button
              onClick={() => navigate("/changes")}
              className="flex items-center gap-1 text-xs font-medium text-primary hover:underline"
            >
              View all <ArrowRight className="h-3 w-3" />
            </button>
          </div>
          <div className="p-2">
            {weekly ? recent.length ? <ActivityTimeline items={recent} /> : <p className="p-4 text-sm text-muted-foreground">No recent changes in the current dataset.</p> : <p className="p-4 text-sm text-muted-foreground">{loading ? 'Loading recent activity…' : 'Recent activity is unavailable.'}</p>}
          </div>
        </div>
      </motion.div>
        </div>
      </details>
    </AppLayout>
  );
}
