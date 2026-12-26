"""Repository-relative paths; no dependency on the caller's working directory."""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEMO_DIR = PROJECT_ROOT / "examples" / "dashboard"
BENCHMARKS_DIR = PROJECT_ROOT / "benchmarks"
RUNTIME_DIR = PROJECT_ROOT / "runtime"
RUNTIME_RAW = RUNTIME_DIR / "raw"
RUNTIME_PROCESSED = RUNTIME_DIR / "processed"
RUNTIME_BENCHMARKS = RUNTIME_DIR / "benchmarks"
DEFAULT_INTAKE_DB = RUNTIME_PROCESSED / "intake.sqlite3"

CORS_ORIGINS = [
    "http://localhost:8080", "http://localhost:8081",
    "http://localhost:8084", "http://localhost:3000",
]
API_HOST = "127.0.0.1"
API_PORT = 8000


def dashboard_paths() -> tuple[Path, Path]:
    """Use a complete generated pair, or the shipped synthetic demo.

    An incomplete runtime pair is never mixed with the synthetic baseline.
    Explicit paths are optional and must both be supplied.
    """
    graph_override = os.getenv("AI_CHIEF_GRAPH_PATH")
    truth_override = os.getenv("AI_CHIEF_TRUTH_PATH")
    if graph_override or truth_override:
        if not graph_override or not truth_override:
            raise ValueError("Set both AI_CHIEF_GRAPH_PATH and AI_CHIEF_TRUTH_PATH")
        graph, truth = Path(graph_override), Path(truth_override)
    else:
        graph, truth = RUNTIME_PROCESSED / "graph.json", RUNTIME_PROCESSED / "truth.json"
        if not graph.exists() and not truth.exists():
            graph, truth = DEMO_DIR / "graph.json", DEMO_DIR / "truth.json"
    if not graph.is_file() or not truth.is_file():
        raise FileNotFoundError("Dashboard requires both graph.json and truth.json")
    return graph, truth
