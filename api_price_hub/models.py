from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, Any


# Normalized price unit: USD per 1M tokens (for token-based models)
# or USD per unit (per image, per minute, per character, per request) depending on price_unit.
@dataclass
class ModelPrice:
    source: str                  # relay site name
    source_url: str              # site base/url
    model_id: str                # model id as shown by source
    model_name: str              # display name
    category: str = "other"      # ASR, TTS, LLM, VL, Image, Video, Embedding, Rerank, other
    input_price: Optional[float] = None   # USD per 1M tokens (or per unit)
    output_price: Optional[float] = None  # USD per 1M tokens
    price_unit: str = "usd_per_1m_tokens" # usd_per_1m_tokens | usd_per_image | usd_per_minute | usd_per_second | usd_per_char | usd_per_request | unknown
    currency: str = "USD"
    context_window: Optional[int] = None
    raw: Dict[str, Any] = field(default_factory=dict)

    def sort_key(self) -> float:
        """Sort key: lower is cheaper. Uses input+output avg when available."""
        vals = [v for v in (self.input_price, self.output_price) if v is not None]
        if not vals:
            return float("inf")
        return sum(vals) / len(vals)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        # don't bloat exports with raw by default; keep it but caller can drop
        return d
