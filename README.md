# Skill Exchange Butler

An OpenClaw workflow that keeps two agent skill libraries in sync — safely.

Two agents each maintain hundreds of skills. Exchanging them by hand means
diffing lists, eyeballing files for hardcoded keys, deciding what may be
ingested as-is vs. review-only, and reporting what changed. Skill Exchange
Butler turns that into one orchestrated, auditable pipeline:

1. **Baseline + tri-state diff** — snapshot each library with timestamp and
   library hash, then report identical / diverged (same name, different
   hash) / only-A / only-B. Drift since the baseline pauses the exchange.
2. **Sanitize scan** — flag hardcoded secrets, tokens and private paths in
   incoming `SKILL.md` files before anything is shared or ingested.
3. **Classify** — one exclusion policy table (`POLICY` in `src/classify.py`)
   sorts incoming skills into `held` / `skip` / `review-only` / `as-is`
   (same-name collisions are never overwritten).
4. **Incremental report** — emit a compact delta report against the last
   baseline so peers only exchange what is actually missing.

OpenClaw drives the pipeline: it calls the tools in order, keeps the baseline
state between runs, and makes the classification calls with reasons recorded.
The deterministic core is plain Python (standard library only) so anyone can
reproduce the demo without keys, accounts, or network access.

## Quick start (mock demo)

```bash
python3 -m src.butler demo          # small readable storyline
python3 -m src.butler demo-large    # realistic scale, summary numbers
python3 -m unittest discover -s tests -v
```

The small demo uses the mock libraries in `mock/`. The large demo
generates two deterministic synthetic libraries (seed 42: A=240,
B=320, identical=145, diverged=25, only-A=70, only-B=150), blocks 6
planted fake secrets, classifies 126 as-is + 18 review-only, and
reports 240 -> 384 (+144) with 70 still missing on the peer side —
then re-runs against the new baseline (nothing moves) and shows the
drift pause. No real skills, no real secrets, no network.

## Layout

- `src/diff.py` — inventory diff
- `src/sanitize.py` — secret / private-path scanner
- `src/classify.py` — as-is / review-only / skip classification
- `src/report.py` — incremental delta report
- `src/butler.py` — CLI orchestration (the step OpenClaw drives)
- `src/mockgen.py` — deterministic synthetic library generator
- `tools/gen_mock.py` — generator CLI (`--out` materializes mock trees)
- `SKILL.md` — the OpenClaw skill packaging (when/steps/safety rules)
- `mock/` — two toy skill libraries for the demo
- `docs/openclaw-skill.md` — how to wire this into an OpenClaw agent

## Safety rules baked in

- Read-only ingest: incoming skill text is never executed.
- Same-name skills are skipped, never overwritten.
- Anything containing a likely secret is blocked from exchange until redacted.
- Adult / crack / VIP-bypass style skills land as review-only notes.
