"""Ticket parsing + readiness gates.

Readiness runs BEFORE any build attempt. In production operations, the most
expensive failure mode is a half-configured journey sitting in the tool: it
looks done, it isn't, and someone publishes it. Gates fail loudly at intake
instead. A ticket that fails readiness goes back to the requester with the
exact list of what's missing — no engineer time spent.
"""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path

from .models import Ticket, ReadinessReport
from .knowledge import KnowledgeLayer

CORE_FIELDS = ["campaign_type", "market", "audience_key"]


def parse_ticket(path: str | Path) -> Ticket:
    """Accepts a Jira-style webhook payload: {"key": ..., "fields": {...}}."""
    with open(path, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    f = dict(raw.get("fields", {}))
    return Ticket(
        key=raw.get("key", "UNKNOWN"),
        summary=f.pop("summary", ""),
        campaign_type=f.pop("campaign_type", ""),
        market=f.pop("market", ""),
        audience_key=f.pop("audience_key", ""),
        channels=f.pop("channels", []),
        fields=f,
    )


def run_readiness(ticket: Ticket, kl: KnowledgeLayer) -> ReadinessReport:
    report = ReadinessReport(ticket_key=ticket.key)

    # Gate 1 — core fields present
    missing = [c for c in CORE_FIELDS if not getattr(ticket, c)]
    report.add("core_fields", not missing,
               "all present" if not missing else f"missing: {', '.join(missing)}")

    # Gate 2 — pattern exists in knowledge layer
    pattern = kl.pattern(ticket.campaign_type)
    report.add("pattern_known", pattern is not None,
               f"'{ticket.campaign_type}' found" if pattern
               else f"'{ticket.campaign_type}' not in pattern library")

    # Gate 3 — market supported
    market = kl.market(ticket.market)
    report.add("market_supported", market is not None,
               f"'{ticket.market}' configured" if market
               else f"'{ticket.market}' has no market config")

    if not pattern or not market:
        return report  # downstream gates depend on these

    # Gate 4 — pattern-specific required fields
    missing_req = [r for r in pattern["required_fields"]
                   if r not in ("audience_key",) and ticket.get(r) is None]
    report.add("pattern_fields", not missing_req,
               "all present" if not missing_req else f"missing: {', '.join(missing_req)}")

    # Gate 5 — audience resolvable to a real segment ID
    aud_id = kl.audience_id(ticket.market, ticket.audience_key)
    report.add("audience_mapped", aud_id is not None,
               f"'{ticket.audience_key}' -> {aud_id}" if aud_id
               else f"'{ticket.audience_key}' not mapped in market '{ticket.market}'")

    # Gate 6 — every requested channel allowed in this market
    channels = ticket.channels or pattern["default_channels"]
    blocked = [c for c in channels if c not in market["allowed_channels"]]
    detail = "all allowed" if not blocked else (
        f"blocked in {ticket.market}: {', '.join(blocked)}"
        + (f" ({market['exceptions'].get('sms_blocked_reason')})"
           if "sms" in blocked and market.get("exceptions", {}).get("sms_blocked_reason") else "")
    )
    report.add("channels_allowed", not blocked, detail)

    # Gate 7 — send window respects market quiet hours
    sw = ticket.get("send_window_start")
    if sw:
        try:
            hhmm = datetime.fromisoformat(sw).strftime("%H:%M")
            q = market["quiet_hours"]
            in_quiet = (hhmm >= q["start"]) or (hhmm < q["end"])  # window wraps midnight
            report.add("send_window", not in_quiet,
                       f"{hhmm} ok" if not in_quiet
                       else f"{hhmm} falls in quiet hours {q['start']}-{q['end']} ({ticket.market})")
        except ValueError:
            report.add("send_window", False, f"unparseable send_window_start: {sw}")
    return report
