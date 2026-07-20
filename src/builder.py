"""Draft journey builder.

Takes a validated ticket + the knowledge layer and emits a DRAFT journey
definition. Deliberately never emits status=LIVE: the tool removes the
mechanical work (node wiring, ID lookups, market exceptions) and keeps the
publish decision human. Automation earns trust by refusing to overreach.
"""
from __future__ import annotations
from datetime import datetime, timezone

from .models import Ticket, Journey, JourneyNode
from .knowledge import KnowledgeLayer

_WAITS = {"wait_2h": "PT2H", "wait_22h": "PT22H", "wait_2d": "P2D",
          "wait_3d": "P3D", "wait_5d": "P5D"}


def build_journey(ticket: Ticket, kl: KnowledgeLayer) -> Journey:
    pattern = kl.pattern(ticket.campaign_type)
    market = kl.market(ticket.market)
    channels = ticket.channels or pattern["default_channels"]
    aud_id = kl.audience_id(ticket.market, ticket.audience_key)
    exceptions = market.get("exceptions", {})

    journey = Journey(
        name=f"{ticket.market.upper()}_{ticket.campaign_type}_{ticket.key}",
        source_ticket=ticket.key,
        market=ticket.market,
        pattern=ticket.campaign_type,
        status="DRAFT",
        metadata={
            "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "offer_code": ticket.get("offer_code"),
            "quiet_hours": market["quiet_hours"],
            "timezone": market["timezone"],
            "builder": "journey-orchestrator/0.1",
        },
    )

    send_idx = 0
    for i, step in enumerate(pattern["graph"]):
        node_id = f"n{i:02d}_{step}"
        if step == "entry_audience":
            node = JourneyNode(node_id, "entry", {"mode": "audience", "audience_id": aud_id})
        elif step == "entry_event":
            node = JourneyNode(node_id, "entry", {"mode": "event",
                                                  "event": ticket.get("trigger_event", "signup")})
        elif step == "consent_gate":
            cfg = {"required_consents": sorted({kl.surface(c)["requires_consent"] for c in channels})}
            if exceptions.get("double_opt_in_required"):
                cfg["double_opt_in"] = True
            node = JourneyNode(node_id, "condition", cfg)
        elif step == "frequency_cap":
            node = JourneyNode(node_id, "condition",
                               {"dedupe_namespaces": [kl.surface(c)["dedupe_namespace"] for c in channels]})
        elif step == "purchase_suppression":
            node = JourneyNode(node_id, "condition",
                               {"exit_on_event": ticket.get("suppression_event", "purchase")})
        elif step.startswith("wait_"):
            node = JourneyNode(node_id, "wait", {"duration": _WAITS.get(step, "P1D")})
        elif step.startswith("conditional_split"):
            node = JourneyNode(node_id, "split", {"criterion": step.replace("conditional_split_", "")})
        elif step.startswith("channel_send"):
            ch = channels[min(send_idx, len(channels) - 1)]
            surface = kl.surface(ch)
            cfg = {"channel": ch, "surface_id": surface["surface_id"],
                   "dedupe_namespace": surface["dedupe_namespace"],
                   "legal_footer_id": exceptions.get("legal_footer_id"),
                   "escalated": step.endswith("escalated")}
            if ch == "sms" and exceptions.get("sms_sender_id"):
                cfg["sender_id"] = exceptions["sms_sender_id"]
            node = JourneyNode(node_id, "action", cfg)
            send_idx += 1
        elif step == "exit":
            node = JourneyNode(node_id, "exit", {})
        else:
            node = JourneyNode(node_id, "unknown", {"raw_step": step})
        journey.nodes.append(node)
    return journey
