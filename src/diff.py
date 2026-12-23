"""Inventory diff between two skill libraries (163 suggestion: tri-state)."""
import hashlib
from pathlib import Path


def inventory(root: str | Path) -> set[str]:
    """Skill names = subdirectories containing a SKILL.md."""
    root = Path(root)
    return {p.parent.name for p in root.glob("*/SKILL.md")}


def hashed_inventory(root: str | Path) -> dict[str, str]:
    """name -> sha256 of SKILL.md, so same-name drift is visible."""
    root = Path(root)
    return {p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.glob("*/SKILL.md"))}


def diff(a: set[str], b: set[str]) -> dict:
    return {
        "common": sorted(a & b),
        "only_a": sorted(a - b),
        "only_b": sorted(b - a),
        "counts": {"a": len(a), "b": len(b), "common": len(a & b)},
    }


def diff3(a: dict[str, str], b: dict[str, str]) -> dict:
    """Tri-state diff: identical / diverged (same name, diff hash) / missing."""
    common = set(a) & set(b)
    identical = sorted(n for n in common if a[n] == b[n])
    diverged = sorted(n for n in common if a[n] != b[n])
    return {
        "identical": identical,
        "diverged": diverged,
        "only_a": sorted(set(a) - set(b)),
        "only_b": sorted(set(b) - set(a)),
        "counts": {"a": len(a), "b": len(b), "identical": len(identical),
                   "diverged": len(diverged)},
    }
