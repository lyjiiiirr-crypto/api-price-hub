from __future__ import annotations

from typing import List
import requests

from .base import BaseFetcher
from ..models import ModelPrice
from ..classifier import classify_model


class OpenRouterFetcher(BaseFetcher):
    name = "openrouter"
    site_url = "https://openrouter.ai"

    API = "https://openrouter.ai/api/v1/models"

    def fetch(self) -> List[ModelPrice]:
        resp = requests.get(self.API, timeout=30, headers={"User-Agent": "api-price-hub/1.0"})
        resp.raise_for_status()
        data = resp.json()
        items: List[ModelPrice] = []
        for m in data.get("data", []):
            model_id = m.get("id") or m.get("name") or ""
            name = m.get("name") or model_id
            pricing = m.get("pricing") or {}
            # OpenRouter prices are USD per token; convert to USD per 1M tokens
            prompt = _to_per_million(pricing.get("prompt"))
            completion = _to_per_million(pricing.get("completion"))
            # skip models with no pricing info at all
            if prompt is None and completion is None:
                # some free models have 0
                if pricing.get("prompt") is None:
                    continue
            modality = m.get("architecture", {}).get("modality") or ""
            input_mods = m.get("architecture", {}).get("input_modalities") or []
            output_mods = m.get("architecture", {}).get("output_modalities") or []
            tags = list({*input_mods, *output_mods})
            category = classify_model(model_id, name, modality=modality, tags=tags)
            # refine by modality
            if category == "other":
                if "image" in output_mods and "text" in output_mods:
                    category = "Image"
                elif "text" in input_mods and "text" in output_mods:
                    category = "LLM"
            # image generation models on openrouter sometimes priced per image/request
            price_unit = "usd_per_1m_tokens"
            if category == "Image" and (pricing.get("image") or (prompt is not None and prompt == 0 and completion == 0)):
                # openrouter may have per-image pricing
                img = pricing.get("image")
                if img is not None:
                    try:
                        prompt = float(img)
                        completion = None
                        price_unit = "usd_per_image"
                    except Exception:
                        pass
            ctx = m.get("context_length") or m.get("top_provider", {}).get("context_length")
            items.append(ModelPrice(
                source=self.name,
                source_url=self.site_url,
                model_id=model_id,
                model_name=name,
                category=category,
                input_price=prompt,
                output_price=completion,
                price_unit=price_unit,
                currency="USD",
                context_window=ctx,
                raw={"id": model_id},
            ))
        return items


def _to_per_million(v) -> float | None:
    if v is None or v == "":
        return None
    try:
        # values are per-token USD strings like "0.000001"
        return float(v) * 1_000_000
    except Exception:
        return None
