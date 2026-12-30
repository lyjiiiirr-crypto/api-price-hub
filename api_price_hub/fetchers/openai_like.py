from __future__ import annotations

from typing import List, Optional, Dict, Any
import requests

from .base import BaseFetcher
from ..models import ModelPrice
from ..classifier import classify_model


class OpenAILikeFetcher(BaseFetcher):
    """
    Generic fetcher for OpenAI-compatible relay sites (OneAPI/NewAPI/etc).
    Configurable via constructor. Supports common pricing endpoints:
      - /api/pricing
      - /api/available_model
      - /v1/models (model list only; prices may be missing)
    """

    def __init__(self, name: str, site_url: str, pricing_url: Optional[str] = None,
                 models_url: Optional[str] = None, api_key: Optional[str] = None,
                 currency: str = "USD", extra_headers: Optional[Dict[str, str]] = None):
        self.name = name
        self.site_url = site_url.rstrip("/")
        self.pricing_url = pricing_url
        self.models_url = models_url
        self.api_key = api_key
        self.currency = currency
        self.extra_headers = extra_headers or {}

    def fetch(self) -> List[ModelPrice]:
        # Prefer explicit pricing_url, then common OneAPI/NewAPI endpoints
        candidates = []
        if self.pricing_url:
            candidates.append(self.pricing_url)
        candidates += [
            self.site_url + "/api/pricing",
            self.site_url + "/api/available_model",
        ]
        if self.models_url:
            candidates.append(self.models_url)
        candidates.append(self.site_url + "/v1/models")

        headers = {"User-Agent": "api-price-hub/1.0"}
        headers.update(self.extra_headers)
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        last_err = None
        for url in candidates:
            try:
                r = requests.get(url, timeout=30, headers=headers)
                if r.status_code != 200:
                    last_err = f"{url} -> {r.status_code}"
                    continue
                data = r.json()
                items = self._parse(data, url)
                if items:
                    return items
            except Exception as e:
                last_err = f"{url} -> {e}"
                continue
        if last_err:
            raise RuntimeError(f"no usable endpoint; last error: {last_err}")
        return []

    def _parse(self, data: Any, url: str) -> List[ModelPrice]:
        # Normalize to list of dicts
        rows = []
        if isinstance(data, list):
            rows = data
        elif isinstance(data, dict):
            for k in ("data", "models", "items", "result"):
                v = data.get(k)
                if isinstance(v, list):
                    rows = v
                    break
            # OneAPI /api/pricing returns {success, data: [...]}
            if not rows and isinstance(data.get("data"), dict):
                for k in ("data", "models", "items"):
                    v = data["data"].get(k)
                    if isinstance(v, list):
                        rows = v
                        break
        items: List[ModelPrice] = []
        for m in rows:
            if not isinstance(m, dict):
                continue
            model_id = m.get("model_name") or m.get("id") or m.get("model") or m.get("name") or ""
            if not model_id:
                continue
            name = m.get("display_name") or m.get("name") or model_id
            inp, out, unit = self._extract_price(m)
            category = classify_model(model_id, name, modality=m.get("type") or m.get("modality"),
                                      tags=m.get("tags") if isinstance(m.get("tags"), list) else None)
            # OneAPI type hints: 1=chat, etc. Sometimes 'model_type'
            mtype = str(m.get("type") or m.get("model_type") or "").lower()
            if category == "other":
                if mtype in ("image", "text-to-image"):
                    category = "Image"
                elif mtype in ("audio", "tts"):
                    category = "TTS"
                elif mtype in ("asr", "speech-to-text"):
                    category = "ASR"
            ctx = m.get("context_length") or m.get("max_tokens") or m.get("context_window")
            items.append(ModelPrice(
                source=self.name,
                source_url=self.site_url,
                model_id=str(model_id),
                model_name=str(name),
                category=category,
                input_price=inp,
                output_price=out,
                price_unit=unit,
                currency=self.currency,
                context_window=_to_int(ctx),
                raw={"id": str(model_id), "endpoint": url},
            ))
        return items

    def _extract_price(self, m: dict):
        unit = "usd_per_1m_tokens"
        inp = out = None
        # OneAPI/NewAPI pricing shape
        # model_ratio / completion_ratio relative to base price; or explicit prices
        # Common fields: prompt_price, completion_price (per 1k tokens) OR model_price
        if m.get("prompt_price") is not None:
            inp = _to_float(m.get("prompt_price"))
            # OneAPI prompt_price is usually USD per 1k tokens
            if inp is not None and inp < 1:  # heuristic: per-1k-token
                inp = inp * 1000  # convert to per 1M
        if m.get("completion_price") is not None:
            out = _to_float(m.get("completion_price"))
            if out is not None and out < 1:
                out = out * 1000
        # another common shape
        pricing = m.get("pricing") or m.get("price")
        if isinstance(pricing, dict):
            if inp is None:
                inp = _to_float(pricing.get("input") or pricing.get("prompt") or pricing.get("input_price"))
            if out is None:
                out = _to_float(pricing.get("output") or pricing.get("completion") or pricing.get("output_price"))
            # if values look like per-token (very small), scale up
            if inp is not None and inp > 0 and inp < 0.01:
                inp = inp * 1_000_000
            if out is not None and out > 0 and out < 0.01:
                out = out * 1_000_000
            u = str(pricing.get("unit") or "").lower()
            if "image" in u:
                unit = "usd_per_image"
            elif "minute" in u:
                unit = "usd_per_minute"
            elif "second" in u:
                unit = "usd_per_second"
            elif "char" in u:
                unit = "usd_per_char"
        # model_price (some sites: single price per request or per 1k)
        if inp is None and m.get("model_price") is not None:
            inp = _to_float(m.get("model_price"))
        # sometimes price is per 1M directly
        if inp is None:
            inp = _to_float(m.get("input_price"))
        if out is None:
            out = _to_float(m.get("output_price"))
        return inp, out, unit


def _to_float(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except Exception:
        return None


def _to_int(v):
    if v is None or v == "":
        return None
    try:
        return int(v)
    except Exception:
        return None
