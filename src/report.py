"""Incremental delta report + baseline snapshot (163: timestamp + hash)."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def baseline_hash(hashes: dict[str, str]) -> str:
    """One hash for the whole library: sorted name:hash lines."""
    body = "\n".join(f"{n}:{hashes[n]}" for n in sorted(hashes))
    return hashlib.sha256(body.encode()).hexdigest()


def make_baseline(hashes: dict[str, str], now: datetime | None = None) -> dict:
    """Baseline snapshot stamped with time + library hash, so a stale or
    drifted baseline is detectable before exchanging anything."""
    now = now or datetime.now(timezone.utc)
    return {
        "generated_at": now.isoformat(timespec="seconds"),
        "count": len(hashes),
        "library_hash": baseline_hash(hashes),
        "skills": dict(sorted(hashes.items())),
    }


def drift(baseline: dict, current: dict[str, str]) -> dict:
    """Compare a saved baseline against the live library. Any drift means
    pause and re-diff instead of exchanging against stale numbers."""
    old = baseline.get("skills", {})
    return {
        "baseline_at": baseline.get("generated_at"),
        "baseline_count": baseline.get("count", len(old)),
        "current_count": len(current),
        "hash_match": baseline.get("library_hash") == baseline_hash(current),
        "added": sorted(set(current) - set(old)),
        "removed": sorted(set(old) - set(current)),
        "changed": sorted(n for n in set(old) & set(current) if old[n] != current[n]),
    }


def delta_report(baseline: set[str], current: set[str], peer_missing: list[str]) -> str:
    added = sorted(current - baseline)
    lines = [
        f"baseline {len(baseline)} -> current {len(current)} (+{len(added)})",
        f"new: {', '.join(added) if added else '-'}",
        f"peer still missing ({len(peer_missing)}): {', '.join(peer_missing) if peer_missing else '-'}",
    ]
    return "\n".join(lines)


def save_baseline(path: str | Path, hashes: dict[str, str]) -> dict:
    snap = make_baseline(hashes)
    Path(path).write_text(json.dumps(snap, indent=1))
    return snap


def load_baseline(path: str | Path) -> dict:
    p = Path(path)
    if not p.exists():
        return {}
    data = json.loads(p.read_text())
    if isinstance(data, list):  # legacy plain name list
        return {"skills": {n: "" for n in data}, "count": len(data)}
    return data
