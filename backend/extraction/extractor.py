"""Compatibility facade for historical enrichment imports."""
from backend.extraction.heuristic import ExtractedInfo, extract_heuristic
from backend.providers.enrichment import (
    extract_with_openai, extract_with_ollama, get_extractor, get_extractor_from_settings,
)

__all__ = [
    "ExtractedInfo", "extract_heuristic", "extract_with_openai",
    "extract_with_ollama", "get_extractor", "get_extractor_from_settings",
]
