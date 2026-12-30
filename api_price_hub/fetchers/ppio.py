from __future__ import annotations

from typing import List
import requests

from .base import BaseFetcher
from ..models import ModelPrice
from ..classifier import classify_model


class PPIOFetcher(BaseFetcher):
    """
    PPIO (派欧云) public model/pricing endpoint.
    PPIO exposes pricing on their model pages; there is also a public API used by the console.
    We try known public endpoints gracefully.
    """
    name = "ppio"
    site_url = "https://ppinfra.com"

    CANDIDATE_APIS = [
        "https://api.ppinfra.com/v3/openai/models",
        "https://ppinfra.com/api/v1/models",
        "https://api.ppinfra.com/openai/v1/models",
    ]

    def fetch(self) -> List[ModelPrice]:
        models = self._fetch_models()
        items: List[ModelPrice] = []
        for m in models:
            model_id = m.get("id") or m.get("model") or m.get("name") or ""
            if not model_id:
                continue
            name = m.get("display_name") or m.get("name") or model_id
            inp, out, unit = self._extract_price(m)
            category = classify_model(model_id, name, modality=m.get("type") or m.get("modality"), tags=m.get("tags"))
            ctx = m.get("context_length") or m.get("max_context_length")
            items.append(ModelPrice(
                source=self.name,
                source_url=self.site_url,
                model_id=model_id,
                model_name=name,
                category=category,
                input_price=inp,
                output_price=out,
                price_unit=unit,
                currency="CNY",
                context_window=ctx,
                raw={"id": model_id},
            ))
        return items

    def _fetch_models(self) -> list:
        headers = {"User-Agent": "api-price-hub/1.0"}
        for url in self.CANDIDATE_APIS:
            try:
                r = requests.get(url, timeout=30, headers=headers)
                if r.status_code != 200:
                    continue
                data = r.json()
                if isinstance(data, list):
                    return data
                if isinstance(data, dict):
                    for k in ("data", "models", "items"):
                        v = data.get(k)
                        if isinstance(v, list):
                            return v
            except Exception:
                continue
        return []

    def _extract_price(self, m: dict):
        unit = "usd_per_1m_tokens"
        inp = out = None
        pricing = m.get("pricing") or m.get("price") or {}
        if isinstance(pricing, dict):
            for k in ("input", "prompt", "input_price", "prompt_price_per_m"):
                if k in pricing and pricing[k] not in (None, ""):
                    try:
                        inp = float(pricing[k])
                        break
                    except Exception:
                        pass
            for k in ("output", "completion", "output_price", "completion_price_per_m"):
                if k in pricing and pricing[k] not in (None, ""):
                    try:
                        out = float(pricing[k])
                        break
                    except Exception:
                        pass
            u = str(pricing.get("unit") or "").lower()
            if "image" in u:
                unit = "usd_per_image"
            elif "second" in u:
                unit = "usd_per_second"
            elif "minute" in u:
                unit = "usd_per_minute"
        if inp is None:
            for k in ("input_price", "prompt_price"):
                if m.get(k) is not None:
                    try:
                        inp = float(m[k])
                        break
                    except Exception:
                        pass
        if out is None:
            for k in ("output_price", "completion_price"):
                if m.get(k) is not None:
                    try:
                        out = float(m[k])
                        break
                    except Exception:
                        pass
        return inp, out, unit
