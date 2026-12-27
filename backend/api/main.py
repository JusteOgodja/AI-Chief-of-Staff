"""
FastAPI server for AI Chief of Staff backend.
Provides REST API endpoints for the frontend to interact with AI agents.
"""
import logging
from typing import Optional
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from backend.agents.orchestrator import AgentOrchestrator
from backend.api.contracts import QueryRequest, QueryResponse, GraphStatsResponse, NodeInfo, NodesResponse, EdgeInfo, EdgesResponse
from backend.config.paths import CORS_ORIGINS, API_HOST, API_PORT, dashboard_paths
from backend.api.intake_review import router as intake_review_router

logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="AI Chief of Staff API",
    description="Backend API for AI Chief of Staff organizational intelligence system",
    version="1.0.0"
)

app.include_router(intake_review_router)
dashboard_router = APIRouter()

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize orchestrator (cached)
orchestrator = None

def get_orchestrator():
    global orchestrator
    if orchestrator is None:
        graph_path, truth_path = dashboard_paths()
        orchestrator = AgentOrchestrator(graph_path, truth_path)
    return orchestrator

# API Endpoints
@app.get("/")
@dashboard_router.get("/api/info")
async def root():
    """Root endpoint - API info"""
    return {
        "message": "AI Chief of Staff API",
        "version": "1.0.0",
        "endpoints": {
            "query": "/api/query",
            "graph_stats": "/api/graph/stats",
            "nodes": "/api/graph/nodes",
            "edges": "/api/graph/edges",
            "changes": "/api/changes",
            "conflicts": "/api/conflicts/detect",
            "overload": "/api/overload/{person_email}"
        }
    }

@dashboard_router.post("/api/query", response_model=QueryResponse)
async def process_query(request: QueryRequest, orch: AgentOrchestrator = Depends(get_orchestrator)):
    """Process a query using the AI agent orchestrator"""
    try:
        response = orch.process_query(request.query)
        
        return QueryResponse(
            answer=response.get("answer", "No answer available"),
            results=response.get("results", []),
            changes=response.get("changes", []),
            recommended_notifications=response.get("recommended_notifications", []),
            reasoning=response.get("reasoning"),
            orchestration=response.get("orchestration", {}),
            conflicts_found=len(response.get("conflicts", []))
        )
    except Exception as exc:
        logger.exception("Error processing query")
        raise HTTPException(status_code=500, detail="Internal server error") from exc

@dashboard_router.get("/api/graph/stats", response_model=GraphStatsResponse)
async def get_graph_stats(orch: AgentOrchestrator = Depends(get_orchestrator)):
    """Get knowledge graph statistics"""
    try:
        graph = orch.graph
        
        people_count = len([n for n in graph.nodes() if graph.nodes[n].get("node_type") == "person"])
        topics_count = len([n for n in graph.nodes() if graph.nodes[n].get("node_type") == "topic"])
        decisions_count = len([n for n in graph.nodes() if graph.nodes[n].get("node_type") == "decision"])
        
        import networkx as nx
        density = nx.density(graph)
        
        return GraphStatsResponse(
            total_nodes=graph.number_of_nodes(),
            total_edges=graph.number_of_edges(),
            people_count=people_count,
            topics_count=topics_count,
            decisions_count=decisions_count,
            density=density
        )
    except Exception as exc:
        logger.exception("Error getting graph stats")
        raise HTTPException(status_code=500, detail="Internal server error") from exc

@dashboard_router.get("/api/graph/nodes", response_model=NodesResponse)
async def get_nodes(node_type: Optional[str] = None, limit: int = Query(50, ge=1, le=500), orch: AgentOrchestrator = Depends(get_orchestrator)):
    """Get nodes from the knowledge graph"""
    try:
        graph = orch.graph
        
        if node_type and node_type != "all":
            filtered_nodes = [n for n in graph.nodes() 
                             if graph.nodes[n].get("node_type") == node_type]
        else:
            filtered_nodes = list(graph.nodes())
        
        nodes_data = []
        for node in filtered_nodes[:limit]:
            node_data = graph.nodes[node]
            nodes_data.append(NodeInfo(
                id=node,
                type=node_data.get("node_type", "unknown"),
                label=node_data.get("label", node)[:50],
                connections=graph.degree(node)
            ))
        
        return NodesResponse(
            nodes=nodes_data,
            total_count=len(filtered_nodes)
        )
    except Exception as exc:
        logger.exception("Error getting nodes")
        raise HTTPException(status_code=500, detail="Internal server error") from exc

@dashboard_router.get("/api/graph/edges", response_model=EdgesResponse)
async def get_edges(limit: int = Query(250, ge=1, le=1000), orch: AgentOrchestrator = Depends(get_orchestrator)):
    """Return directed relationships for the graph visualization."""
    graph = orch.graph
    edges = [
        EdgeInfo(
            source=source,
            target=target,
            edge_type=data.get("edge_type") or "related_to",
            weight=data.get("weight", 1),
        )
        for source, target, data in graph.edges(data=True)
    ]
    return EdgesResponse(edges=edges[:limit], total_count=len(edges))


@dashboard_router.get("/api/changes")
async def get_changes(hours: int = Query(24, ge=1, le=876000), orch: AgentOrchestrator = Depends(get_orchestrator)):
    """Get recent changes"""
    try:
        changes_response = orch.memory_agent.what_changed_today(hours=hours)
        return changes_response
    except Exception as exc:
        logger.exception("Error getting changes")
        raise HTTPException(status_code=500, detail="Internal server error") from exc

@dashboard_router.post("/api/conflicts/detect")
async def detect_conflicts(orch: AgentOrchestrator = Depends(get_orchestrator)):
    """Detect conflicts in the system"""
    try:
        conflicts_response = orch.critic_agent.detect_conflicts()
        return conflicts_response
    except Exception as exc:
        logger.exception("Error detecting conflicts")
        raise HTTPException(status_code=500, detail="Internal server error") from exc

@dashboard_router.get("/api/overload/{person_email}")
async def check_overload(person_email: str, orch: AgentOrchestrator = Depends(get_orchestrator)):
    """Check information overload for a person"""
    try:
        overload_response = orch.critic_agent.detect_overload(person_email)
        return overload_response
    except Exception as exc:
        logger.exception("Error checking overload")
        raise HTTPException(status_code=500, detail="Internal server error") from exc

@dashboard_router.get("/api/health")
async def health_check(orch: AgentOrchestrator = Depends(get_orchestrator)):
    """Health check endpoint"""
    try:
        return {
            "status": "healthy",
            "graph_nodes": orch.graph.number_of_nodes(),
            "truth_entries": len(orch.truth.entries)
        }
    except Exception as exc:
        logger.exception("Health check failed")
        raise HTTPException(status_code=500, detail="Internal server error") from exc

app.include_router(dashboard_router)

if __name__ == "__main__":
    uvicorn.run(
        "backend.api.main:app",
        host=API_HOST,
        port=API_PORT,
        reload=True,
        log_level="info"
    )
