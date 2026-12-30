from __future__ import annotations

"""
Source configuration.

This project ships with a few well-known public sources. You can add more
OpenAI-compatible / OneAPI-NewAPI relay sites by appending to OPENAI_LIKE_SOURCES.

Each entry: {"name": ..., "site_url": ..., "pricing_url": optional, "models_url": optional, "currency": "USD"/"CNY"}
Only public endpoints are used; no API keys required.
"""
from typing import List, Dict, Any

# OpenAI-compatible / OneAPI-NewAPI relay sites (public pricing endpoints).
# These are examples; availability changes over time. The fetcher fails gracefully per source.
OPENAI_LIKE_SOURCES: List[Dict[str, Any]] = [
    # Add public relay sites here. Examples (uncomment/adjust as needed):
    # {"name": "example-relay", "site_url": "https://api.example.com", "currency": "USD"},
]

# Built-in dedicated fetchers are enabled by default.
ENABLE_OPENROUTER = True
ENABLE_SILICONFLOW = True
ENABLE_PPIO = True

# Categories to show in report (order)
CATEGORIES = ["LLM", "VL", "ASR", "TTS", "Image", "Video", "Embedding", "Rerank", "other"]
