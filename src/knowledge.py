"""Knowledge layer access.

The design decision that makes this system maintainable: campaign logic lives
in versioned JSON data, not in code. When a market changes a rule (new quiet
hours, a channel gets blocked, a legal footer rotates), an operator edits one
JSON file — no deployment, no code review of business rules by engineers who
don't own them.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"


class KnowledgeLayer:
    def __init__(self, base_dir: Path = KNOWLEDGE_DIR):
        self.base_dir = base_dir
        self.patterns: dict[str, Any] = self._load(base_dir / "journey_patterns.json")["patterns"]
        self.surfaces: dict[str, Any] = self._load(base_dir / "channel_surfaces.json")
        self.markets: dict[str, Any] = {}
        for f in sorted((base_dir / "markets").glob("*.json")):
            data = self._load(f)
            self.markets[data["market"]] = data

    @staticmethod
    def _load(path: Path) -> dict:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)

    # --- lookups used by readiness + builder ---

    def pattern(self, name: str) -> dict | None:
        return self.patterns.get(name)

    def market(self, code: str) -> dict | None:
        return self.markets.get(code)

    def audience_id(self, market_code: str, audience_key: str) -> str | None:
        m = self.market(market_code)
        if not m:
            return None
        return m.get("audiences", {}).get(audience_key)

    def surface(self, channel: str) -> dict | None:
        return self.surfaces.get(channel)
