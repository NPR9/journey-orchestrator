# Contributing

## Running locally

```bash
python -m unittest tests.test_pipeline -v
python -m src.cli list-patterns
python -m src.cli list-markets
python -m src.cli validate examples/tickets/CAMP-101.json
python -m src.cli build examples/tickets/CAMP-102.json --out output/
```

## Adding a market

1. Create `knowledge/markets/{code}.json` with the market schema (see `knowledge/markets/de.json` for reference).
2. Add example ticket(s) to `examples/tickets/` using the new market code.
3. Test readiness: `python -m src.cli validate examples/tickets/CAMP-XXX.json`

## Design philosophy

- **Knowledge in JSON, logic in code.** Market rules and patterns live in versioned data files; the pipeline is the engine that consumes them.
- **Fail loudly at intake.** Readiness gates catch issues before any build attempt.
- **Draft, never live.** The tool never publishes — automation earns trust by refusing to overreach.
