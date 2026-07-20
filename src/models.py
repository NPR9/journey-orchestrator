"""Core data models. Everything the pipeline passes between stages lives here."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class Ticket:
    """Normalized campaign request, parsed from a Jira-style webhook payload."""
    key: str
    summary: str
    campaign_type: str
    market: str
    audience_key: str
    channels: list[str]
    fields: dict[str, Any] = field(default_factory=dict)  # everything else, pattern-specific

    def get(self, name: str, default: Any = None) -> Any:
        return self.fields.get(name, default)


@dataclass
class Check:
    """One readiness gate result."""
    gate: str
    passed: bool
    detail: str


@dataclass
class ReadinessReport:
    ticket_key: str
    checks: list[Check] = field(default_factory=list)

    @property
    def ready(self) -> bool:
        return all(c.passed for c in self.checks)

    def add(self, gate: str, passed: bool, detail: str) -> None:
        self.checks.append(Check(gate, passed, detail))

    def to_dict(self) -> dict:
        return {
            "ticket": self.ticket_key,
            "ready": self.ready,
            "checks": [asdict(c) for c in self.checks],
        }


@dataclass
class JourneyNode:
    node_id: str
    node_type: str
    config: dict[str, Any] = field(default_factory=dict)


@dataclass
class Journey:
    """Draft journey definition — the artifact a human reviews before publish."""
    name: str
    source_ticket: str
    market: str
    pattern: str
    status: str  # always "DRAFT" from this tool; publishing is a human decision
    nodes: list[JourneyNode] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "source_ticket": self.source_ticket,
            "market": self.market,
            "pattern": self.pattern,
            "status": self.status,
            "nodes": [asdict(n) for n in self.nodes],
            "metadata": self.metadata,
        }
