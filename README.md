# journey-orchestrator

Ticket-to-journey automation for multi-market CRM campaign operations.

Takes a Jira-style campaign request, validates it against a versioned **knowledge layer** (journey patterns, market rules, audience mappings, channel policies), and emits a fully-wired **draft** journey definition — with every market-specific exception already applied.

> **Provenance.** Public reference implementation of an architecture I designed and operated in production for campaign orchestration across multiple European markets (Adobe Journey Optimizer stack). All IDs, market rules, audiences, and configurations in this repository are synthetic. Nothing here is production data.

## The problem

Multi-market campaign operations die a death of a thousand lookups. Every campaign build means: which audience segment ID for this market? Which channels are even allowed here? What are quiet hours? Does this market need double opt-in? Which legal footer? Which dedupe namespace? One operator, eight markets, dozens of campaigns per month — the mechanical wiring consumes the team, and every manual lookup is a defect opportunity.

## What this does

```
Jira webhook payload            knowledge layer (versioned JSON)
        │                                │
        ▼                                ▼
  ticket_parser ──► readiness gates (7) ──► builder ──► DRAFT journey JSON
                          │                                   │
                    NOT READY:                          human reviews,
                    exact failure list                  human publishes
                    back to requester
```

1. **Parse** — normalize the incoming ticket.
2. **Readiness** — seven gates run before any build: core fields, pattern known, market supported, pattern-specific fields, audience resolvable, channels allowed in market, send window outside quiet hours. Fail = ticket bounces back with the exact list. Zero engineer time on bad intake.
3. **Build** — walk the pattern's node graph, resolve every ID from the knowledge layer, apply market exceptions (double opt-in, blocked channels, sender IDs, legal footers), emit a draft.

## Quickstart

Zero dependencies. Python 3.10+.

```bash
python -m src.cli list-markets
python -m src.cli build examples/tickets/CAMP-101.json     # clean build
python -m src.cli build examples/tickets/CAMP-103.json     # watch the gates catch it
python -m unittest tests.test_pipeline
```

Sample gate output for the intentionally-broken ticket:

```
Readiness — CAMP-103
  [✓] core_fields        all present
  [✓] pattern_known      'promo_blast' found
  [✓] market_supported   'pl' configured
  [✗] pattern_fields     missing: offer_code
  [✗] audience_mapped    'vip_unknown' not mapped in market 'pl'
  [✗] channels_allowed   blocked in pl: sms (market_policy_2025_q3)
  [✗] send_window        23:30 falls in quiet hours 21:00-07:00 (pl)
  => NOT READY — returned to requester
```

## Design decisions

**Campaign logic is data, not code.** Patterns, market rules, audience maps live in versioned JSON under `knowledge/`. When a market changes quiet hours or a channel gets blocked, an operator edits one file — no deployment, no engineering ticket. In production this is the difference between a rule change taking minutes versus a sprint.

**Readiness before build, always.** The most expensive failure in campaign ops is not a crash — it is a half-configured journey that *looks* done. Gates fail loudly at intake and name every problem at once (not first-failure-only), so the requester fixes the ticket in one round-trip.

**Draft, never live.** The tool refuses to publish. Automation earns organizational trust by removing mechanical work while keeping the go/no-go decision human. This single constraint was what made multi-market rollout of the production version politically viable.

**Market exceptions are first-class.** Double opt-in, blocked channels, sender IDs, legal footers are structured fields the builder consumes — not tribal knowledge in someone's head. New market onboarding = one JSON file.

**API-driven, not UI-driven.** The production predecessor originally attempted browser automation against the campaign tool's canvas UI; intercepting the underlying APIs proved far more reliable. This implementation generates the journey definition directly as structured output for the same reason: UIs churn, contracts churn slower.

## Extending

- Point `ticket_parser` at a real Jira webhook (the payload shape already matches).
- Swap the JSON emitter in `builder.py` for your journey tool's authoring API client.
- Add a market: drop one file into `knowledge/markets/`.

## License

MIT
