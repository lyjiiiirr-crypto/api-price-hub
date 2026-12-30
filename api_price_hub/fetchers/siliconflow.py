from __future__ import annotations

from typing import List
import requests

from .base import BaseFetcher
from ..models import ModelPrice
from ..classifier import classify_model


class SiliconFlowFetcher(BaseFetcher):
    name = "siliconflow"
    site_url = "https://siliconflow.cn"

    # Public model list endpoint (used by their console; may change but widely used)
    API = "https://cloud.siliconflow.cn/api/v1/models"
    # Pricing info endpoint (public)
    PRICE_API = "https://api.siliconflow.cn/v1/models"

    def fetch(self) -> List[ModelPrice]:
        # Try the cloud API first which sometimes includes pricing metadata
        models = self._fetch_models()
        items: List[ModelPrice] = []
        for m in models:
            model_id = m.get("id") or m.get("name") or ""
            if not model_id:
                continue
            name = m.get("name") or model_id
            # siliconflow pricing can appear in various fields
            input_price, output_price, unit = self._extract_price(m)
            modality = m.get("modality") or m.get("type") or ""
            tags = m.get("tags") or []
            category = classify_model(model_id, name, modality=modality, tags=tags)
            # refine using type/sub_type fields common in siliconflow responses
            mtype = (m.get("type") or m.get("object") or "").lower()
            sub = (m.get("sub_type") or "").lower()
            if sub in ("chat", "language"):
                if category == "other":
                    category = "LLM"
            elif sub in ("embedding",):
                category = "Embedding"
            elif sub in ("reranker", "rerank"):
                category = "Rerank"
            elif sub in ("text-to-image", "image"):
                category = "Image"
            elif sub in ("text-to-video", "video"):
                category = "Video"
            elif sub in ("speech-to-text", "asr"):
                category = "ASR"
            elif sub in ("text-to-speech", "tts"):
                category = "TTS"
            elif sub in ("vision", "vl", "multimodal"):
                category = "VL"

            ctx = m.get("context_length") or m.get("max_tokens")
            items.append(ModelPrice(
                source=self.name,
                source_url=self.site_url,
                model_id=model_id,
                model_name=name,
                category=category,
                input_price=input_price,
                output_price=output_price,
                price_unit=unit,
                currency="CNY" if m.get("currency") == "CNY" else "USD",
                context_window=ctx,
                raw={"id": model_id, "sub_type": sub or mtype},
            ))
        return items

    def _fetch_models(self) -> list:
        headers = {"User-Agent": "api-price-hub/1.0"}
        # Try multiple known endpoints
        for url in [self.PRICE_API, self.API, "https://cloud.siliconflow.cn/api/v1/playground/models"]:
            try:
                resp = requests.get(url, timeout=30, headers=headers)
                if resp.status_code != 200:
                    continue
                data = resp.json()
                if isinstance(data, list):
                    return data
                if isinstance(data, dict):
                    for key in ("data", "models", "result"):
                        v = data.get(key)
                        if isinstance(v, list):
                            return v
                        if isinstance(v, dict):
                            # sometimes nested
                            for k2 in ("data", "models", "list"):
                                v2 = v.get(k2)
                                if isinstance(v2, list):
                                    return v2
            except Exception:
                continue
        return []

    def _extract_price(self, m: dict):
        # Common shapes:
        # - price: {input: x, output: y, unit: ...} (CNY per M tokens)
        # - pricing: {prompt: ..., completion: ...}
        # - charge_type + price
        unit = "usd_per_1m_tokens"
        inp = out = None
        pricing = m.get("pricing") or m.get("price") or {}
        if isinstance(pricing, dict):
            # try various field names
            inp = _first_num(pricing, ["input", "prompt", "input_price", "prompt_price", "inputTokenPrice"])
            out = _first_num(pricing, ["output", "completion", "output_price", "completion_price", "outputTokenPrice"])
            u = (pricing.get("unit") or "").lower()
            if "image" in u:
                unit = "usd_per_image"
            elif "second" in u:
                unit = "usd_per_second"
            elif "minute" in u:
                unit = "usd_per_minute"
            elif "char" in u:
                unit = "usd_per_char"
        # some APIs return price as a single number (per M tokens or per request)
        if inp is None and isinstance(m.get("price"), (int, float, str)):
            inp = _to_float(m.get("price"))
        # siliconflow sometimes uses "meta" or direct fields
        if inp is None:
            inp = _first_num(m, ["input_price", "prompt_price"])
            out = out or _first_num(m, ["output_price", "completion_price"])
        return inp, out, unit


def _to_float(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except Exception:
        return None


def _first_num(d: dict, keys: list):
    for k in keys:
        if k in d and d[k] is not None and d[k] != "":
            return _to_float(d[k])
    return None
