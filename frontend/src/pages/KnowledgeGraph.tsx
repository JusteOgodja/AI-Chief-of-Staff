import { useState, useMemo, useRef, useEffect } from "react";
import { motion } from "framer-motion";
import { Search, ZoomIn, ZoomOut, Maximize2, Filter } from "lucide-react";
import AppLayout from "@/components/layout/AppLayout";
import NodeBadge from "@/components/shared/NodeBadge";
import type { NodeType } from "@/lib/types";
import { apiClient, type GraphEdgeInfo, type GraphStats, type NodeInfo } from "@/lib/api";

type GraphNode = NodeInfo & { type: NodeType };

function isGraphNode(node: NodeInfo): node is GraphNode {
  return node.type === "person" || node.type === "topic" || node.type === "decision";
}

type FilterType = "all" | NodeType;

// Simple force-layout positions (pre-computed-ish with some variation)
function layoutNodes(nodes: GraphNode[], width: number, height: number): (GraphNode & { x: number; y: number })[] {
  const cx = width / 2;
  const cy = height / 2;
  const people = nodes.filter((n) => n.type === "person");
  const topics = nodes.filter((n) => n.type === "topic");
  const decisions = nodes.filter((n) => n.type === "decision");

  const placeCircle = (items: GraphNode[], radius: number, offset: number) =>
    items.map((n, i) => {
      const angle = (2 * Math.PI * i) / items.length + offset;
      return { ...n, x: cx + radius * Math.cos(angle), y: cy + radius * Math.sin(angle) };
    });

  return [
    ...placeCircle(people, Math.min(width, height) * 0.18, 0),
    ...placeCircle(topics, Math.min(width, height) * 0.34, Math.PI / 17),
    ...placeCircle(decisions, Math.min(width, height) * 0.26, Math.PI / 7),
  ];
}

const nodeColors: Record<NodeType, string> = {
  person: "hsl(217, 91%, 60%)",
  topic: "hsl(160, 84%, 39%)",
  decision: "hsl(38, 92%, 50%)",
};

const nodeColorsLight: Record<NodeType, string> = {
  person: "hsl(217, 91%, 60%, 0.15)",
  topic: "hsl(160, 84%, 39%, 0.15)",
  decision: "hsl(38, 92%, 50%, 0.15)",
};

export default function KnowledgeGraph() {
  const [nodes, setNodes] = useState<GraphNode[]>([]);
  const [edges, setEdges] = useState<GraphEdgeInfo[]>([]);
  const [graphStats, setGraphStats] = useState<GraphStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([apiClient.getGraphStats(), apiClient.getNodes(undefined, 100), apiClient.getEdges()])
      .then(([stats, nodeData, edgeData]) => {
        if (!active) return;
        setGraphStats(stats);
        setNodes(nodeData.nodes.filter(isGraphNode));
        setEdges(edgeData.edges);
      })
      .catch(() => {
        if (active) setError("Could not reach the knowledge graph API. Check that the local backend is running.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, []);

  const [filter, setFilter] = useState<FilterType>("all");
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [searchTerm, setSearchTerm] = useState("");
  const [zoom, setZoom] = useState(1);
  const svgRef = useRef<SVGSVGElement>(null);
  const [dimensions, setDimensions] = useState({ width: 900, height: 600 });
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const obs = new ResizeObserver((entries) => {
      const { width, height } = entries[0].contentRect;
      setDimensions({ width: Math.max(600, width), height: Math.max(400, height) });
    });
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  const filteredNodes = useMemo(() => {
    let filteredNodes = nodes;
    if (filter !== "all") filteredNodes = filteredNodes.filter((n) => n.type === filter);
    if (searchTerm) {
      const s = searchTerm.toLowerCase();
      filteredNodes = filteredNodes.filter((n) => n.id.toLowerCase().includes(s) || n.label.toLowerCase().includes(s));
    }
    return filteredNodes;
  }, [nodes, filter, searchTerm]);

  const positioned = useMemo(
    () => layoutNodes(filteredNodes, dimensions.width, dimensions.height),
    [filteredNodes, dimensions]
  );

  const posMap = useMemo(() => {
    const m = new Map<string, { x: number; y: number }>();
    positioned.forEach((n) => m.set(n.id, { x: n.x, y: n.y }));
    return m;
  }, [positioned]);

  const visibleEdges = useMemo(
    () => edges.filter((e) => posMap.has(e.source) && posMap.has(e.target)),
    [posMap, edges]
  );

  const nodeConnections = useMemo(() => {
    if (!selectedNode) return [];
    return edges
      .filter((e) => e.source === selectedNode.id || e.target === selectedNode.id)
      .map((e) => {
        const otherId = e.source === selectedNode.id ? e.target : e.source;
        const other = nodes.find((n) => n.id === otherId);
        return { edge: e, node: other };
      })
      .filter((c) => c.node);
  }, [selectedNode, edges, nodes]);

  return (
    <AppLayout>
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-6">
        {/* Header */}
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="mb-1 text-[11px] font-semibold uppercase tracking-[0.16em] text-teal-700">Investigate relationships</p><h1 className="text-3xl font-bold tracking-tight text-foreground">Knowledge graph</h1>
            <p className="text-sm text-muted-foreground">
              {graphStats ? `${graphStats.total_nodes} nodes · ${graphStats.total_edges} edges · ${(graphStats.density * 100).toFixed(1)}% density` : "Connection data not yet available"}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <input
                type="text"
                aria-label="Search graph nodes"
              placeholder="Search nodes..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="h-9 rounded-lg border border-border bg-card pl-9 pr-3 text-sm text-foreground placeholder:text-muted-foreground focus:border-primary/50 focus:outline-none"
              />
            </div>
          </div>
        </div>

        {loading && <p role="status" className="text-sm text-muted-foreground">Loading knowledge graph…</p>}
        {error && <p role="alert" className="rounded-lg border border-destructive/50 p-3 text-sm">{error}</p>}

        <p className="rounded-xl border border-border bg-white p-4 text-sm leading-6 text-muted-foreground"><strong className="text-foreground">How to use:</strong> Filter people, topics or decisions, then select a node to inspect its connections. The graph shows recorded relationships, not causality.</p>
        {/* Filters */}
        <div className="flex flex-wrap items-center gap-2">
          <Filter className="h-4 w-4 text-muted-foreground" />
          {(["all", "person", "topic", "decision"] as FilterType[]).map((f) => (
            <button
              key={f}
              aria-pressed={filter === f}
              onClick={() => setFilter(f)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium capitalize transition-all ${
                filter === f
                  ? "gradient-primary text-primary-foreground"
                  : "border border-border bg-card text-muted-foreground hover:text-foreground"
              }`}
            >
              {f === "all" ? "All Types" : f}
              {f !== "all" && (
                <span className="ml-1.5 opacity-70">
                  ({nodes.filter((n) => n.type === f).length})
                </span>
              )}
            </button>
          ))}

          <div className="ml-auto flex items-center gap-1">
            <button aria-label="Zoom out" onClick={() => setZoom((z) => Math.max(0.5, z - 0.1))} className="rounded-lg p-2 text-muted-foreground hover:bg-muted">
              <ZoomOut className="h-4 w-4" />
            </button>
            <span className="min-w-[3rem] text-center text-xs text-muted-foreground">{Math.round(zoom * 100)}%</span>
            <button aria-label="Zoom in" onClick={() => setZoom((z) => Math.min(2, z + 0.1))} className="rounded-lg p-2 text-muted-foreground hover:bg-muted">
              <ZoomIn className="h-4 w-4" />
            </button>
            <button aria-label="Reset zoom" onClick={() => setZoom(1)} className="rounded-lg p-2 text-muted-foreground hover:bg-muted">
              <Maximize2 className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Graph + Detail */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div ref={containerRef} className="glass-card min-w-0 overflow-hidden rounded-2xl lg:col-span-2" style={{ minHeight: 440 }}>
            <svg
              ref={svgRef}
              width={dimensions.width}
              height={dimensions.height}
              viewBox={`0 0 ${dimensions.width} ${dimensions.height}`}
              className="w-full"
              style={{ transform: `scale(${zoom})`, transformOrigin: "center" }}
            >
              {/* Edges */}
              {visibleEdges.map((e, i) => {
                const s = posMap.get(e.source)!;
                const t = posMap.get(e.target)!;
                const isHighlighted = selectedNode && (e.source === selectedNode.id || e.target === selectedNode.id);
                return (
                  <line
                    key={i}
                    x1={s.x}
                    y1={s.y}
                    x2={t.x}
                    y2={t.y}
                    stroke={isHighlighted ? "hsl(217, 91%, 60%)" : "hsl(215, 16%, 47%, 0.2)"}
                    strokeWidth={isHighlighted ? Math.max(1.5, e.weight / 8) : Math.max(0.5, e.weight / 15)}
                    strokeOpacity={selectedNode ? (isHighlighted ? 0.8 : 0.1) : 0.3}
                  />
                );
              })}

              {/* Nodes */}
              {positioned.map((node) => {
                const r = Math.max(8, Math.min(20, node.connections * 1.5));
                const isSelected = selectedNode?.id === node.id;
                const isDimmed = selectedNode && !isSelected && !nodeConnections.some((c) => c.node?.id === node.id);

                return (
                  <g
                    key={node.id}
                    role="button"
                    tabIndex={0}
                    aria-label={node.label + " (" + node.type + ")"}
                    aria-pressed={isSelected}
                    onKeyDown={event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); setSelectedNode(isSelected ? null : node); } }}
                    onClick={() => setSelectedNode(isSelected ? null : node)}
                    className="cursor-pointer"
                    opacity={isDimmed ? 0.2 : 1}
                  >
                    <circle
                      cx={node.x}
                      cy={node.y}
                      r={r + 4}
                      fill={nodeColorsLight[node.type]}
                      className="transition-all duration-200"
                    />
                    <circle
                      cx={node.x}
                      cy={node.y}
                      r={r}
                      fill={nodeColors[node.type]}
                      stroke={isSelected ? "white" : "transparent"}
                      strokeWidth={isSelected ? 2 : 0}
                      className="transition-all duration-200"
                    />
                    <text
                      x={node.x}
                      y={node.y + r + 14}
                      textAnchor="middle"
                      className="fill-foreground text-[10px] font-medium pointer-events-none"
                    >
                      {node.label.length > 18 ? node.label.slice(0, 16) + "…" : node.label}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>

          {/* Detail Panel */}
          <div className="space-y-4">
            {selectedNode ? (
              <motion.div
                initial={{ opacity: 0, x: 10 }}
                animate={{ opacity: 1, x: 0 }}
                className="glass-card rounded-xl p-5 space-y-4"
              >
                <div className="space-y-2">
                  <NodeBadge type={selectedNode.type} size="md" />
                  <h3 className="text-lg font-semibold text-foreground">{selectedNode.label}</h3>
                  <p className="break-all text-xs text-muted-foreground">{selectedNode.id}</p>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div className="rounded-lg bg-muted/50 p-3">
                    <p className="text-xs text-muted-foreground">Connections</p>
                    <p className="text-xl font-bold text-foreground">{selectedNode.connections}</p>
                  </div>
                  <div className="rounded-lg bg-muted/50 p-3">
                    <p className="text-xs text-muted-foreground">Edges</p>
                    <p className="text-xl font-bold text-foreground">{nodeConnections.length}</p>
                  </div>
                </div>

                <div>
                  <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Connected To
                  </h4>
                  <div className="space-y-1.5 max-h-60 overflow-y-auto">
                    {nodeConnections.map((c, i) => (
                      <button
                        key={i}
                        onClick={() => setSelectedNode(c.node!)}
                        className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left transition-colors hover:bg-muted/50"
                      >
                        <div
                          className="h-2.5 w-2.5 rounded-full"
                          style={{ backgroundColor: nodeColors[c.node!.type] }}
                        />
                        <span className="flex-1 truncate text-sm text-foreground">{c.node!.label}</span>
                        <span className="text-[10px] text-muted-foreground">{c.edge.edge_type.replace(/_/g, " ")}</span>
                      </button>
                    ))}
                  </div>
                </div>
              </motion.div>
            ) : (
              <div className="glass-card rounded-xl p-5 text-center">
                <p className="text-sm text-muted-foreground">Click a node to explore its connections</p>
              </div>
            )}

            {/* Stats */}
            <div className="glass-card rounded-xl p-5">
              <h3 className="mb-3 text-sm font-semibold text-foreground">Graph Statistics</h3>
              <div className="space-y-2.5">
                {[
                  { label: "Total Nodes", value: graphStats?.total_nodes ?? "—" },
                  { label: "People", value: graphStats?.people_count ?? "—", color: nodeColors.person },
                  { label: "Topics", value: graphStats?.topics_count ?? "—", color: nodeColors.topic },
                  { label: "Decisions", value: graphStats?.decisions_count ?? "—", color: nodeColors.decision },
                  { label: "Total Edges", value: graphStats?.total_edges ?? "—" },
                  { label: "Network Density", value: `${((graphStats?.density || 0) * 100).toFixed(1)}%` },
                ].map((stat) => (
                  <div key={stat.label} className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      {stat.color && (
                        <div className="h-2 w-2 rounded-full" style={{ backgroundColor: stat.color }} />
                      )}
                      <span className="text-xs text-muted-foreground">{stat.label}</span>
                    </div>
                    <span className="text-sm font-semibold text-foreground">{stat.value}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </motion.div>
    </AppLayout>
  );
}
