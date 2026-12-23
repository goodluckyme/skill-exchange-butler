"""CLI orchestration — the steps an OpenClaw agent drives in order.

Storyline (163 + qq mock suggestions): baseline snapshot -> tri-state diff
-> sanitize -> classify by policy table -> report -> drift check. If the
library moved since the baseline (count/hash drift), pause and re-diff
instead of exchanging against stale numbers.
"""
import hashlib
import sys
from pathlib import Path

from .classify import POLICY, classify
from .diff import diff3, hashed_inventory
from .mockgen import generate
from .report import delta_report, drift, make_baseline
from .sanitize import scan

ROOT = Path(__file__).resolve().parent.parent


def demo() -> None:
    a_dir, b_dir = ROOT / "mock" / "lib-a", ROOT / "mock" / "lib-b"
    a, b = hashed_inventory(a_dir), hashed_inventory(b_dir)

    snap = make_baseline(a)
    print(f"[0/5 baseline] A snapshot {snap['generated_at']} "
          f"count={snap['count']} hash={snap['library_hash'][:12]}...")

    d = diff3(a, b)
    print(f"[1/5 diff3] identical={d['identical']} diverged={d['diverged']}")
    print(f"  only A: {d['only_a']}\n  only B: {d['only_b']}")

    print("[2/5 sanitize] scanning incoming (only B) ...")
    blocked = []
    for name in d["only_b"]:
        findings = scan((b_dir / name / "SKILL.md").read_text())
        if findings:
            blocked.append(name)
            print(f"  BLOCKED {name}: {[f['kind'] for f in findings]}")
    if not blocked:
        print("  all clean")

    print("[3/5 classify] exclusion policy table, first match wins:")
    for cond, verdict, _ in POLICY:
        print(f"  {cond} -> {verdict}")
    for name in d["only_b"]:
        if name in blocked:
            print(f"  {name}: held (sanitize)")
            continue
        verdict, why = classify(name, (b_dir / name / "SKILL.md").read_text(), set(a))
        print(f"  {name}: {verdict} ({why})")
    for name in d["diverged"]:
        print(f"  {name}: diverged (same name, different hash) -> report, never overwrite")

    print("[4/5 report]")
    print(delta_report(set(a), set(a) | set(d["only_b"]) - set(blocked), d["only_a"]))

    # Drift storyline: peer kept working after the baseline was taken.
    print("[5/5 drift] peer library moved since baseline; re-check before exchange")
    moved = dict(b); moved["new-skill"] = "0" * 64; moved["notes"] = "f" * 64
    dr = drift(make_baseline(b), moved)
    print(f"  baseline {dr['baseline_count']} -> current {dr['current_count']} "
          f"hash_match={dr['hash_match']} added={dr['added']} changed={dr['changed']}")
    print("  drift detected -> pause, re-diff, then exchange only the true delta")


def _hashes(texts: dict[str, str]) -> dict[str, str]:
    return {n: hashlib.sha256(t.encode()).hexdigest() for n, t in texts.items()}


def run_pipeline(
    a_texts: dict[str, str],
    b_texts: dict[str, str],
    a_raw: list[str] | None = None,
    b_raw: list[str] | None = None,
    ledger: frozenset[str] | set[str] = frozenset(),
) -> dict:
    """One full exchange pass, in-memory: baseline -> tri-state diff ->
    sanitize (held) -> policy classify -> merged library + new baseline.

    ``ledger`` carries names already decided in earlier runs (review
    notes taken, items held), so a re-run only exchanges the true delta.
    Review-only skills land as ``<name>-review`` notes; held skills are
    not ingested at all; diverged same-name copies are reported and the
    local copy is kept byte-for-byte.
    """
    a_hashes, b_hashes = _hashes(a_texts), _hashes(b_texts)
    d = diff3(a_hashes, b_hashes)

    held, as_is, review_only, already_decided = [], [], [], []
    merged = dict(a_texts)
    for name in d["only_b"]:
        if name in ledger:
            already_decided.append(name)
            continue
        text = b_texts[name]
        if scan(text):  # sanitize first: held beats every other verdict
            held.append(name)
            continue
        verdict, _why = classify(name, text, set(a_texts))
        if verdict == "as-is":
            as_is.append(name)
            merged[name] = text
        elif verdict == "review-only":
            review_only.append(name)
            merged[f"{name}-review"] = text
        else:  # skip: should not happen for only_b, kept for safety
            already_decided.append(name)

    return {
        "diff": d,
        "held": held,
        "as_is": as_is,
        "review_only": review_only,
        "already_decided": already_decided,
        "duplicates_merged": {
            "a": len(a_raw) - len(set(a_raw)) if a_raw else 0,
            "b": len(b_raw) - len(set(b_raw)) if b_raw else 0,
        },
        "merged": merged,
        "baseline_before": make_baseline(a_hashes),
        "baseline_after": make_baseline(_hashes(merged)),
        "peer_missing": d["only_a"],
        "ledger_next": set(ledger) | set(held) | set(review_only),
    }


def demo_large(seed: int = 42) -> dict:
    """Realistic-scale mock run: hundreds of skills, summary numbers only."""
    mock = generate(seed=seed)
    a, b = mock["a"], mock["b"]
    r = run_pipeline(a, b, mock["a_raw"], mock["b_raw"])
    d, dup = r["diff"], r["duplicates_merged"]

    print(f"[0/5 baseline] A snapshot count={r['baseline_before']['count']} "
          f"hash={r['baseline_before']['library_hash'][:12]}... "
          f"(duplicates merged: A={dup['a']} B={dup['b']})")
    print(f"[1/5 diff3] A={d['counts']['a']} B={d['counts']['b']} "
          f"identical={len(d['identical'])} diverged={len(d['diverged'])} "
          f"only-A={len(d['only_a'])} only-B={len(d['only_b'])}")
    print(f"[2/5 sanitize] scanned {len(d['only_b'])} incoming, "
          f"BLOCKED {len(r['held'])} (fake secrets), e.g. {r['held'][:2]}")
    print(f"[3/5 classify] as-is={len(r['as_is'])} "
          f"review-only={len(r['review_only'])} held={len(r['held'])} "
          f"diverged-reported={len(d['diverged'])} (never overwritten)")
    print("[4/5 report] "
          f"baseline {len(a)} -> current {len(r['merged'])} "
          f"(+{len(r['merged']) - len(a)}: {len(r['as_is'])} as-is + "
          f"{len(r['review_only'])} review notes); "
          f"peer still missing {len(r['peer_missing'])}")

    # Incremental re-run against the new baseline + decision ledger.
    again = run_pipeline(r["merged"], b, ledger=r["ledger_next"])
    print(f"  re-run vs new baseline: new as-is={len(again['as_is'])} "
          f"new review={len(again['review_only'])} "
          f"already decided={len(again['already_decided'])} "
          f"-> only the true delta moves")

    # Drift act: peer library moved after its baseline was taken.
    peer_hashes = _hashes(b)
    moved = dict(peer_hashes)
    for i in range(3):
        moved[f"mock-drift-new-{i:03d}"] = "0" * 64
    for name in sorted(peer_hashes)[:2]:
        moved[name] = "f" * 64
    dr = drift(make_baseline(peer_hashes), moved)
    print(f"[5/5 drift] peer baseline {dr['baseline_count']} -> "
          f"current {dr['current_count']} hash_match={dr['hash_match']} "
          f"added={len(dr['added'])} changed={len(dr['changed'])}")
    print("  drift detected -> pause, re-diff, then exchange only the true delta")
    return r


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["demo"] or args == ["demo", "--small"]:
        demo()
    elif args in (["demo-large"], ["demo", "--large"]):
        demo_large()
    else:
        print("usage: python3 -m src.butler demo [--small|--large]")
