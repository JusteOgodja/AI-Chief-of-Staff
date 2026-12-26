"""Optional model transport for the historical enrichment pipeline."""
from __future__ import annotations
import re
from typing import Any
from backend.extraction.heuristic import ExtractedInfo, extract_heuristic

# Try optional LLM backends (not required)
try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

try:
    import requests
except ImportError:
    requests = None


def extract_with_openai(subject: str, body: str, client: Any, model: str) -> ExtractedInfo:
    """Optional: use OpenAI to extract. Call only when API key is set."""
    if not client or not getattr(client, "chat", None):
        return extract_heuristic(subject, body)
    prompt = f"""From this email extract structured info. Reply with ONLY valid JSON, no markdown.
Subject: {subject[:200]}
Body: {body[:1500]}

JSON format:
{{"topics": ["topic1", "topic2"], "decisions": ["decision1"], "entities_mentioned": ["email@domain.com"], "summary": "one line summary"}}
"""
    try:
        r = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], temperature=0.1)
        text = r.choices[0].message.content.strip()
        text = re.sub(r"^```\w*\n?", "", text).strip()
        import json
        data = json.loads(text)
        return ExtractedInfo(
            topics=data.get("topics", [])[:5],
            decisions=data.get("decisions", [])[:5],
            entities_mentioned=data.get("entities_mentioned", [])[:10],
            summary=data.get("summary", "")[:300],
            raw=data,
        )
    except Exception:
        return extract_heuristic(subject, body)


def _parse_json_from_response(text: str) -> dict | None:
    """Extract a JSON object from LLM response (may contain markdown or extra text)."""
    import json
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*\n?", "", text)
    text = re.sub(r"\n?```\s*$", "", text)
    # Try direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Try to find {...}
    match = re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    return None


def extract_with_ollama(subject: str, body: str, model: str = "llama3.2", base_url: str = "http://localhost:11434") -> ExtractedInfo:
    """Use local Ollama. Requires Ollama installed and model pulled (e.g. ollama run llama3.2)."""
    if not requests:
        return extract_heuristic(subject, body)
    prompt = f"""From this email extract structured info. Reply with ONLY valid JSON, no other text.
Subject: {subject[:200]}
Body: {body[:1500]}

JSON format:
{{"topics": ["topic1", "topic2"], "decisions": ["decision1"], "entities_mentioned": ["email@domain.com"], "summary": "one line summary"}}
"""
    try:
        r = requests.post(
            f"{base_url.rstrip('/')}/api/generate",
            json={"model": model, "prompt": prompt, "stream": False},
            timeout=120,
        )
        r.raise_for_status()
        text = (r.json().get("response") or "").strip()
        data = _parse_json_from_response(text)
        if data:
            return ExtractedInfo(
                topics=data.get("topics", [])[:5],
                decisions=data.get("decisions", [])[:5],
                entities_mentioned=data.get("entities_mentioned", [])[:10],
                summary=(data.get("summary") or "")[:300],
                raw=data,
            )
    except Exception:
        pass
    return extract_heuristic(subject, body)


def get_extractor(
    provider: str = "ollama",
    openai_key: str = "",
    openai_model: str = "gpt-4o-mini",
    ollama_model: str = "llama3.2",
    ollama_base: str = "http://localhost:11434",
):
    """
    Return (extract_fn, provider_name). Use config.get_settings() and pass its values.
    provider: "ollama" (default) | "none" | "openai"
    """
    if provider == "openai" and openai_key and OpenAI:
        client = OpenAI(api_key=openai_key)
        return lambda s, b, sender="", receiver="": extract_with_openai(s, b, client, openai_model), "openai"
    if provider == "ollama" and requests:
        return lambda s, b, sender="", receiver="": extract_with_ollama(s, b, ollama_model, ollama_base), "ollama"
    return lambda s, b, sender="", receiver="": extract_heuristic(s, b, sender, receiver), "heuristic"


def get_extractor_from_settings(settings: Any):
    """Build extractor from config.Settings. Usage: extract_fn, name = get_extractor_from_settings(get_settings())."""
    return get_extractor(
        provider=getattr(settings, "llm_provider", "ollama"),
        openai_key=getattr(settings, "openai_api_key", "") or "",
        openai_model=getattr(settings, "openai_model", "gpt-4o-mini"),
        ollama_model=getattr(settings, "ollama_model", "llama3.2"),
        ollama_base=getattr(settings, "ollama_base_url", "http://localhost:11434"),
    )
