"""Deterministic synthetic skill-library generator.

Produces two mock inventories at a realistic scale (hundreds of skills)
so the demo exercises the same magnitudes as a real exchange, without
using any real skill name, private data, key, or path. Every name is an
invented ``mock-*`` combination; every planted "secret" is an obviously
fake string built from the seed, present only so the sanitize scanner
has something to block.

Same seed + same sizes => byte-identical output, so demo numbers in the
README / submission post stay reproducible.
"""
import random

_ADJECTIVES = (
    "amber", "brisk", "cedar", "delta", "ember", "flint", "garnet",
    "harbor", "indigo", "juniper", "kepler", "lumen", "marble", "north",
    "onyx", "pepper", "quartz", "rowan", "sable", "tundra", "umber",
    "velvet", "willow", "yonder",
)
_NOUNS = (
    "ledger", "compass", "meadow", "signal", "workshop", "atlas",
    "beacon", "cinder", "drift", "echo", "falcon", "garden", "herald",
    "inkwell", "journal", "kettle", "lantern", "mosaic", "notebook",
    "orchard", "pinnacle", "quiver", "ribbon", "summit",
)


def _name_pool(rng: random.Random, count: int) -> list[str]:
    """Unique invented names: mock-<adjective>-<noun>-<nnn>."""
    combos = [f"mock-{a}-{n}" for a in _ADJECTIVES for n in _NOUNS]
    rng.shuffle(combos)
    names = []
    for i in range(count):
        names.append(f"{combos[i % len(combos)]}-{i // len(combos):03d}")
    return names


def _body(name: str, extra: str = "") -> str:
    text = (
        f"# {name}\n"
        "Synthetic mock skill generated for the Skill Exchange Butler "
        "demo. No real content.\n"
    )
    return text + extra


def generate(
    seed: int = 42,
    common: int = 170,
    diverged: int = 25,
    only_a: int = 70,
    only_b: int = 150,
    leaky: int = 6,
    review: int = 18,
    duplicates_a: int = 5,
    duplicates_b: int = 8,
) -> dict:
    """Build two mock libraries as {name: SKILL.md text} plus raw lists.

    ``only_b`` includes the planted ``leaky`` (fake-secret, must be
    blocked by sanitize) and ``review`` (review-marker, must land as
    review-only) skills; the rest of ``only_b`` is clean and new.
    ``a_raw`` / ``b_raw`` repeat a few names to exercise duplicate
    merging. Of the ``common`` names, ``diverged`` carry a different
    body in B (tri-state diff: diverged, report-only, never overwrite)
    and the rest are byte-identical.
    """
    if leaky + review > only_b:
        raise ValueError("leaky + review must fit inside only_b")
    if diverged > common:
        raise ValueError("diverged must fit inside common")
    if min(common, diverged, only_a, only_b, leaky, review) < 0:
        raise ValueError("sizes must be non-negative")

    rng = random.Random(seed)
    pool = _name_pool(rng, common + only_a + only_b)
    common_names = pool[:common]
    a_only_names = pool[common:common + only_a]
    clean_b_count = only_b - leaky - review
    b_clean_names = pool[common + only_a:common + only_a + clean_b_count]
    leaky_names = [f"mock-leaky-{i:03d}" for i in range(leaky)]
    review_names = [f"mock-vip-unlock-{i:03d}" for i in range(review)]

    a: dict[str, str] = {}
    b: dict[str, str] = {}
    for i, name in enumerate(common_names):
        a[name] = _body(name)
        if i < diverged:
            b[name] = _body(name, "Peer edited this copy (diverged).\n")
        else:
            b[name] = a[name]
    for name in a_only_names:
        a[name] = _body(name)
    for name in b_clean_names:
        b[name] = _body(name)
    for i, name in enumerate(leaky_names):
        # Obviously fake, seed-derived; exists only to trip the scanner.
        fake = f"sk-mock{seed:04d}{i:012d}"
        b[name] = _body(name, f"Example hardcoded key: {fake} (fake)\n")
    for name in review_names:
        b[name] = _body(name, "Example review-only skill.\n")

    a_raw = sorted(a) + sorted(a)[:duplicates_a]
    b_raw = sorted(b) + sorted(b)[:duplicates_b]
    rng.shuffle(a_raw)
    rng.shuffle(b_raw)

    return {
        "a": a,
        "b": b,
        "a_raw": a_raw,
        "b_raw": b_raw,
        "planted": {"leaky": leaky_names, "review": review_names},
        "seed": seed,
    }
