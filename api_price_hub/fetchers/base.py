from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List
import logging

from ..models import ModelPrice

log = logging.getLogger(__name__)


class BaseFetcher(ABC):
    name: str = "base"
    site_url: str = ""

    @abstractmethod
    def fetch(self) -> List[ModelPrice]:
        """Fetch and return normalized model prices."""

    def safe_fetch(self) -> List[ModelPrice]:
        try:
            items = self.fetch()
            log.info("%s: fetched %d models", self.name, len(items))
            return items
        except Exception as e:
            log.warning("%s: fetch failed: %s", self.name, e)
            return []
