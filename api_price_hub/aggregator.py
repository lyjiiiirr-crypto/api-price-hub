from __future__ import annotations

from typing import List, Dict, Any, Optional
import logging
from collections import defaultdict

from .models import ModelPrice
from .config import OPENAI_LIKE_SOURCES, ENABLE_OPENROUTER, ENABLE_SILICONFLOW, ENABLE_PPIO, CATEGORIES
from .fetchers import OpenRouterFetcher, SiliconFlowFetcher, PPIOFetcher, OpenAILikeFetcher

log = logging.getLogger(__name__)


def build_fetchers():
    fetchers = []
    if ENABLE_OPENROUTER:
        fetchers.append(OpenRouterFetcher())
    if ENABLE_SILICONFLOW:
        fetchers.append(SiliconFlowFetcher())
    if ENABLE_PPIO:
        fetchers.append(PPIOFetcher())
    for cfg in OPENAI_LIKE_SOURCES:
        fetchers.append(OpenAILikeFetcher(**cfg))
    return fetchers


def collect() -> List[ModelPrice]:
    items: List[ModelPrice] = []
    for f in build_fetchers():
        log.info("Fetching from %s ...", f.name)
        items.extend(f.safe_fetch())
    # normalize/dedupe light: keep all (same model can appear on multiple sources, which is useful for comparison)
    # but drop entries with no name
    items = [it for it in items if it.model_id]
    return items


def by_category(items: List[ModelPrice]) -> Dict[str, List[ModelPrice]]:
    grouped: Dict[str, List[ModelPrice]] = defaultdict(list)
    for it in items:
        grouped[it.category or "other"].append(it)
    # sort each category by price ascending
    for cat, arr in grouped.items():
        arr.sort(key=lambda x: (x.sort_key(), x.model_name.lower(), x.source))
    # return in preferred order
    out: Dict[str, List[ModelPrice]] = {}
    for cat in CATEGORIES:
        if cat in grouped:
            out[cat] = grouped[cat]
    for cat, arr in grouped.items():
        if cat not in out:
            out[cat] = arr
    return out


def summarize(items: List[ModelPrice]) -> Dict[str, Any]:
    grouped = by_category(items)
    return {
        "total_models": len(items),
        "sources": sorted({it.source for it in items}),
        "categories": {cat: len(arr) for cat, arr in grouped.items()},
    }
